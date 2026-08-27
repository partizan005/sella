#!/usr/bin/env python3
"""Static safety gate for DZ Tooling 3.1 security scan foundation."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECURITY_REQUIREMENTS = ROOT / "requirements-security.txt"
TOOL_CONFIG = ROOT / "tooling/security-tools.json"
SCAN_SCRIPT = ROOT / "scripts/tooling_security_scan.ps1"
PROD_REQUIREMENTS = ROOT / "requirements.txt"
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
WORKFLOW = ROOT / ".github/workflows/dz-regression.yml"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_SECURITY_SCAN_REGRESSION: {message}")


security_requirements = SECURITY_REQUIREMENTS.read_text(encoding="utf-8")
scan_script = SCAN_SCRIPT.read_text(encoding="utf-8")
prod_requirements = PROD_REQUIREMENTS.read_text(encoding="utf-8")
dev_requirements = DEV_REQUIREMENTS.read_text(encoding="utf-8")
workflow = WORKFLOW.read_text(encoding="utf-8")
config = json.loads(TOOL_CONFIG.read_text(encoding="utf-8"))

require(
    security_requirements.strip().endswith("pip-audit==2.10.1"),
    "pip-audit must remain exactly pinned at 2.10.1 in the security-only manifest",
)
require(
    "pip-audit" not in prod_requirements.lower(),
    "pip-audit leaked into production requirements.txt",
)
require(
    "pip-audit" not in dev_requirements.lower(),
    "pip-audit must stay separated from general pytest development dependencies",
)

trivy = config.get("trivy") or {}
pip_audit = config.get("pip_audit") or {}
require(pip_audit.get("version") == "2.10.1", "pip-audit tool metadata drifted")
require(trivy.get("version") == "0.73.0", "Trivy must remain pinned at 0.73.0")
require(
    trivy.get("checksums_sha256")
    == "36890275ffdff13025e9bd9fe039724c6e36bf58e698499856b801f619046fe2",
    "official Trivy checksum-manifest trust anchor drifted",
)
require(
    trivy.get("windows_amd64_asset") == "trivy_0.73.0_Windows-64bit.zip",
    "unexpected pinned Windows Trivy asset",
)
for field in ("checksums_url", "windows_amd64_url"):
    value = str(trivy.get(field) or "")
    require(
        value.startswith("https://github.com/aquasecurity/trivy/releases/download/v0.73.0/"),
        f"Trivy {field} must point only to the pinned official GitHub release",
    )

for marker in (
    "$env:TEMP",
    "requirements-security.txt",
    "tooling\\security-tools.json",
    "Get-FileHash -Algorithm SHA256",
    "Trivy official checksum manifest SHA256 mismatch",
    "Downloaded Trivy archive SHA256 mismatch",
    "--scanners vuln,misconfig,secret",
    "--severity HIGH,CRITICAL",
    "--exit-code 0",
    "--skip-dirs .git",
    "--skip-dirs node_modules",
    "-r $ProductionRequirements",
    "--format json",
    "DZ_SECURITY_BASELINE_FINDINGS_REQUIRE_TRIAGE",
    "Never print matched secret content",
):
    require(marker in scan_script, f"security scanner safety marker missing: {marker!r}")

for forbidden in (
    ".trivyignore",
    "--ignore-unfixed",
    "--ignorefile",
    "--skip-files",
    "--severity LOW",
    "--severity MEDIUM",
    "pip install -r requirements.txt",
    "pip install --upgrade",
    "git add",
    "git commit",
    "git push",
):
    require(
        forbidden.lower() not in scan_script.lower(),
        f"baseline scanner contains forbidden suppression/mutation behavior: {forbidden!r}",
    )

require(
    "pip-audit" not in workflow.lower() and "trivy" not in workflow.lower(),
    "Tooling 3.1 must not consume exhausted GitHub-hosted CI quota",
)
require(
    "DZ_SECURITY_BASELINE_CLEAN" in scan_script,
    "scanner must distinguish a clean baseline from findings requiring triage",
)

print(
    "TOOLING_SECURITY_SCAN_REGRESSION_OK: pip-audit 2.10.1 and Trivy 0.73.0 are "
    "security-tooling-only; Trivy downloads are anchored to the official release checksum "
    "manifest; reports stay in TEMP; HIGH/CRITICAL vulnerability, misconfiguration and "
    "secret scanning has no ignore/suppression policy; baseline findings are reported for "
    "triage without changing production code, dependency manifests, SQL, or hosted CI."
)
