"""The queue: any-work holds the jobs, a drain runs them N at a time, each in a child process that cancel can stop."""

from __future__ import annotations

import asyncio
import json
import sys
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING

from any_work import (
    AlreadyFinal,
    Cancelled,
    CancelRequested,
    ClassifiedError,
    Failure,
    Item,
    Kind,
    RetryPolicy,
    Row,
    State,
    UnknownKey,
    Wake,
    Work,
    drain,
)
from any_work import (
    Status as WorkStatus,
)
from stream_proc import run

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from any_work import Claimed

    from voicebox.spec import Job
    from voicebox.store import Store

GRACE = 3.0
TAIL = 20
POLL = 0.2
KINDS = ("speak", "transcribe")  # the work-table kind of a job is its spec kind; each has its own lane
FINAL = {State.DONE: "done", State.PERMANENT: "failed", State.QUARANTINED: "failed", State.CANCELLED: "cancelled"}


def worker_command(renderer: str) -> Callable[[Path], list[str]]:
    def build(job_dir: Path) -> list[str]:
        return [sys.executable, "-m", "voicebox.worker", str(job_dir), "--renderer", renderer]

    return build


@dataclass(frozen=True, slots=True)
class Status:
    state: str
    done: int
    total: int
    error: str | None
    turns: dict[str, str]


def status_of(row: Row, events: list[dict[str, object]], spec: Job) -> Status:
    """Where a job is: any-work says queued, running or final; the events of the latest attempt say which turns are done.

    A transcribe job has one unit, `transcript`, done when its event arrives."""
    units = ("transcript",) if spec.kind == "transcribe" else tuple(t.id for t in spec.turns)  # type: ignore[union-attr]
    turns = dict.fromkeys(units, "queued")
    for event in events:
        if event["kind"] == "attempt":
            turns = dict.fromkeys(turns, "queued")
        elif event["kind"] == "turn":
            turns[str(event["id"])] = "done"
        elif event["kind"] == "transcript":
            turns["transcript"] = "done"
    state = FINAL.get(row.state) or ("running" if row.state is State.CLAIMED else "queued")
    if state == "running" and row.cancel_requested:
        state = "cancelling"
    return Status(state, sum(v == "done" for v in turns.values()), len(turns), row.last_error, turns)


class Runner:
    def __init__(
        self,
        store: Store,
        command: Callable[[Path], list[str]],
        *,
        jobs: int = 1,
        transcribe_jobs: int = 2,
        retry: RetryPolicy,
        env: dict[str, str] | None = None,
    ) -> None:
        self.store = store
        self._retry = retry
        self._work: Work | None = None
        self.lanes = {"speak": jobs, "transcribe": transcribe_jobs}
        self._command = command
        self._env = env
        self._wake = Wake()
        self._stop = asyncio.Event()
        self._tasks: list[asyncio.Task[None]] = []
        self.running = 0

    @property
    def work(self) -> Work:
        """Opened on first use, in the event loop's thread: the table's sqlite handle belongs to the thread that made it."""
        if self._work is None:
            self._work = Work(self.store.home / "work.db", self.store.home / "leases", retry=self._retry)
        return self._work

    @property
    def queued(self) -> int:
        return self.work.progress().by_status[WorkStatus.PENDING]

    def start(self) -> None:
        self._tasks = [
            asyncio.create_task(drain(self.work, self._handle, concurrency=n, kind=kind, idle_exit_s=None, poll_s=POLL, wake=self._wake, stop=self._stop))
            for kind, n in self.lanes.items()
            if n > 0
        ]

    async def stop(self) -> None:
        self._stop.set()
        await asyncio.gather(*self._tasks)

    def submit(self, spec: Job) -> str:
        job_id = self.store.new_job_id()
        self.store.create(job_id, spec)
        self.store.event(job_id, "state", state="queued")
        self.work.enqueue([Item(job_id, kind=spec.kind, payload={})])
        self._wake.notify()
        return job_id

    def exists(self, job_id: str) -> bool:
        return self.work.state(job_id) is not None

    def listing(self) -> list[dict[str, object]]:
        return [
            {"id": row.key, "kind": row.kind, "state": FINAL.get(row.state, "running" if row.state is State.CLAIMED else "queued"), "attempts": row.attempts}
            for row in self.work.rows()
        ]

    def status(self, job_id: str) -> Status | None:
        row = self.work.state(job_id)
        if row is None:
            return None
        events, _ = self.store.events(job_id).read_from(0)
        return status_of(row, [e.data for e in events], self.store.spec(job_id))

    def cancel(self, job_id: str) -> str | None:
        """Drop a queued job or stop a running one's process tree. Returns the state now; None for an unknown job."""
        result = self.work.cancel_key(job_id)
        self._wake.notify()
        match result:
            case Cancelled():
                self.store.event(job_id, "state", state="cancelled")
                return "cancelled"
            case CancelRequested():
                return "cancelling"
            case AlreadyFinal():
                return FINAL[State(result.status.value)]
            case UnknownKey():
                return None

    async def _handle(self, claimed: Claimed) -> None:
        job_id = claimed.key
        stop = threading.Event()
        self.store.event(job_id, "attempt", n=claimed.attempts + 1)
        self.store.event(job_id, "state", state="running")
        self.running += 1
        thread = asyncio.ensure_future(asyncio.to_thread(self._execute, job_id, stop))
        try:
            outcome = await asyncio.shield(thread)
        except asyncio.CancelledError:
            stop.set()
            await thread  # the process tree is gone when this returns
            row = self.work.state(job_id)
            self.store.event(job_id, "state", state="cancelled" if row and row.cancel_requested else "interrupted")
            raise
        finally:
            self.running -= 1
        if outcome is not None:
            self.store.event(job_id, "attempt_failed", error=outcome)
            raise ClassifiedError(Failure(Kind.TRANSIENT, outcome))
        self.store.event(job_id, "state", state="done")

    def _execute(self, job_id: str, stop: threading.Event) -> str | None:
        """Run the worker; None when it finished well, else why it did not."""
        d = self.store.job_dir(job_id)
        tail: list[str] = []

        def on_err(line: str) -> None:
            tail.append(line.rstrip())
            del tail[:-TAIL]
            self.store.event(job_id, "log", line=line.rstrip())

        res = run(self._command(d), cwd=d, env=self._env, on_stdout=lambda line: self._on_line(job_id, line), on_stderr=on_err, stop=stop, grace=GRACE)
        if res.returncode == 0:
            return None
        code = res.returncode if res.returncode is not None else f"signal {res.signal}"
        return f"worker exit {code}: " + " | ".join(tail[-5:])

    def _on_line(self, job_id: str, line: str) -> None:
        """A worker prints one JSON event per line; anything else is log."""
        try:
            event = json.loads(line)
            kind = str(event.pop("kind"))
        except (ValueError, KeyError, AttributeError):
            self.store.event(job_id, "log", line=line.rstrip())
            return
        self.store.event(job_id, kind, **event)
