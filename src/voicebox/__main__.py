"""`python -m voicebox`: the server. Environment: VOICEBOX_HOME, VOICEBOX_PORT, VOICEBOX_RENDERER, VOICEBOX_JOBS."""

from __future__ import annotations

import os

import asgi_token_gate as tg
import uvicorn

from voicebox.app import build
from voicebox.runner import worker_command
from voicebox.store import Store, default_home


def main() -> None:
    home = default_home()
    store = Store(home)
    token = tg.stable_token(home / "token")
    app = build(
        store,
        token,
        worker_command(os.environ.get("VOICEBOX_RENDERER", "drama3")),
        jobs=int(os.environ.get("VOICEBOX_JOBS", "1")),
    )
    uvicorn.run(
        app,
        host=os.environ.get("VOICEBOX_HOST", "0.0.0.0"),  # noqa: S104
        port=int(os.environ.get("VOICEBOX_PORT", "8790")),
        log_level="info",
    )


if __name__ == "__main__":
    main()
