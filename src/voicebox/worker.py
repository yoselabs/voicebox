"""The child process of one job: renders its turns one by one (speak) or transcribes its audio (transcribe); prints a JSON event per line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from voicebox.renderers import Request, load
from voicebox.spec import TranscribeSpec
from voicebox.store import Store, default_home
from voicebox.transcribers import transcribe


def emit(kind: str, **fields: object) -> None:
    sys.stdout.write(json.dumps({"kind": kind, **fields}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("job_dir", type=Path)
    parser.add_argument("--renderer", default=os.environ.get("VOICEBOX_RENDERER", "drama3"))
    args = parser.parse_args(argv)
    store = Store(default_home())
    spec = store.spec(args.job_dir.name)
    if isinstance(spec, TranscribeSpec):
        return transcribe(store, args.job_dir, spec)
    renderer = load(args.renderer)
    for turn in spec.turns:
        ref = spec.refs[turn.voice]
        emit("turn_start", id=turn.id, voice=turn.voice)
        out = store.clip(args.job_dir.name, turn.id)
        seconds = renderer.render(Request(turn, ref, store.ref_path(ref.sha256), out, spec.settings, emit))
        emit("turn", id=turn.id, seconds=round(seconds, 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
