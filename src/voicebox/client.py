"""Talk to a voicebox server. Standard library only: perform and other callers import this without the server's dependencies."""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from http.client import HTTPResponse
    from pathlib import Path

FINAL = frozenset({"done", "failed", "cancelled"})


class ServerError(RuntimeError):
    """The server answered with an error, or a job ended badly."""


@dataclass(frozen=True, slots=True)
class Voice:
    """A reference voice: the wav and what it says."""

    wav: Path
    transcript: str


class Client:
    def __init__(self, url: str, token: str, *, timeout: float = 60) -> None:
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _call(self, method: str, path: str, *, body: bytes | None = None, json_body: object = None, timeout: float | None = None) -> HTTPResponse:
        headers = {"X-Token": self.token}
        if json_body is not None:
            body = json.dumps(json_body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{self.url}{path}", data=body, method=method, headers=headers)  # noqa: S310  the caller's own server
        try:
            resp: HTTPResponse = urllib.request.urlopen(req, timeout=timeout or self.timeout)  # noqa: S310
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:500]
            message = f"{method} {path}: HTTP {exc.code} {detail}"
            raise ServerError(message) from exc
        else:
            return resp

    def _json(self, method: str, path: str, *, json_body: object = None) -> dict[str, object]:
        with self._call(method, path, json_body=json_body) as resp:
            out: dict[str, object] = json.loads(resp.read())
            return out

    def health(self) -> dict[str, object]:
        return self._json("GET", "/health")

    def jobs(self) -> list[dict[str, object]]:
        with self._call("GET", "/jobs") as resp:
            rows: list[dict[str, object]] = json.loads(resp.read())
            return rows

    def state(self, job_id: str) -> dict[str, object]:
        return self._json("GET", f"/jobs/{job_id}")

    def cancel(self, job_id: str) -> str:
        return str(self._json("DELETE", f"/jobs/{job_id}")["state"])

    def upload(self, wav: Path) -> str:
        """Put a reference voice on the server unless it is already there; returns its sha256."""
        data = wav.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        try:
            self._call("HEAD", f"/refs/{sha}").close()
        except ServerError:
            self._call("PUT", f"/refs/{sha}", body=data).close()
        return sha

    def submit(self, turns: list[dict[str, str]], voices: dict[str, Voice], settings: dict[str, object] | None = None) -> str:
        refs = {name: {"sha256": self.upload(v.wav), "transcript": v.transcript} for name, v in voices.items()}
        body = {"turns": turns, "refs": refs, "settings": settings or {}}
        return str(self._json("POST", "/jobs", json_body=body)["id"])

    def transcribe(self, audio: Path, *, diarize: bool = False, json_result: bool = False, on_event: Callable[[dict[str, object]], None] | None = None) -> str:
        """Upload `audio` (any container the decoder reads), wait, and return the agent text, or the full transcript JSON text with `json_result`."""
        body = {"kind": "transcribe", "audio": {"sha256": self.upload(audio), "ext": audio.suffix.lstrip(".").lower() or "wav"}, "diarize": diarize}
        job_id = str(self._json("POST", "/jobs", json_body=body)["id"])
        try:
            for event in self.events(job_id):
                if on_event is not None:
                    on_event(event)
        except BaseException:
            self.cancel(job_id)
            raise
        final = self.state(job_id)
        if final["state"] != "done":
            message = f"job {job_id} ended {final['state']}: {final.get('error')}"
            raise ServerError(message)
        with self._call("GET", f"/jobs/{job_id}/result" + ("?format=json" if json_result else ""), timeout=300) as resp:
            return resp.read().decode()

    def events(self, job_id: str) -> Iterator[dict[str, object]]:
        """The job's events, live, until it reaches a final state."""
        with self._call("GET", f"/jobs/{job_id}/events", timeout=3600) as resp:
            for line in resp:
                if line.strip():
                    event: dict[str, object] = json.loads(line)
                    yield event

    def fetch_clip(self, job_id: str, turn_id: str, dest: Path) -> None:
        with self._call("GET", f"/jobs/{job_id}/clips/{turn_id}.wav") as resp:
            dest.write_bytes(resp.read())

    def render(
        self,
        turns: list[dict[str, str]],
        voices: dict[str, Voice],
        out: Path,
        settings: dict[str, object] | None = None,
        on_event: Callable[[dict[str, object]], None] | None = None,
    ) -> dict[str, Path]:
        """Submit, follow, and download every clip into `out`. Ctrl-C cancels the job on the server. Raises ServerError unless it ends done."""
        job_id = self.submit(turns, voices, settings)
        out.mkdir(parents=True, exist_ok=True)
        try:
            for event in self.events(job_id):
                if on_event is not None:
                    on_event(event)
                if event["kind"] == "turn":
                    self.fetch_clip(job_id, str(event["id"]), out / f"{event['id']}.wav")
        except BaseException:
            self.cancel(job_id)
            raise
        final = self.state(job_id)
        if final["state"] != "done":
            message = f"job {job_id} ended {final['state']}: {final.get('error')}"
            raise ServerError(message)
        return {t["id"]: out / f"{t['id']}.wav" for t in turns}
