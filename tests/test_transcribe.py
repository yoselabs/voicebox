"""The transcribe kind end to end with scripted words: real worker process, real HTTP app, own lane."""

from __future__ import annotations

import hashlib
import os
import time
from typing import TYPE_CHECKING

import pytest
from any_work import NoRetry
from starlette.testclient import TestClient

from voicebox.app import build
from voicebox.runner import worker_command
from voicebox.spec import SpecError, TranscribeSpec, parse_job
from voicebox.store import Store

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

TOKEN = "t0ken"  # noqa: S105
AUDIO = b"not-really-m4a"
SHA = hashlib.sha256(AUDIO).hexdigest()


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("VOICEBOX_HOME", str(tmp_path))
    monkeypatch.setenv("VOICEBOX_TRANSCRIBER", "fake")
    monkeypatch.setenv("HOME", str(tmp_path))
    app = build(Store(tmp_path), TOKEN, worker_command("fake"), jobs=1, transcribe_jobs=2, retry=NoRetry(), env=dict(os.environ))
    with TestClient(app, headers={"X-Token": TOKEN}) as c:
        c.put(f"/refs/{SHA}", content=AUDIO)
        yield c


def done(client: TestClient, job_id: str) -> dict[str, object]:
    end = time.monotonic() + 30
    while time.monotonic() < end:
        state: dict[str, object] = client.get(f"/jobs/{job_id}").json()
        if state["state"] in {"done", "failed"}:
            return state
        time.sleep(0.05)
    message = f"job {job_id} never finished"
    raise AssertionError(message)


def submit(client: TestClient, **extra: object) -> str:
    resp = client.post("/jobs", json={"kind": "transcribe", "audio": {"sha256": SHA, "ext": "m4a"}, **extra})
    assert resp.status_code == 202, resp.text
    return str(resp.json()["id"])


def test_words_become_one_line_per_minute(client: TestClient) -> None:
    job_id = submit(client)
    state = done(client, job_id)
    assert state["state"] == "done", state
    text = client.get(f"/jobs/{job_id}/result").text
    assert "speakers: not_run" in text
    assert "[00:00] w0 w1 w2\n[01:00] w3 w4 w5\n" in text


def test_diarize_labels_and_joins_by_speaker(client: TestClient) -> None:
    job_id = submit(client, diarize=True)
    assert done(client, job_id)["state"] == "done"
    text = client.get(f"/jobs/{job_id}/result").text
    assert "speakers: 2" in text
    assert "[00:00] S1: w0 w1 w2\n[01:00] S1: w3\n[01:20] S2: w4 w5\n" in text


def test_json_result_has_every_word(client: TestClient) -> None:
    job_id = submit(client)
    done(client, job_id)
    body = client.get(f"/jobs/{job_id}/result?format=json").json()
    assert len(body["words"]) == 6


def test_missing_audio_is_refused(client: TestClient) -> None:
    other = hashlib.sha256(b"x").hexdigest()
    resp = client.post("/jobs", json={"kind": "transcribe", "audio": {"sha256": other, "ext": "wav"}})
    assert resp.status_code == 409


def test_health_reports_lanes_and_listing_kind(client: TestClient) -> None:
    job_id = submit(client)
    done(client, job_id)
    assert client.get("/health").json()["lanes"] == {"speak": 1, "transcribe": 2}
    assert {row["kind"] for row in client.get("/jobs").json()} == {"transcribe"}


@pytest.mark.parametrize("raw", [{"kind": "transcribe"}, {"kind": "transcribe", "audio": {"sha256": "ab", "ext": "wav"}}, {"kind": "sing"}])
def test_bad_jobs_are_refused(raw: dict[str, object]) -> None:
    with pytest.raises(SpecError):
        parse_job(raw)


def test_spec_round_trips() -> None:
    spec = TranscribeSpec(SHA, "m4a", diarize=True)
    assert parse_job(spec.to_json()) == spec


def test_default_engine_is_any_stt_and_diarizer_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    import any_stt  # noqa: PLC0415

    from voicebox import transcribers  # noqa: PLC0415

    seen: list[object] = []
    monkeypatch.delenv("VOICEBOX_TRANSCRIBER", raising=False)

    def fake_diarizer(**_: object) -> str:
        return "diarizer"

    def fake_speech(*, diarizer: object, **_: object) -> str:
        seen.append(diarizer)
        return "speech"

    monkeypatch.setattr(any_stt, "default_diarizer", fake_diarizer)
    monkeypatch.setattr(any_stt, "default_speech", fake_speech)
    assert transcribers.speech(diarize=False) == "speech"
    assert transcribers.speech(diarize=True) == "speech"
    assert seen == [None, "diarizer"]


def test_worker_transcribes_in_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from voicebox import transcribers  # noqa: PLC0415

    monkeypatch.setenv("VOICEBOX_TRANSCRIBER", "fake")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    store = Store(tmp_path)
    store.put_ref(SHA, AUDIO)
    job = tmp_path / "jobs" / "j1"
    job.mkdir(parents=True)
    assert transcribers.transcribe(store, job, TranscribeSpec(SHA, "m4a")) == 0
    assert '"kind": "transcript"' in capsys.readouterr().out
    assert len(store.transcript("j1").words) == 6
