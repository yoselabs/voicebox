"""The client and CLI against a real server on a local port."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import uvicorn
from any_work import NoRetry

from voicebox import cli
from voicebox.app import build
from voicebox.client import Client, ServerError, Voice
from voicebox.runner import worker_command
from voicebox.store import Store

if TYPE_CHECKING:
    from collections.abc import Iterator

TOKEN = "t0ken"  # noqa: S105


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    home = tmp_path / "home"
    monkeypatch.setenv("VOICEBOX_HOME", str(home))
    monkeypatch.setenv("VOICEBOX_TRANSCRIBER", "fake")
    monkeypatch.setenv("HOME", str(tmp_path))
    app = build(Store(home), TOKEN, worker_command("fake"), retry=NoRetry(), env=dict(os.environ))
    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    while not srv.started:
        time.sleep(0.02)
    port = srv.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(5)


@pytest.fixture
def voices(tmp_path: Path) -> dict[str, Voice]:
    wav = tmp_path / "girl.wav"
    wav.write_bytes(b"RIFF-ref")
    return {"girl": Voice(wav, "privet")}


def test_render_downloads_every_clip_and_reports_events(server: str, voices: dict[str, Voice], tmp_path: Path) -> None:
    seen: list[str] = []
    turns = [{"id": "a", "voice": "girl", "text": "one"}, {"id": "b", "voice": "girl", "text": "two"}]
    clips = Client(server, TOKEN).render(turns, voices, tmp_path / "out", on_event=lambda e: seen.append(str(e["kind"])))
    assert sorted(clips) == ["a", "b"]
    assert all(p.read_bytes()[:4] == b"RIFF" for p in clips.values())
    assert seen.count("turn") == 2


def test_wrong_token_is_an_error(server: str) -> None:
    with pytest.raises(ServerError, match="401"):
        Client(server, "wrong").health()


def test_ref_is_uploaded_once(server: str, voices: dict[str, Voice]) -> None:
    client = Client(server, TOKEN)
    assert client.upload(voices["girl"].wav) == client.upload(voices["girl"].wav)


def test_cancel_through_the_client(server: str, voices: dict[str, Voice]) -> None:
    client = Client(server, TOKEN)
    job = client.submit([{"id": "a", "voice": "girl", "text": "x"}], voices, {"fake_delay": 5})
    time.sleep(0.5)
    assert client.cancel(job) in {"cancelling", "cancelled"}
    for _ in range(100):
        if client.state(job)["state"] == "cancelled":
            break
        time.sleep(0.1)
    assert client.state(job)["state"] == "cancelled"
    assert [row["id"] for row in client.jobs()] == [job]


def test_cli_render_and_health(server: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job = {
        "turns": [{"id": "a", "voice": "girl", "text": "hello"}],
        "voices": {"girl": {"wav": "girl.wav", "transcript": "privet"}},
    }
    (tmp_path / "girl.wav").write_bytes(b"RIFF-ref")
    (tmp_path / "job.json").write_text(json.dumps(job))
    assert cli.main(["--url", server, "--token", TOKEN, "render", str(tmp_path / "job.json"), "--out", str(tmp_path / "o")]) == 0
    assert (tmp_path / "o" / "a.wav").exists()
    capsys.readouterr()
    assert cli.main(["--url", server, "--token", TOKEN, "health"]) == 0
    assert json.loads(capsys.readouterr().out)["slots"] == 1
    assert cli.main(["--url", server, "--token", TOKEN, "jobs"]) == 0


def test_cli_without_a_server_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VOICEBOX", raising=False)
    monkeypatch.delenv("VOICEBOX_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="VOICEBOX"):
        cli.main(["health"])


def test_cli_help_exits_zero() -> None:
    done = subprocess.run([str(Path(sys.executable).parent / "voicebox"), "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0
    assert "render" in done.stdout


def test_server_help_exits_zero() -> None:
    done = subprocess.run([str(Path(sys.executable).parent / "voicebox-server"), "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0
    assert "--port" in done.stdout


@pytest.mark.parametrize("script", ["src/voicebox/__main__.py", "src/voicebox/cli.py"])
def test_scripts_run_directly_with_help(script: str) -> None:
    done = subprocess.run([sys.executable, script, "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0
    assert "usage" in done.stdout


def test_transcribe_returns_the_agent_text_or_the_json(server: str, tmp_path: Path) -> None:
    audio = tmp_path / "talk.m4a"
    audio.write_bytes(b"not-really-m4a")
    client = Client(server, TOKEN)
    seen: list[str] = []
    text = client.transcribe(audio, diarize=True, on_event=lambda e: seen.append(str(e["kind"])))
    assert "[00:00] S1: w0 w1 w2" in text
    assert "transcript" in seen
    assert len(json.loads(client.transcribe(audio, json_result=True))["words"]) == 6
