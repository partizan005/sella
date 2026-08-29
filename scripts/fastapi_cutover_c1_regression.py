#!/usr/bin/env python3
"""Static fail-closed regression gate for FastAPI Cutover C1."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_CUTOVER_C1_REGRESSION: {message}")


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def main() -> None:
    docker = read("Dockerfile")
    procfile = read("Procfile")
    selector = read("bot/runtime_entrypoint.py")
    policy = read("bot/fastapi_runtime_policy.py")
    bootstrap = read("bot/fastapi_runtime_entrypoint.py")
    readiness = read("bot/fastapi_readiness.py")
    server = read("bot/fastapi_server.py")
    status = json.loads(read("tooling/fastapi-migration-status.json"))

    require(
        (ROOT / "bot/__init__.py").is_file(),
        "bot package marker missing; legacy bot.py will shadow Docker FastAPI package imports",
    )

    require("ENV DZ_RUNTIME_TARGET=api" in docker, "Docker must default to legacy api")
    require("NEVO_RUNTIME_ROLE" not in docker, "legacy Docker runtime env returned")
    require("DZ_RUNTIME_TARGET=bot" in procfile, "Procfile bot selector is not canonical DZ")
    require("NEVO_RUNTIME_ROLE" not in procfile, "legacy Procfile runtime env returned")

    for token in (
        'RUNTIME_TARGET_ENV = "DZ_RUNTIME_TARGET"',
        '"api": BASE_DIR / "api_server.py"',
        '"bot": BASE_DIR / "bot_service.py"',
        '"fastapi": BASE_DIR / "fastapi_runtime_entrypoint.py"',
    ):
        require(token in selector, f"runtime selector missing {token}")
    require("NEVO_RUNTIME_ROLE" not in selector, "legacy runtime selector namespace returned")

    for profile in ('"shadow"', '"workers"', '"production"'):
        require(profile in policy, f"runtime profile missing {profile}")
    require(
        "external lifecycle cannot be enabled by environment alone" in policy,
        "production profile is not protected by code authority",
    )

    require(
        "PRODUCTION_AUTHORITY, create_app, resolve_port" in bootstrap,
        "FastAPI bootstrap does not consume code-level production authority",
    )
    require(
        "production_authority=PRODUCTION_AUTHORITY" in bootstrap,
        "FastAPI bootstrap does not pass production authority into profile resolution",
    )
    require(
        "runtime_lifecycle_enabled=profile.runtime_lifecycle_enabled" in bootstrap,
        "runtime lifecycle profile is not wired",
    )
    require(
        "external_lifecycle_enabled=profile.external_lifecycle_enabled" in bootstrap,
        "external lifecycle profile is not wired",
    )

    require(
        re.search(r"^PRODUCTION_AUTHORITY\s*=\s*False\s*$", server, flags=re.M) is not None,
        "C1 must keep production authority disabled",
    )
    require("def background_workers_readiness(" in readiness, "worker readiness gate missing")
    require('"background_workers"' in readiness, "worker readiness is not emitted")
    require('"not_running"' in readiness, "worker readiness does not fail closed")
    require("def external_lifecycle_readiness(" in readiness, "external lifecycle readiness gate missing")
    require('"external_lifecycle"' in readiness, "external lifecycle readiness is not emitted")

    require(status.get("stage") == "FastAPI Cutover C1", "migration status stage is stale")
    require(status.get("production_authority") is False, "migration status enabled production")
    require(len(status.get("native_operations") or []) == 45, "45/45 parity regressed")
    require(
        status.get("core_policy", {}).get("cutover_runtime_selector_fail_closed") is True,
        "status missing runtime selector gate",
    )
    require(
        status.get("core_policy", {}).get("background_worker_readiness_required") is True,
        "status missing worker readiness gate",
    )
    require(
        status.get("core_policy", {}).get("external_lifecycle_readiness_required") is True,
        "status missing external lifecycle readiness gate",
    )

    for relative in (
        "bot/fastapi_runtime_policy.py",
        "bot/fastapi_runtime_entrypoint.py",
    ):
        require("NEVO" not in read(relative).upper(), f"legacy brand leaked into {relative}")

    print(
        "FASTAPI_CUTOVER_C1_OK docker=legacy-safe fastapi=explicit "
        "profiles=shadow/workers/production authority=false worker_readiness=gated"
    )


if __name__ == "__main__":
    main()
