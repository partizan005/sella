#!/usr/bin/env python3
"""Regression gate for DZ Tooling 3.2 security remediation."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECT = ROOT / "requirements.in"
LOCK = ROOT / "requirements.txt"
LOCK_HASH = ROOT / "requirements.lock.sha256"
DOCKERFILE = ROOT / "Dockerfile"
BOT_REQUIREMENTS = ROOT / "bot/requirements.txt"

PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;]+)$")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_SECURITY_REMEDIATION: {message}")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = PIN_RE.fullmatch(line)
        require(match is not None, f"{path.name} contains a non-exact pin: {line}")
        name, version = match.groups()
        result[normalize(name)] = version
    return result


direct = pins(DIRECT)
locked = pins(LOCK)
docker = DOCKERFILE.read_text(encoding="utf-8")
bot_requirements = BOT_REQUIREMENTS.read_text(encoding="utf-8")

require(direct.get("aiohttp") == "3.14.3", "aiohttp direct pin must remain 3.14.3")
require(locked.get("aiohttp") == "3.14.3", "aiohttp lock pin must remain 3.14.3")
require(locked.get("h2") == "4.4.1", "h2 lock pin must remain 4.4.1")
require(locked.get("hpack") == "4.2.0", "h2-compatible hpack pin changed unexpectedly")
require(locked.get("hyperframe") == "6.1.0", "h2-compatible hyperframe pin changed unexpectedly")

require("aiohttp==3.14.1" not in LOCK.read_text(encoding="utf-8"), "vulnerable aiohttp pin returned")
require("h2==4.4.0" not in LOCK.read_text(encoding="utf-8"), "vulnerable h2 pin returned")

hash_parts = LOCK_HASH.read_text(encoding="ascii").strip().split()
require(len(hash_parts) == 2 and hash_parts[1] == "requirements.txt", "invalid dependency lock hash format")
canonical = LOCK.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
require(
    hashlib.sha256(canonical).hexdigest() == hash_parts[0].lower(),
    "requirements.lock.sha256 does not match canonical requirements.txt",
)

require("groupadd --system dz" in docker, "Dockerfile must create the DZ runtime group")
require("useradd --system --gid dz" in docker, "Dockerfile must create the DZ runtime user")
require("COPY --chown=dz:dz bot /app/bot" in docker, "application files must be owned by DZ runtime user")
require(re.search(r"(?m)^USER\s+dz\s*$", docker) is not None, "Dockerfile must switch to USER dz")
require(re.search(r"(?m)^USER\s+(?:0|root)(?::|\s|$)", docker) is None, "Dockerfile must not switch back to root")
require("EXPOSE 8080" in docker, "production HTTP port contract changed")
require('CMD ["python", "runtime_entrypoint.py"]' in docker, "production runtime entrypoint changed")

require("-r ../requirements.txt" in bot_requirements, "Timeweb builder must keep using root production lock")
require(not (ROOT / ".trivyignore").exists(), "security findings must not be suppressed with .trivyignore")

print(
    "TOOLING_SECURITY_REMEDIATION_OK: aiohttp 3.14.3 and h2 4.4.1 are pinned, "
    "canonical dependency hash matches, Docker runtime is non-root USER dz, Timeweb still "
    "uses the single root production lock, and no Trivy suppression file exists."
)
