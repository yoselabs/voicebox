"""The real renderer: Fish Drama 3 through any-tts, with its onset retry and its heard-right check (Whisper)."""

from __future__ import annotations

import os
import wave
from typing import TYPE_CHECKING

import numpy as np
from any_stt import Slots
from any_tts import Reference
from any_tts.adapters import FishDrama3, WhisperMlx
from any_tts.slot import Gated, SynthesisSlots
from any_tts.take import PaceBook, said_right, take

from voicebox.store import default_home

if TYPE_CHECKING:
    from pathlib import Path

    from any_stt import Transcriber
    from any_tts import Clip, Synthesizer

    from voicebox.renderers import Request

RUNTIME = "voicebox"


def slots_root() -> Path:
    """The lease folder speech and transcription share, so both count against one machine-wide pool."""
    return default_home() / "slots"


def write_wav(path: Path, clip: Clip) -> None:
    """16-bit mono PCM, the same as perform's takes."""
    pcm = (np.clip(clip.samples, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(clip.sample_rate)
        w.writeframes(pcm.tobytes())


class Drama3Renderer:
    """One model per worker process, loaded on the first turn. Settings: check_speech (default true), free_seed (default false)."""

    def __init__(self, synth: Synthesizer | None = None, whisper: Transcriber | None = None) -> None:
        self._synth = synth if synth is not None else Gated(FishDrama3(runtime=RUNTIME, env=os.environ), SynthesisSlots(slots_root(), Slots.auto()))
        self._whisper = whisper
        self._paces = PaceBook()

    def render(self, req: Request) -> float:
        check = bool(req.settings.get("check_speech", True))
        free = bool(req.settings.get("free_seed", False))
        ref = Reference(req.ref_wav, req.ref.transcript)
        context = {"id": req.turn.id}
        if check and self._whisper is None:
            self._whisper = WhisperMlx(runtime=RUNTIME)  # pragma: no cover  the real model
        if check:
            clip = said_right(
                self._synth,
                req.turn.text,
                ref,
                voice=req.turn.voice,
                transcriber=self._whisper,
                free_seed=free,
                paces=self._paces,
                on_event=req.emit,
                context=context,
            )
        else:
            clip = take(self._synth, req.turn.text, ref, voice=req.turn.voice, retry=0, free_seed=free, on_event=req.emit, context=context)
        write_wav(req.out, clip)
        return len(clip.samples) / clip.sample_rate
