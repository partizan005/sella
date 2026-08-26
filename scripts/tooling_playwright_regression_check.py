#!/usr/bin/env python3
"""Static regression gate for DZ Tooling 1 Playwright E2E foundation."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package.json"
CONFIG = ROOT / "playwright.config.js"
FIXTURE = ROOT / "tests/e2e/telegram-fixture.js"
SPEC = ROOT / "tests/e2e/telegram-shell.spec.js"
GITIGNORE = ROOT / ".gitignore"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PLAYWRIGHT_REGRESSION: {message}")


package = json.loads(PACKAGE.read_text(encoding="utf-8"))
config = CONFIG.read_text(encoding="utf-8")
fixture = FIXTURE.read_text(encoding="utf-8")
spec = SPEC.read_text(encoding="utf-8")
gitignore = GITIGNORE.read_text(encoding="utf-8-sig")

require(package.get("private") is True, "tooling package must remain private")
require(
    package.get("devDependencies", {}).get("@playwright/test") == "1.62.1",
    "Playwright version must stay explicitly pinned to the audited stable version",
)
require(not package.get("dependencies"), "Playwright tooling must not create production Node dependencies")

for marker in (
    "python -m http.server",
    "--directory webapp",
    "chromium-mobile",
    "webkit-iphone",
    "devices['Pixel 7']",
    "devices['iPhone 15']",
    "trace: 'retain-on-failure'",
    "screenshot: 'only-on-failure'",
    "video: 'retain-on-failure'",
):
    require(marker in config, f"Playwright config marker missing: {marker!r}")

for marker in (
    "page.addInitScript",
    "window.Telegram = { WebApp: webApp }",
    "https://telegram.org/js/telegram-web-app.js",
    "https://nevo-api.twc1.net/**",
    "https://afuqlhopqxuxiyrmckwo.supabase.co/**",
    "MOCK_INIT_DATA",
):
    require(marker in fixture, f"deterministic Telegram/network fixture marker missing: {marker!r}")

for forbidden in (
    "BOT_TOKEN=",
    "SUPABASE_SERVICE_ROLE_KEY=",
    "PLATEGA_SECRET=",
    "Bearer eyJ",
):
    require(forbidden not in fixture and forbidden not in spec, f"secret-like material leaked into E2E source: {forbidden!r}")

for marker in (
    "nevo-telegram-only-session",
    "disableVerticalSwipes",
    "data-nevo-theme",
    "x-telegram-init-data",
    "X-DZ-E2E-Probe",
):
    require(marker in spec, f"first-wave Telegram shell contract missing: {marker!r}")

for marker in (
    "node_modules/",
    "playwright-report/",
    "test-results/",
):
    require(marker in gitignore, f"Playwright artifact ignore missing: {marker!r}")

require("playwright" not in (ROOT / "requirements.txt").read_text(encoding="utf-8").lower(),
        "Playwright must not enter production Python requirements")

print(
    "TOOLING_PLAYWRIGHT_REGRESSION_OK: development-only Playwright is pinned; "
    "real webapp shell runs behind deterministic Telegram/API mocks on mobile Chromium and WebKit; "
    "no production credentials, database writes, or Python runtime dependencies are introduced."
)
