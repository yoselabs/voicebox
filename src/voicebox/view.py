"""The agent-facing text of a transcript: timestamps kept, same-speaker words joined, a new line every minute."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from any_stt import Transcript, Word

MINUTE = 60.0


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def blocks(words: tuple[Word, ...]) -> list[list[Word]]:
    """Cut where the speaker changes or the clock minute turns; a speaker's words inside one minute stay one line."""
    out: list[list[Word]] = []
    for word in words:
        if out and out[-1][-1].speaker == word.speaker and int(out[-1][0].start // MINUTE) == int(word.start // MINUTE):
            out[-1].append(word)
        else:
            out.append([word])
    return out


def agent_view(transcript: Transcript) -> str:
    """A short header, then `[MM:SS] S1: text` lines (no label when speakers were not asked for)."""
    p = transcript.provenance
    diarized = p.diarizer.get("status") == "ok"
    head = [
        "---",
        f"audio_seconds: {round(p.audio_seconds, 1)}",
        f"speakers: {len(transcript.speakers)}" if diarized else "speakers: not_run",
        f"transcriber: {p.model}",
        "---",
    ]
    lines = []
    for block in blocks(transcript.words):
        who = f"{block[0].speaker}: " if block[0].speaker else ""
        lines.append(f"[{clock(block[0].start)}] {who}{' '.join(w.text for w in block)}")
    return "\n".join([*head, *lines]) + "\n"
