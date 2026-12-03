"""The job a client submits: turns to speak (kind speak) or audio to transcribe (kind transcribe), and settings."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import ClassVar

_ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_SHA = re.compile(r"[0-9a-f]{64}")
_EXT = re.compile(r"[a-z0-9]{1,5}")


class SpecError(ValueError):
    """The submitted job is malformed; the message says which part."""


@dataclass(frozen=True, slots=True)
class Turn:
    id: str
    voice: str
    text: str


@dataclass(frozen=True, slots=True)
class Ref:
    sha256: str
    transcript: str


@dataclass(frozen=True, slots=True)
class Spec:
    kind: ClassVar[str] = "speak"
    turns: tuple[Turn, ...]
    refs: dict[str, Ref]
    settings: dict[str, object] = field(default_factory=dict)

    @classmethod
    def parse(cls, raw: object) -> Spec:
        if not isinstance(raw, dict):
            message = "job must be a JSON object"
            raise SpecError(message)
        refs = _refs(raw.get("refs"))
        turns = _turns(raw.get("turns"), refs)
        settings = raw.get("settings", {})
        if not isinstance(settings, dict):
            message = "settings must be an object"
            raise SpecError(message)
        return cls(turns, refs, settings)

    def to_json(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "turns": [{"id": t.id, "voice": t.voice, "text": t.text} for t in self.turns],
            "refs": {v: {"sha256": r.sha256, "transcript": r.transcript} for v, r in self.refs.items()},
            "settings": self.settings,
        }


def _refs(raw: object) -> dict[str, Ref]:
    if not isinstance(raw, dict) or not raw:
        message = "refs must be a non-empty object: voice -> {sha256, transcript}"
        raise SpecError(message)
    out: dict[str, Ref] = {}
    for voice, entry in raw.items():
        sha = entry.get("sha256") if isinstance(entry, dict) else None
        transcript = entry.get("transcript") if isinstance(entry, dict) else None
        if not isinstance(sha, str) or not _SHA.fullmatch(sha) or not isinstance(transcript, str):
            message = f"ref {voice!r} needs a 64-hex sha256 and a transcript"
            raise SpecError(message)
        out[str(voice)] = Ref(sha, transcript)
    return out


def _turns(raw: object, refs: dict[str, Ref]) -> tuple[Turn, ...]:
    if not isinstance(raw, list) or not raw:
        message = "turns must be a non-empty list"
        raise SpecError(message)
    turns: list[Turn] = []
    for item in raw:
        if not isinstance(item, dict):
            message = "each turn must be an object"
            raise SpecError(message)
        tid, voice, text = item.get("id"), item.get("voice"), item.get("text")
        if not isinstance(tid, str) or not _ID.fullmatch(tid):
            message = f"turn id {tid!r} must match [A-Za-z0-9_.-]{{1,64}}"
            raise SpecError(message)
        if not isinstance(voice, str) or voice not in refs:
            message = f"turn {tid}: voice {voice!r} has no ref"
            raise SpecError(message)
        if not isinstance(text, str) or not text.strip():
            message = f"turn {tid}: text is empty"
            raise SpecError(message)
        turns.append(Turn(tid, voice, text))
    if len({t.id for t in turns}) != len(turns):
        message = "turn ids must be unique"
        raise SpecError(message)
    return tuple(turns)


@dataclass(frozen=True, slots=True)
class TranscribeSpec:
    """Audio already uploaded under /refs/<sha256>; `ext` names its container (m4a, mp3, wav) for the decoder."""

    kind: ClassVar[str] = "transcribe"
    sha256: str
    ext: str
    diarize: bool = False
    settings: dict[str, object] = field(default_factory=dict)

    @classmethod
    def parse(cls, raw: dict[str, object]) -> TranscribeSpec:
        audio = raw.get("audio")
        sha = audio.get("sha256") if isinstance(audio, dict) else None
        ext = audio.get("ext", "wav") if isinstance(audio, dict) else None
        if not isinstance(sha, str) or not _SHA.fullmatch(sha) or not isinstance(ext, str) or not _EXT.fullmatch(ext):
            message = "audio needs a 64-hex sha256 and an ext like wav, m4a, mp3"
            raise SpecError(message)
        diarize = raw.get("diarize", False)
        settings = raw.get("settings", {})
        if not isinstance(diarize, bool) or not isinstance(settings, dict):
            message = "diarize must be true or false and settings an object"
            raise SpecError(message)
        return cls(sha, ext, diarize, settings)

    def to_json(self) -> dict[str, object]:
        return {"kind": self.kind, "audio": {"sha256": self.sha256, "ext": self.ext}, "diarize": self.diarize, "settings": self.settings}


Job = Spec | TranscribeSpec


def parse_job(raw: object) -> Job:
    """A speak job (the default kind) or a transcribe job, by the `kind` field."""
    if isinstance(raw, dict) and raw.get("kind") == "transcribe":
        return TranscribeSpec.parse(raw)
    if isinstance(raw, dict) and raw.get("kind", "speak") != "speak":
        message = f"kind {raw['kind']!r} is not speak or transcribe"
        raise SpecError(message)
    return Spec.parse(raw)
