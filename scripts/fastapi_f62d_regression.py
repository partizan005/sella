#!/usr/bin/env python3
"""Static safety gate for FastAPI F6.2D canonical 45/45 parity."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_F62D_REGRESSION: {message}")


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def main() -> None:
    manifest = json.loads(text("tooling/fastapi-migration-status.json"))
    operations = manifest.get("native_operations") or []
    require(manifest.get("stage") == "FastAPI F6.2D", "wrong stage")
    require(manifest.get("production_authority") is False, "production authority enabled")
    require(manifest.get("canonical_route_target") == 45, "route target changed")
    require(len(operations) == 45 and len(set(operations)) == 45, "native operations are not exactly 45 unique routes")
    for operation in (
        "POST /seller-action",
        "POST /generate-description",
        "POST /control/home/banners/save",
        "POST /control/media/upload",
    ):
        require(operation in operations, f"missing operation: {operation}")

    server = text("bot/fastapi_server.py")
    require('FASTAPI_FOUNDATION_VERSION = "FAPI.6.2D"' in server, "wrong foundation version")
    require("NATIVE_ROUTE_COUNT = 45" in server, "native count is not 45")
    require("PRODUCTION_AUTHORITY = False" in server, "production authority enabled in server")
    require('MIGRATION_PHASE = "canonical-parity-45-of-45"' in server, "wrong migration phase")
    for token in (
        "register_fastapi_admin_mutations",
        "register_fastapi_ai_description",
        "register_fastapi_control_mutations",
    ):
        require(token in server, f"missing server wiring: {token}")

    canonical = [
        "bot/fastapi_admin_mutations.py",
        "bot/fastapi_admin_mutation_service.py",
        "bot/fastapi_ai_description.py",
        "bot/fastapi_ai_description_service.py",
        "bot/fastapi_control_mutations.py",
        "bot/fastapi_control_mutation_service.py",
        "bot/fastapi_server.py",
    ]
    for path in canonical:
        source = text(path)
        require("nevo" not in source.lower(), f"legacy brand leaked into {path}")
        require("from bot.api " not in source and "import bot.api" not in source, f"legacy api imported by {path}")
        require("control_plane" not in source, f"legacy control_plane imported by {path}")

    for path in (
        "bot/fastapi_admin_mutations.py",
        "bot/fastapi_ai_description.py",
        "bot/fastapi_control_mutations.py",
    ):
        source = text(path)
        require("asyncio.to_thread" in source, f"sync SDK offload missing in {path}")

    admin = text("bot/fastapi_admin_mutations.py")
    require("ADMIN_CHAT_ID" in admin, "seller action lacks server admin authority")
    require('data.get("admin_id")' not in admin, "seller action trusts browser admin_id")

    ai = text("bot/fastapi_ai_description.py")
    require('os.getenv("GEMINI_API_KEY"' in ai, "Gemini key is not server-owned")
    require('os.getenv("GEMINI_MODEL"' in ai, "Gemini model is not server-owned")
    require('data.get("gemini' not in ai.lower(), "browser controls Gemini authority")
    require('response.headers.get("Content-Encoding")' in ai, "compressed provider/image responses not checked")
    require("follow_redirects" not in ai, "unexpected redirect-following transport")
    require("allow_redirects=False" in ai, "AI redirects are not fail-closed")

    control = text("bot/fastapi_control_mutation_service.py")
    require('"position":' not in control.split("update_payload =", 1)[1].split("update_result =", 1)[0], "banner save mutates position")
    require('"is_active":' not in control.split("update_payload =", 1)[1].split("update_result =", 1)[0], "banner save mutates is_active")
    require("RELATION_ID_MAX_LENGTH = 100" in control, "relation id parity missing")

    print("FASTAPI_F62D_REGRESSION_OK native=45 authority=false next=cutover-readiness")


if __name__ == "__main__":
    main()
