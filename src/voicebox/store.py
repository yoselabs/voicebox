"""Files of the service: reference voices by hash, one folder per job (spec, clips, events). Job state lives in any-work."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
import time
import uuid
from pathlib import Path

import jsonl_log as jl
from any_stt import Transcript
from atomic_io import atomic_write_bytes, atomic_write_json

from voicebox.spec import Job, parse_job

KEEP_SECONDS = 3 * 86400


class BadRefError(ValueError):
    """The bytes do not hash to the name they were sent under."""


class Store:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.jobs = home / "jobs"
        self.refs = home / "refs"
        self.jobs.mkdir(parents=True, exist_ok=True)
        self.refs.mkdir(parents=True, exist_ok=True)

    def ref_path(self, sha: str) -> Path:
        return self.refs / f"{sha}.wav"

    def has_ref(self, sha: str) -> bool:
        return self.ref_path(sha).exists()

    def put_ref(self, sha: str, data: bytes) -> None:
        if hashlib.sha256(data).hexdigest() != sha:
            message = "body does not hash to the name it was sent under"
            raise BadRefError(message)
        atomic_write_bytes(self.ref_path(sha), data, fsync=False)

    def new_job_id(self) -> str:
        return uuid.uuid4().hex[:8]

    def job_dir(self, job_id: str) -> Path:
        return self.jobs / job_id

    def create(self, job_id: str, spec: Job) -> None:
        (self.job_dir(job_id) / "clips").mkdir(parents=True)
        atomic_write_json(self.job_dir(job_id) / "job.json", spec.to_json(), fsync=False)

    def spec(self, job_id: str) -> Job:
        return parse_job(json.loads((self.job_dir(job_id) / "job.json").read_text()))

    def events(self, job_id: str) -> jl.Jsonl:
        return jl.Jsonl(self.job_dir(job_id) / "events.ndjson")

    def event(self, job_id: str, kind: str, **fields: object) -> None:
        self.events(job_id).append({"t": round(time.time(), 3), "kind": kind, **fields})

    def clip(self, job_id: str, turn_id: str) -> Path:
        return self.job_dir(job_id) / "clips" / f"{turn_id}.wav"

    def transcript(self, job_id: str) -> Transcript:
        return Transcript.load(self.job_dir(job_id) / "transcript.json")

    def pack(self, job_id: str, turns: dict[str, str]) -> Path:
        """result.tar.gz: every finished clip plus manifest.json."""
        d = self.job_dir(job_id)
        out = d / "result.tar.gz"
        atomic_write_json(d / "manifest.json", {"job": job_id, "turns": turns}, fsync=False)
        with tarfile.open(out, "w:gz") as tar:
            tar.add(d / "manifest.json", "manifest.json")
            for clip in sorted((d / "clips").glob("*.wav")):
                tar.add(clip, f"clips/{clip.name}")
        return out

    def purge(self) -> None:
        """Remove job folders older than the retention; the queue rows stay."""
        for d in self.jobs.iterdir():
            if d.stat().st_mtime < time.time() - KEEP_SECONDS:
                shutil.rmtree(d)


def default_home() -> Path:
    return Path(os.environ.get("VOICEBOX_HOME", Path.home() / "voicebox"))
