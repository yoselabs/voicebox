"""The HTTP surface: submit, list, status, live events, clips, cancel, health. Starlette behind one token."""

from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
import socket
from typing import TYPE_CHECKING

import asgi_token_gate as tg
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from starlette.routing import Route

from voicebox.runner import FINAL, Runner
from voicebox.spec import SpecError, TranscribeSpec, parse_job
from voicebox.store import BadRefError, Store
from voicebox.view import agent_view

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator, Callable
    from pathlib import Path

    from any_work import RetryPolicy
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.types import ASGIApp

MAX_REF_BYTES = 1024 * 2**20  # audio to transcribe goes up as a ref too
POLL = 0.2
NOT_FOUND = {"error": "not found"}


class Api:
    def __init__(self, store: Store, runner: Runner) -> None:
        self.store = store
        self.runner = runner

    def job_id(self, request: Request) -> str | None:
        job_id = str(request.path_params["job_id"])
        return job_id if self.runner.exists(job_id) else None

    async def health(self, _: Request) -> Response:
        free = round(shutil.disk_usage(self.store.home).free / 1e9, 1)
        return JSONResponse(
            {
                "host": socket.gethostname(),
                "slots": self.runner.lanes["speak"],
                "lanes": self.runner.lanes,
                "running": self.runner.running,
                "queued": self.runner.queued,
                "disk_free_gb": free,
            }
        )

    async def ref_head(self, request: Request) -> Response:
        return JSONResponse({}, status_code=200 if self.store.has_ref(str(request.path_params["sha"])) else 404)

    async def ref_put(self, request: Request) -> Response:
        body = await request.body()
        if len(body) > MAX_REF_BYTES:
            return JSONResponse({"error": "reference too large"}, status_code=413)
        try:
            self.store.put_ref(str(request.path_params["sha"]), body)
        except BadRefError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return JSONResponse({"ok": True}, status_code=201)

    async def submit(self, request: Request) -> Response:
        try:
            spec = parse_job(await request.json())
        except (SpecError, ValueError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        needed = {spec.sha256} if isinstance(spec, TranscribeSpec) else {r.sha256 for r in spec.refs.values()}
        missing = sorted(sha for sha in needed if not self.store.has_ref(sha))
        if missing:
            return JSONResponse({"error": "reference voices or audio not uploaded", "missing": missing}, status_code=409)
        job_id = self.runner.submit(spec)
        return JSONResponse({"id": job_id}, status_code=202)

    async def listing(self, _: Request) -> Response:
        return JSONResponse(self.runner.listing())

    async def status(self, request: Request) -> Response:
        job_id = self.job_id(request)
        if job_id is None:
            return JSONResponse(NOT_FOUND, status_code=404)
        st = self.runner.status(job_id)
        assert st is not None  # noqa: S101 - exists() just said so
        return JSONResponse({"id": job_id, "state": st.state, "done": st.done, "total": st.total, "error": st.error, "turns": st.turns})

    async def events(self, request: Request) -> Response:
        job_id = self.job_id(request)
        if job_id is None:
            return JSONResponse(NOT_FOUND, status_code=404)
        return StreamingResponse(follow(self.store, self.runner, job_id), media_type="application/x-ndjson")

    async def clip(self, request: Request) -> Response:
        job_id = self.job_id(request)
        path = self.store.clip(job_id, str(request.path_params["turn"])) if job_id else None
        if path is None or not path.exists():
            return JSONResponse(NOT_FOUND, status_code=404)
        return FileResponse(path, media_type="audio/wav")

    async def result(self, request: Request) -> Response:
        job_id = self.job_id(request)
        if job_id is None:
            return JSONResponse(NOT_FOUND, status_code=404)
        st = self.runner.status(job_id)
        assert st is not None  # noqa: S101 - exists() just said so
        if st.state != "done":
            return JSONResponse({"error": "not done", "state": st.state}, status_code=409)
        if isinstance(self.store.spec(job_id), TranscribeSpec):
            transcript = self.store.transcript(job_id)
            if request.query_params.get("format") == "json":
                return JSONResponse(transcript.to_json())
            return PlainTextResponse(agent_view(transcript), media_type="text/markdown; charset=utf-8")
        return FileResponse(self.store.pack(job_id, st.turns), media_type="application/gzip")

    async def cancel(self, request: Request) -> Response:
        job_id = self.job_id(request)
        if job_id is None:
            return JSONResponse(NOT_FOUND, status_code=404)
        return JSONResponse({"state": self.runner.cancel(job_id)}, status_code=202)


def build(
    store: Store,
    token: str,
    command: Callable[[Path], list[str]],
    *,
    jobs: int = 1,
    transcribe_jobs: int = 2,
    retry: RetryPolicy,
    env: dict[str, str] | None = None,
) -> ASGIApp:
    runner = Runner(store, command, jobs=jobs, transcribe_jobs=transcribe_jobs, retry=retry, env=env)
    api = Api(store, runner)

    @contextlib.asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncGenerator[None]:
        store.purge()
        runner.start()
        yield
        await runner.stop()

    routes = [
        Route("/health", api.health),
        Route("/refs/{sha}", api.ref_head, methods=["HEAD"]),
        Route("/refs/{sha}", api.ref_put, methods=["PUT"]),
        Route("/jobs", api.submit, methods=["POST"]),
        Route("/jobs", api.listing, methods=["GET"]),
        Route("/jobs/{job_id}", api.status, methods=["GET"]),
        Route("/jobs/{job_id}", api.cancel, methods=["DELETE"]),
        Route("/jobs/{job_id}/events", api.events),
        Route("/jobs/{job_id}/clips/{turn}.wav", api.clip),
        Route("/jobs/{job_id}/result", api.result),
    ]
    return tg.StaticTokenGate(Starlette(routes=routes, lifespan=lifespan), token, header="X-Token")


async def follow(store: Store, runner: Runner, job_id: str) -> AsyncIterator[bytes]:
    """The job's events from the start, then live, until it is in a final state and everything is sent."""
    log = store.events(job_id)
    cursor = 0
    while True:
        row = runner.work.state(job_id)  # read before the log, so the last events are not missed
        final = row is None or row.state in FINAL
        entries, cursor = log.read_from(cursor)
        if entries:
            yield b"".join(json.dumps(e.data, ensure_ascii=False).encode() + b"\n" for e in entries)
        elif final:
            return
        else:
            await asyncio.sleep(POLL)
