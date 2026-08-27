#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 4.1 Ruff baseline foundation."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINT_REQUIREMENTS = ROOT / "requirements-lint.txt"
PROD_REQUIREMENTS = ROOT / "requirements.txt"
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
SECURITY_REQUIREMENTS = ROOT / "requirements-security.txt"
CONFIG = ROOT / "ruff.toml"
RUNNER = ROOT / "scripts/tooling_ruff_baseline.ps1"
GITIGNORE = ROOT / ".gitignore"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_RUFF_REGRESSION: {message}")


lint_requirements = LINT_REQUIREMENTS.read_text(encoding="utf-8")
prod = PROD_REQUIREMENTS.read_text(encoding="utf-8")
dev = DEV_REQUIREMENTS.read_text(encoding="utf-8")
security = SECURITY_REQUIREMENTS.read_text(encoding="utf-8")
config = CONFIG.read_text(encoding="utf-8")
runner = RUNNER.read_text(encoding="utf-8")
gitignore = GITIGNORE.read_text(encoding="utf-8-sig")

require(
    lint_requirements.strip().endswith("ruff==0.16.4"),
    "Ruff must remain pinned to 0.16.4 for the Tooling 4.1 baseline",
)
require("ruff" not in prod.lower(), "Ruff leaked into production requirements.txt")
require("ruff" not in dev.lower(), "Ruff should remain isolated from pytest requirements-dev.txt")
require("ruff" not in security.lower(), "Ruff should remain isolated from security tooling requirements")

for marker in (
    'target-version = "py311"',
    'select = ["E4", "E7", "E9", "F"]',
    'cache-dir = ".ruff_cache"',
):
    require(marker in config, f"Ruff config marker missing: {marker!r}")

for marker in (
    "--output-format json",
    "--output-file $Report",
    "--exit-zero",
    "bot scripts tests/backend",
    "DZ_RUFF_BASELINE_FINDINGS_REQUIRE_TRIAGE",
):
    require(marker in runner, f"Ruff baseline runner marker missing: {marker!r}")

for forbidden in (
    "--fix",
    "--unsafe-fixes",
    "ruff format",
    ".ruffignore",
):
    require(forbidden not in runner.lower(), f"Ruff baseline must not auto-modify/suppress code: {forbidden}")

require(".ruff_cache/" in gitignore, "Ruff cache is not ignored")

print(
    "TOOLING_RUFF_REGRESSION_OK: Ruff 0.16.4 is isolated from production/test/security "
    "dependencies; Python 3.11 correctness rules E4/E7/E9/F scan bot, scripts and backend "
    "tests in baseline-only mode with no fixes, formatter or suppressions."
)
