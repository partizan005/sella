#!/usr/bin/env python3
"""Small regression guard for NEVO browser trust boundaries.

Run before deployment:
    python scripts/security_regression_check.py

This does not replace a full security audit. It prevents the most important
Stage 1/2/3 regressions: accessing private data or uploading media directly
with the public Supabase browser client.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "webapp"

FORBIDDEN = {
    "direct browser access to orders": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]orders['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to favorites": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]favorites['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to shop subscriptions": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]shop_subscriptions['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to Supabase Storage": re.compile(
        r"\b(?:db|supabase)\s*\.\s*storage\b|\.storage\s*\.\s*from\s*\(",
        re.IGNORECASE,
    ),
}

violations: list[str] = []
for path in WEBAPP.rglob("*"):
    if path.suffix.lower() not in {".html", ".js"} or not path.is_file():
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for label, pattern in FORBIDDEN.items():
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{path.relative_to(ROOT)}:{line}: {label}")

if violations:
    print("SECURITY REGRESSION DETECTED", file=sys.stderr)
    for item in violations:
        print(f"- {item}", file=sys.stderr)
    raise SystemExit(1)

print("Security regression check passed: private data and media uploads are backend-only.")
