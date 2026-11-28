"""Jobs and reference voices on disk. The server process is the only writer of job state."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
import time
import uuid
from pathlib import Path

from voicebox.spec import Spec

TERMINAL = frozenset({"done", "failed", "cancelled"})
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

    # reference voices, content addressed
    def ref_path(self, sha: str) -> Path:
        return self.refs / f"{sha}.wav"

    def has_ref(self, sha: str) -> bool:
        return self.ref_path(sha).exists()

    def put_ref(self, sha: str, data: bytes) -> None:
        if hashlib.sha256(data).hexdigest() != sha:
            message = "body does not hash to the name it was sent under"
            raise BadRefError(message)
        tmp = self.refs / f".{sha}.{uuid.uuid4().hex}"
        tmp.write_bytes(data)
        tmp.replace(self.ref_path(sha))

    # jobs
    def job_dir(self, job_id: str) -> Path:
        return self.jobs / job_id

    def exists(self, job_id: str) -> bool:
        return (self.job_dir(job_id) / "state.json").exists()

    def create(self, spec: Spec) -> str:
        job_id = uuid.uuid4().hex[:8]
        d = self.job_dir(job_id)
        (d / "clips").mkdir(parents=True)
        (d / "job.json").write_text(json.dumps(spec.to_json(), ensure_ascii=False))
        (d / "events.ndjson").touch()
        self.set_state(
            job_id,
            state="queued",
            done=0,
            total=len(spec.turns),
            error=None,
            created=time.time(),
            turns={t.id: "queued" for t in spec.turns},
        )
        return job_id

    def spec(self, job_id: str) -> Spec:
        return Spec.parse(json.loads((self.job_dir(job_id) / "job.json").read_text()))

    def state(self, job_id: str) -> dict[str, object]:
        raw: dict[str, object] = json.loads((self.job_dir(job_id) / "state.json").read_text())
        return raw

    def set_state(self, job_id: str, **fields: object) -> dict[str, object]:
        path = self.job_dir(job_id) / "state.json"
        current: dict[str, object] = json.loads(path.read_text()) if path.exists() else {}
        current.update(fields)
        tmp = path.with_name(f".state.{uuid.uuid4().hex}")
        tmp.write_text(json.dumps(current, ensure_ascii=False))
        tmp.replace(path)
        return current

    def event(self, job_id: str, kind: str, **fields: object) -> None:
        line = json.dumps({"t": round(time.time(), 3), "kind": kind, **fields}, ensure_ascii=False)
        with (self.job_dir(job_id) / "events.ndjson").open("a", encoding="utf-8") as out:
            out.write(line + "\n")

    def listing(self) -> list[dict[str, object]]:
        rows = [{"id": d.name, **self.state(d.name)} for d in self.jobs.iterdir() if (d / "state.json").exists()]
        for row in rows:
            row.pop("turns", None)
        return sorted(rows, key=lambda r: float(str(r.get("created", 0))))

    def clip(self, job_id: str, turn_id: str) -> Path:
        return self.job_dir(job_id) / "clips" / f"{turn_id}.wav"

    def pack(self, job_id: str) -> Path:
        """result.tar.gz: every finished clip plus manifest.json."""
        d = self.job_dir(job_id)
        out = d / "result.tar.gz"
        manifest = {"job": job_id, "turns": self.state(job_id)["turns"]}
        (d / "manifest.json").write_text(json.dumps(manifest))
        with tarfile.open(out, "w:gz") as tar:
            tar.add(d / "manifest.json", "manifest.json")
            for clip in sorted((d / "clips").glob("*.wav")):
                tar.add(clip, f"clips/{clip.name}")
        return out

    def recover(self) -> None:
        """After a restart nothing is running: unfinished jobs are failed, old ones removed."""
        for d in self.jobs.iterdir():
            if not (d / "state.json").exists():
                continue
            state = self.state(d.name)
            if state["state"] not in TERMINAL:
                self.set_state(d.name, state="failed", error="server restarted")
            elif d.stat().st_mtime < time.time() - KEEP_SECONDS:
                shutil.rmtree(d, ignore_errors=True)


def default_home() -> Path:
    return Path(os.environ.get("VOICEBOX_HOME", Path.home() / "voicebox"))
