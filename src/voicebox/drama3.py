"""The real renderer: Fish Drama 3 through any-speech. Replaced by the any-speech synthesis port when it lands."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from voicebox.renderers import Request


class Drama3Renderer:
    def render(self, req: Request) -> float:
        message = f"drama3 is not wired to any-speech yet (turn {req.turn.id})"
        raise NotImplementedError(message)
