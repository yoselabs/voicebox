"""What a worker renders a turn with. `fake` writes a tone (tests, smoke); `drama3` is the real model."""

from __future__ import annotations

import math
import struct
import time
import wave
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from voicebox.spec import Ref, Turn


@dataclass(frozen=True, slots=True)
class Request:
    turn: Turn
    ref: Ref
    ref_wav: Path
    out: Path
    settings: dict[str, object]
    emit: Callable[..., None]
    """Report progress: emit("log", line=...) or any other event kind; it is streamed to the client live."""


class Renderer(Protocol):
    def render(self, req: Request) -> float:
        """Write the turn's clip to `req.out` and return its length in seconds."""
        ...


class FakeRenderer:
    """A tone as long as the text, after a pause of settings["fake_delay"] seconds."""

    def render(self, req: Request) -> float:
        time.sleep(float(str(req.settings.get("fake_delay", 0))))
        rate = 16000
        seconds = max(0.1, len(req.turn.text) / 30)
        frames = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(int(rate * seconds)))
        with wave.open(str(req.out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(frames)
        return seconds


def load(name: str) -> Renderer:
    if name == "fake":
        return FakeRenderer()
    if name == "drama3":
        from voicebox.drama3 import Drama3Renderer  # noqa: PLC0415  the model stack is optional

        return Drama3Renderer()
    message = f"unknown renderer {name!r}"
    raise ValueError(message)
