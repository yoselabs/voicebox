"""The service end to end with the fake renderer: real worker processes, real HTTP app."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from typing import TYPE_CHECKING

import pytest
from any_work import Fixed, NoRetry
from starlette.testclient import TestClient

from voicebox import renderers, worker
from voicebox.app import build
from voicebox.runner import worker_command
from voicebox.spec import Spec
from voicebox.store import Store

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

TOKEN = "t0ken"  # noqa: S105
REF = b"RIFF-not-really-a-wav"
SHA = hashlib.sha256(REF).hexdigest()


def job(*texts: str, delay: float = 0) -> dict[str, object]:
    return {
        "turns": [{"id": f"t{i}", "voice": "girl", "text": t} for i, t in enumerate(texts)],
        "refs": {"girl": {"sha256": SHA, "transcript": "privet"}},
        "settings": {"fake_delay": delay},
    }


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("VOICEBOX_HOME", str(tmp_path))
    store = Store(tmp_path)
    app = build(store, TOKEN, worker_command("fake"), jobs=1, retry=NoRetry(), env=dict(os.environ))
    with TestClient(app, headers={"X-Token": TOKEN}) as c:
        c.put(f"/refs/{SHA}", content=REF)
        yield c


def wait_for(client: TestClient, job_id: str, states: set[str], timeout: float = 20) -> dict[str, object]:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        state: dict[str, object] = client.get(f"/jobs/{job_id}").json()
        if state["state"] in states:
            return state
        time.sleep(0.05)
    message = f"job {job_id} never reached {states}"
    raise AssertionError(message)


def test_bad_token_is_refused(tmp_path: Path) -> None:
    app = build(Store(tmp_path), TOKEN, worker_command("fake"), retry=NoRetry())
    with TestClient(app) as c:
        assert c.get("/health").status_code == 401
        assert c.get("/health", headers={"X-Token": "nope"}).status_code == 401


def test_health(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["queued"] == 0
    assert body["slots"] == 1


def test_render_round_trip(client: TestClient) -> None:
    sub = client.post("/jobs", json=job("hello there", "second line"))
    assert sub.status_code == 202
    job_id = sub.json()["id"]
    state = wait_for(client, job_id, {"done", "failed"})
    assert state["state"] == "done", state
    assert state["done"] == 2
    wav = client.get(f"/jobs/{job_id}/clips/t0.wav")
    assert wav.status_code == 200
    assert wav.content[:4] == b"RIFF"
    with tarfile.open(fileobj=io.BytesIO(client.get(f"/jobs/{job_id}/result").content)) as tar:
        names = sorted(tar.getnames())
    assert names == ["clips/t0.wav", "clips/t1.wav", "manifest.json"]


def test_events_stream_while_running(client: TestClient) -> None:
    job_id = client.post("/jobs", json=job("one", "two", delay=0.3)).json()["id"]
    with client.stream("GET", f"/jobs/{job_id}/events") as resp:
        kinds = [json.loads(line)["kind"] for line in resp.iter_lines() if line]
    assert kinds[0] == "state"
    assert kinds.count("turn") == 2
    assert kinds[-1] == "state"


def test_missing_reference_is_listed(client: TestClient) -> None:
    other = {"girl": {"sha256": "a" * 64, "transcript": "x"}}
    resp = client.post("/jobs", json={**job("hi"), "refs": other})
    assert resp.status_code == 409
    assert resp.json()["missing"] == ["a" * 64]


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"turns": [], "refs": {}},
        {
            "turns": [{"id": "../x", "voice": "girl", "text": "t"}],
            "refs": {"girl": {"sha256": SHA, "transcript": "t"}},
        },
    ],
)
def test_bad_job_is_400(client: TestClient, body: object) -> None:
    assert client.post("/jobs", json=body).status_code == 400


def test_ref_must_match_its_name(client: TestClient) -> None:
    assert client.put(f"/refs/{'b' * 64}", content=b"other").status_code == 400
    assert client.head(f"/refs/{SHA}").status_code == 200
    assert client.head(f"/refs/{'c' * 64}").status_code == 404


def test_cancel_running_job_stops_the_worker_and_the_next_one_runs(
    client: TestClient,
) -> None:
    slow = client.post("/jobs", json=job("a", "b", "c", delay=5)).json()["id"]
    wait_for(client, slow, {"running"})
    time.sleep(0.5)
    assert client.delete(f"/jobs/{slow}").json()["state"] == "cancelling"
    assert wait_for(client, slow, {"cancelled"})["state"] == "cancelled"
    nxt = client.post("/jobs", json=job("fast")).json()["id"]
    assert wait_for(client, nxt, {"done", "failed"})["state"] == "done"


def test_cancel_queued_job_never_runs(client: TestClient) -> None:
    first = client.post("/jobs", json=job("a", delay=1)).json()["id"]
    queued = client.post("/jobs", json=job("b")).json()["id"]
    assert client.delete(f"/jobs/{queued}").json()["state"] == "cancelled"
    wait_for(client, first, {"done"})
    time.sleep(0.3)
    assert client.get(f"/jobs/{queued}").json()["state"] == "cancelled"
    assert client.get(f"/jobs/{queued}/result").status_code == 409


def test_failed_worker_reports_why(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOICEBOX_HOME", str(tmp_path))
    app = build(Store(tmp_path), TOKEN, worker_command("nonesuch"), retry=NoRetry(), env=dict(os.environ))
    with TestClient(app, headers={"X-Token": TOKEN}) as c:
        c.put(f"/refs/{SHA}", content=REF)
        job_id = c.post("/jobs", json=job("x")).json()["id"]
        state = wait_for(c, job_id, {"failed"})
        assert "unknown renderer" in str(state["error"])


def test_unknown_job_is_404(client: TestClient) -> None:
    for path in (
        "/jobs/nope",
        "/jobs/nope/events",
        "/jobs/nope/result",
        "/jobs/nope/clips/t0.wav",
    ):
        assert client.get(path).status_code == 404
    assert client.delete("/jobs/nope").status_code == 404


def test_listing_shows_every_job(client: TestClient) -> None:
    job_id = client.post("/jobs", json=job("x")).json()["id"]
    wait_for(client, job_id, {"done"})
    assert [row["id"] for row in client.get("/jobs").json()] == [job_id]


def test_failed_job_is_tried_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOICEBOX_HOME", str(tmp_path))
    app = build(Store(tmp_path), TOKEN, worker_command("nonesuch"), retry=Fixed(max_attempts=2, seconds=0.1), env=dict(os.environ))
    with TestClient(app, headers={"X-Token": TOKEN}) as c:
        c.put(f"/refs/{SHA}", content=REF)
        job_id = c.post("/jobs", json=job("x")).json()["id"]
        wait_for(c, job_id, {"failed"})
        events = [json.loads(line) for line in c.get(f"/jobs/{job_id}/events").text.splitlines()]
        assert [e["kind"] for e in events].count("attempt") == 2


def test_worker_renders_in_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("VOICEBOX_HOME", str(tmp_path))
    store = Store(tmp_path)
    store.put_ref(SHA, REF)
    job_id = store.new_job_id()
    store.create(job_id, Spec.parse(job("hello")))
    assert worker.main([str(store.job_dir(job_id)), "--renderer", "fake"]) == 0
    kinds = [json.loads(line)["kind"] for line in capsys.readouterr().out.splitlines()]
    assert kinds == ["turn_start", "turn"]
    assert store.clip(job_id, "t0").exists()


def test_unknown_renderer_name_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown renderer"):
        renderers.load("nonesuch")
    assert isinstance(renderers.load("fake"), renderers.FakeRenderer)


def test_worker_help_exits_zero() -> None:
    done = subprocess.run([sys.executable, "src/voicebox/worker.py", "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0
    assert "job_dir" in done.stdout
