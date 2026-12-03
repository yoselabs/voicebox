"""What a worker transcribes with: any-stt's default engine (Parakeet v3 through FluidAudio), diarization when the job asks.

`VOICEBOX_TRANSCRIBER=fake` swaps in scripted words for tests and smoke runs."""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from any_stt import Speech, Transcript

    from voicebox.spec import TranscribeSpec
    from voicebox.store import Store


def speech(*, diarize: bool) -> Speech:
    from any_stt import default_diarizer, default_speech  # noqa: PLC0415  the model stack is optional

    env, home = dict(os.environ), Path.home()
    if os.environ.get("VOICEBOX_TRANSCRIBER") == "fake":
        return _fake(diarize=diarize, home=home)
    from voicebox.drama3 import slots_root  # noqa: PLC0415

    diarizer = default_diarizer(env=env, home=home) if diarize else None
    root = slots_root()
    root.mkdir(parents=True, exist_ok=True)
    return default_speech(diarizer=diarizer, leases_root=root, env=env, home=home)


def _fake(*, diarize: bool, home: Path) -> Speech:
    from any_stt import Pipeline, Slots, Speech, Word  # noqa: PLC0415
    from any_stt.testing import FakeDiarizer, FakeTranscriber  # noqa: PLC0415
    from any_stt.words import Turn  # noqa: PLC0415

    words = [Word(f"w{i}", i * 20.0, i * 20.0 + 1.0, 1.0, None) for i in range(6)]  # one every 20 s: three per minute
    turns = [Turn(0.0, 70.0, "S1"), Turn(70.0, 130.0, "S2")]
    pipeline = Pipeline(FakeTranscriber(words), FakeDiarizer(turns) if diarize else None, probe=lambda _: 130.0)  # the audio is not real
    leases = home / "leases"
    leases.mkdir(parents=True, exist_ok=True)
    return Speech(pipeline, leases, Slots(transcribe=1, diarize=1, total=2))


def transcribe(store: Store, job_dir: Path, spec: TranscribeSpec) -> int:
    from voicebox.worker import emit  # noqa: PLC0415

    audio = job_dir / f"audio.{spec.ext}"
    audio.unlink(missing_ok=True)
    audio.symlink_to(store.ref_path(spec.sha256))
    emit("transcribe_start", diarize=spec.diarize)
    started = time.monotonic()
    transcript: Transcript = asyncio.run(speech(diarize=spec.diarize).transcribe(audio, job_dir / "transcript.json"))
    emit("transcript", seconds=round(time.monotonic() - started, 2), audio_seconds=round(transcript.provenance.audio_seconds, 1))
    return 0
