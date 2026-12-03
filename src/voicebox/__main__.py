"""`voicebox-server`: the render queue. Every option also reads an environment variable (VOICEBOX_HOME, _HOST, _PORT, _RENDERER, _JOBS, _TRANSCRIBE_JOBS)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import asgi_token_gate as tg
import uvicorn
from any_work import Exponential, NoRetry, RetryPolicy

from voicebox.app import build
from voicebox.runner import worker_command
from voicebox.store import Store, default_home


def retry_policy(retries: int, seconds: float) -> RetryPolicy:
    return NoRetry() if retries <= 0 else Exponential(max_attempts=retries + 1, base=seconds, cap=600.0)


def main(argv: list[str] | None = None) -> None:
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="voicebox-server", description=__doc__)
    parser.add_argument("--home", type=Path, default=default_home(), help="state folder: jobs, reference voices, token (default ~/voicebox)")
    parser.add_argument("--host", default=env("VOICEBOX_HOST", "0.0.0.0"), help="address to listen on")  # noqa: S104
    parser.add_argument("--port", type=int, default=int(env("VOICEBOX_PORT", "8790")))
    parser.add_argument("--renderer", default=env("VOICEBOX_RENDERER", "drama3"), help="drama3 (the model) or fake (a tone, for tests)")
    parser.add_argument("--jobs", type=int, default=int(env("VOICEBOX_JOBS", "1")), help="jobs rendered at once")
    parser.add_argument("--transcribe-jobs", type=int, default=int(env("VOICEBOX_TRANSCRIBE_JOBS", "2")), help="transcriptions run at once (own lane)")
    parser.add_argument("--retries", type=int, default=int(env("VOICEBOX_RETRIES", "2")), help="times a failed job is tried again (0: never)")
    parser.add_argument("--retry-seconds", type=float, default=float(env("VOICEBOX_RETRY_SECONDS", "10")), help="first wait before a retry; doubles each time")
    args = parser.parse_args(argv)
    os.environ["VOICEBOX_HOME"] = str(args.home)  # the worker children read it
    store = Store(args.home)
    token = tg.stable_token(args.home / "token")
    app = build(
        store, token, worker_command(args.renderer), jobs=args.jobs, transcribe_jobs=args.transcribe_jobs, retry=retry_policy(args.retries, args.retry_seconds)
    )
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
