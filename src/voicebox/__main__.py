"""`voicebox-server`: the render queue. Every option also reads an environment variable (VOICEBOX_HOME, _HOST, _PORT, _RENDERER, _JOBS)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import asgi_token_gate as tg
import uvicorn

from voicebox.app import build
from voicebox.runner import worker_command
from voicebox.store import Store, default_home


def main(argv: list[str] | None = None) -> None:
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="voicebox-server", description=__doc__)
    parser.add_argument("--home", type=Path, default=default_home(), help="state folder: jobs, reference voices, token (default ~/voicebox)")
    parser.add_argument("--host", default=env("VOICEBOX_HOST", "0.0.0.0"), help="address to listen on")  # noqa: S104
    parser.add_argument("--port", type=int, default=int(env("VOICEBOX_PORT", "8790")))
    parser.add_argument("--renderer", default=env("VOICEBOX_RENDERER", "drama3"), help="drama3 (the model) or fake (a tone, for tests)")
    parser.add_argument("--jobs", type=int, default=int(env("VOICEBOX_JOBS", "1")), help="jobs rendered at once")
    args = parser.parse_args(argv)
    os.environ["VOICEBOX_HOME"] = str(args.home)  # the worker children read it
    store = Store(args.home)
    token = tg.stable_token(args.home / "token")
    app = build(store, token, worker_command(args.renderer), jobs=args.jobs)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
