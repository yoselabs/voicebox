"""The queue: jobs wait in order, at most `jobs` run at once, each in a child process that cancel can stop."""

from __future__ import annotations

import asyncio
import json
import sys
import threading
from typing import TYPE_CHECKING

from stream_proc import run

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from voicebox.store import Store

GRACE = 3.0
TAIL = 20


def worker_command(renderer: str) -> Callable[[Path], list[str]]:
    def build(job_dir: Path) -> list[str]:
        return [
            sys.executable,
            "-m",
            "voicebox.worker",
            str(job_dir),
            "--renderer",
            renderer,
        ]

    return build


class Runner:
    def __init__(
        self,
        store: Store,
        command: Callable[[Path], list[str]],
        *,
        jobs: int = 1,
        env: dict[str, str] | None = None,
    ) -> None:
        self.store = store
        self._command = command
        self._jobs = jobs
        self._env = env
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._stops: dict[str, threading.Event] = {}
        self._tasks: list[asyncio.Task[None]] = []

    @property
    def slots(self) -> int:
        return self._jobs

    @property
    def queued(self) -> int:
        return self._queue.qsize()

    @property
    def running(self) -> int:
        return len(self._stops)

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._consume()) for _ in range(self._jobs)]

    async def stop(self) -> None:
        for event in self._stops.values():
            event.set()
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    def submit(self, job_id: str) -> None:
        self._queue.put_nowait(job_id)

    def cancel(self, job_id: str) -> str:
        """Drop a queued job or stop a running one's process tree. Returns the state now."""
        state = str(self.store.state(job_id)["state"])
        if state == "queued":
            self.store.set_state(job_id, state="cancelled")
            self.store.event(job_id, "state", state="cancelled")
            return "cancelled"
        if state == "running" and (stop := self._stops.get(job_id)) is not None:
            self.store.set_state(job_id, state="cancelling")
            stop.set()
            return "cancelling"
        return state

    async def _consume(self) -> None:
        while True:
            job_id = await self._queue.get()
            if self.store.state(job_id)["state"] != "queued":
                continue  # cancelled while waiting
            await self._run(job_id)

    async def _run(self, job_id: str) -> None:
        stop = threading.Event()
        self._stops[job_id] = stop
        self.store.set_state(job_id, state="running")
        self.store.event(job_id, "state", state="running")
        try:
            outcome = await asyncio.to_thread(self._execute, job_id, stop)
        except Exception as exc:  # noqa: BLE001  # a spawn failure must not kill the consumer
            outcome = ("failed", f"{type(exc).__name__}: {exc}")
        finally:
            self._stops.pop(job_id, None)
        state, error = outcome
        self.store.set_state(job_id, state=state, error=error)
        self.store.event(job_id, "state", state=state, error=error)

    def _execute(self, job_id: str, stop: threading.Event) -> tuple[str, str | None]:
        d = self.store.job_dir(job_id)
        tail: list[str] = []

        def on_out(line: str) -> None:
            self._on_line(job_id, line)

        def on_err(line: str) -> None:
            tail.append(line.rstrip())
            del tail[:-TAIL]
            self.store.event(job_id, "log", line=line.rstrip())

        res = run(
            self._command(d),
            cwd=d,
            env=self._env,
            on_stdout=on_out,
            on_stderr=on_err,
            stop=stop,
            grace=GRACE,
        )
        if res.timed_out == "stopped":
            return "cancelled", None
        if res.returncode == 0:
            return "done", None
        return (
            "failed",
            f"worker exit {res.returncode if res.returncode is not None else f'signal {res.signal}'}: " + " | ".join(tail[-5:]),
        )

    def _on_line(self, job_id: str, line: str) -> None:
        """A worker prints one JSON event per line; anything else is log."""
        try:
            event = json.loads(line)
            kind = str(event.pop("kind"))
        except (ValueError, KeyError, AttributeError):
            self.store.event(job_id, "log", line=line.rstrip())
            return
        self.store.event(job_id, kind, **event)
        if kind == "turn":
            state = self.store.state(job_id)
            turns = dict(state["turns"])  # type: ignore[call-overload]
            turns[str(event["id"])] = "done"
            self.store.set_state(job_id, turns=turns, done=sum(v == "done" for v in turns.values()))
