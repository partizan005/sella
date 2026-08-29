"""Explicit Docker bootstrap for DZ FastAPI runtime profiles."""

from __future__ import annotations

import sys
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parent
ROOT_DIR = BOT_DIR.parent
for candidate in (str(ROOT_DIR), str(BOT_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import uvicorn

from bot.fastapi_runtime_policy import resolve_fastapi_runtime_profile
from bot.fastapi_server import PRODUCTION_AUTHORITY, create_app, resolve_port
from bot.observability import log_event


def build_runtime_app():
    profile = resolve_fastapi_runtime_profile(
        production_authority=PRODUCTION_AUTHORITY,
    )
    app = create_app(
        runtime_lifecycle_enabled=profile.runtime_lifecycle_enabled,
        external_lifecycle_enabled=profile.external_lifecycle_enabled,
    )
    return app, profile


def main() -> None:
    app, profile = build_runtime_app()
    port = resolve_port()
    log_event(
        "api.fastapi_runtime.starting",
        component="runtime",
        profile=profile.name,
        runtime_lifecycle_enabled=profile.runtime_lifecycle_enabled,
        external_lifecycle_enabled=profile.external_lifecycle_enabled,
        production_authority=PRODUCTION_AUTHORITY,
        host="0.0.0.0",
        port=port,
    )

    # Temporary operational probe for the isolated Timeweb shadow stand. The
    # helper is disabled by default and refuses to run outside the shadow
    # profile, so production startup behavior is unchanged unless explicitly
    # requested on the stand.
    from bot.platega_startup_probe import start_probe_thread_if_requested

    start_probe_thread_if_requested()

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        access_log=False,
        server_header=False,
    )


if __name__ == "__main__":
    main()
