"""`voicebox`: talk to a server from the shell. URL and token come from --url/--token or VOICEBOX and VOICEBOX_TOKEN."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from voicebox.client import Client, Voice


def _client(args: argparse.Namespace) -> Client:
    url = args.url or os.environ.get("VOICEBOX")
    token = args.token or os.environ.get("VOICEBOX_TOKEN")
    if not url or not token:
        sys.exit("set --url and --token, or VOICEBOX and VOICEBOX_TOKEN")
    return Client(url, token)


def _show(event: dict[str, object]) -> None:
    sys.stderr.write(json.dumps(event, ensure_ascii=False) + "\n")


def _render(args: argparse.Namespace) -> int:
    job = json.loads(Path(args.job).read_text())
    base = Path(args.job).parent
    voices = {name: Voice(base / v["wav"], v["transcript"]) for name, v in job["voices"].items()}
    clips = _client(args).render(job["turns"], voices, Path(args.out), job.get("settings"), on_event=_show)
    sys.stdout.write(json.dumps({k: str(v) for k, v in clips.items()}) + "\n")
    return 0


def _transcribe(args: argparse.Namespace) -> int:
    text = _client(args).transcribe(Path(args.audio), diarize=args.diarize, json_result=args.json, on_event=_show)
    sys.stdout.write(text)
    return 0


def _simple(args: argparse.Namespace) -> int:
    client = _client(args)
    result = {"health": client.health, "jobs": client.jobs}.get(args.cmd)
    out = result() if result else (client.state(args.id) if args.cmd == "status" else {"state": client.cancel(args.id)})
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voicebox", description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--token")
    sub = parser.add_subparsers(dest="cmd", required=True)
    render = sub.add_parser("render", help="render a job file: {turns, voices: {name: {wav, transcript}}, settings}")
    render.add_argument("job")
    render.add_argument("--out", required=True)
    render.set_defaults(run=_render)
    stt = sub.add_parser("transcribe", help="audio file in, agent text out: [MM:SS] S1: text per speaker per minute")
    stt.add_argument("audio")
    stt.add_argument("--diarize", action="store_true", help="label who speaks (S1, S2, ...)")
    stt.add_argument("--json", action="store_true", help="the full transcript (every word with times) instead of the text")
    stt.set_defaults(run=_transcribe)
    for name in ("health", "jobs"):
        sub.add_parser(name).set_defaults(run=_simple)
    for name in ("status", "cancel"):
        one = sub.add_parser(name)
        one.add_argument("id")
        one.set_defaults(run=_simple)
    args = parser.parse_args(argv)
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())
