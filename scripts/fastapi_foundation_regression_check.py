#!/usr/bin/env python3
"""Fail closed if FastAPI foundation drifts into production before parity."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
RUNTIME = ROOT / "bot/runtime_entrypoint.py"
FOUNDATION = ROOT / "bot/fastapi_server.py"
SURFACE = ROOT / "tooling/api-contract-surface.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FASTAPI_FOUNDATION_REGRESSION: {message}")


requirements = REQUIREMENTS.read_text(encoding="utf-8")
runtime = RUNTIME.read_text(encoding="utf-8")
foundation = FOUNDATION.read_text(encoding="utf-8")
surface = json.loads(SURFACE.read_text(encoding="utf-8"))

require("fastapi==0.141.0" in requirements, "audited FastAPI pin changed")
require("uvicorn==0.52.0" in requirements, "audited Uvicorn pin changed")

# Production must remain on the proven aiohttp runtime until all 45 operations,
# webhooks, middleware tombstones and lifecycle hooks have parity coverage.
require('"api": BASE_DIR / "api_server.py"' in runtime, "production API switched before parity gate")
require('"bot": BASE_DIR / "bot_service.py"' in runtime, "polling bot runtime contract changed")

counts = surface.get("counts") or {}
require(counts.get("canonical_operations_total") == 45, "canonical route target drifted")
require(len(surface.get("canonical_operations") or []) == 45, "canonical route inventory drifted")
require(len(surface.get("middleware_tombstones") or []) == 3, "legacy tombstone inventory drifted")

require("from aiohttp" not in foundation, "FastAPI foundation imported aiohttp")
require("FastAPI(" in foundation, "FastAPI application factory missing")
require('"/__fastapi/health/live"' in foundation, "isolated FastAPI liveness missing")
require('"production_authority": False' in foundation, "foundation lost non-authoritative guard")

print("FASTAPI_FOUNDATION_REGRESSION: PASS")
