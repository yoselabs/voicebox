"""The real renderer's glue, with any-speech's scripted synthesizer instead of the model."""

from __future__ import annotations

import wave
from typing import TYPE_CHECKING

import numpy as np
from any_speech import Clip
from any_speech.testing import FakeSynthesizer

from voicebox.drama3 import Drama3Renderer
from voicebox.renderers import Request
from voicebox.spec import Ref, Turn

if TYPE_CHECKING:
    from pathlib import Path


def tone(seconds: float = 1.0, rate: int = 24000) -> Clip:
    t = np.arange(int(rate * seconds)) / rate
    return Clip((0.5 * np.sin(2 * np.pi * 200 * t)).astype(np.float32), rate)


def request(tmp_path: Path, events: list[tuple[str, dict[str, object]]], **settings: object) -> Request:
    def emit(kind: str, **fields: object) -> None:
        events.append((kind, fields))

    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"x")
    return Request(Turn("t0", "girl", "hello"), Ref("a" * 64, "privet"), ref, tmp_path / "t0.wav", settings, emit)


def test_renders_a_clip_without_the_speech_check(tmp_path: Path) -> None:
    synth = FakeSynthesizer(default=tone(1.0))
    seconds = Drama3Renderer(synth).render(request(tmp_path, [], check_speech=False))
    assert round(seconds, 1) == 1.0
    with wave.open(str(tmp_path / "t0.wav")) as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, 24000, 24000)
    assert len(synth.calls) >= 1


def test_seed_is_per_voice_unless_free(tmp_path: Path) -> None:
    seeded, free = FakeSynthesizer(default=tone()), FakeSynthesizer(default=tone())
    Drama3Renderer(seeded).render(request(tmp_path, [], check_speech=False))
    Drama3Renderer(free).render(request(tmp_path, [], check_speech=False, free_seed=True))
    assert seeded.calls[0][1] is not None
    assert free.calls[0][1] is None
