#!/usr/bin/env python3
"""Guard FastAPI migration progress and forbid premature production cutover."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
RUNTIME = ROOT / "bot/runtime_entrypoint.py"
FOUNDATION = ROOT / "bot/fastapi_server.py"
SURFACE = ROOT / "tooling/api-contract-surface.json"
STATUS = ROOT / "tooling/fastapi-migration-status.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_FOUNDATION_REGRESSION: {message}")


requirements = REQUIREMENTS.read_text(encoding="utf-8")
runtime = RUNTIME.read_text(encoding="utf-8")
foundation = FOUNDATION.read_text(encoding="utf-8")
surface = json.loads(SURFACE.read_text(encoding="utf-8"))
status = json.loads(STATUS.read_text(encoding="utf-8"))

require("fastapi==0.141.0" in requirements, "audited FastAPI pin changed")
require("uvicorn==0.52.0" in requirements, "audited Uvicorn pin changed")

# Production stays on the proven runtime until all canonical operations,
# webhooks, middleware tombstones and lifecycle hooks have parity coverage.
require('"api": BASE_DIR / "api_server.py"' in runtime, "production API switched before parity gate")
require('"bot": BASE_DIR / "bot_service.py"' in runtime, "polling bot runtime contract changed")

canonical = set(surface.get("canonical_operations") or [])
native = set(status.get("native_operations") or [])
require(len(canonical) == 45, "canonical route inventory drifted")
require((surface.get("counts") or {}).get("canonical_operations_total") == 45, "canonical route target drifted")
require(len(surface.get("middleware_tombstones") or []) == 3, "legacy tombstone inventory drifted")
require(native <= canonical, f"non-canonical native operations declared: {sorted(native - canonical)}")
require(native == {"GET /health/live"}, "F2 native operation set drifted")
require(status.get("production_authority") is False, "migration marked production-authoritative too early")

require("from aiohttp" not in foundation, "FastAPI runtime imported aiohttp directly")
require("FastAPI(" in foundation, "FastAPI application factory missing")
require('"/health/live"' in foundation, "canonical FastAPI liveness missing")
require('"/__fastapi/health/live"' in foundation, "migration diagnostic liveness missing")
require('"production_authority": False' in foundation, "migration lost non-authoritative guard")

print("FASTAPI_FOUNDATION_REGRESSION: PASS native=1/45")
