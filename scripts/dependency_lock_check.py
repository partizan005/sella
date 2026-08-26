from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECT = ROOT / "requirements.in"
LOCK = ROOT / "requirements.txt"
HASH_FILE = ROOT / "requirements.lock.sha256"

PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;]+)$")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}

    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(),
        start=1,
    ):
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        match = PIN_RE.fullmatch(line)
        if not match:
            raise SystemExit(
                f"{path.name}:{line_number}: dependency is not exactly pinned: {line}"
            )

        name, version = match.groups()
        key = normalize(name)

        if key in pins:
            raise SystemExit(f"{path.name}: duplicate dependency: {name}")

        pins[key] = version

    if not pins:
        raise SystemExit(f"{path.name}: no dependencies found")

    return pins


def main() -> None:
    direct = parse_pins(DIRECT)
    lock = parse_pins(LOCK)

    for package, expected_version in direct.items():
        actual_version = lock.get(package)

        if actual_version is None:
            raise SystemExit(f"requirements.txt: missing direct dependency {package}")

        if actual_version != expected_version:
            raise SystemExit(
                f"requirements.txt: {package}={actual_version}, expected {expected_version}"
            )

    hash_parts = HASH_FILE.read_text(encoding="ascii").strip().split()

    if len(hash_parts) != 2 or hash_parts[1] != "requirements.txt":
        raise SystemExit("requirements.lock.sha256: invalid format")

    expected_hash = hash_parts[0].lower()

    # Git may materialize text files with CRLF on Windows while the
    # repository stores the canonical lock with LF. Verify dependency
    # content, not platform-specific checkout line endings.
    lock_bytes = LOCK.read_bytes()
    canonical_lock_bytes = (
        lock_bytes
        .replace(b"\r\n", b"\n")
        .replace(b"\r", b"\n")
    )
    actual_hash = hashlib.sha256(canonical_lock_bytes).hexdigest()

    if actual_hash != expected_hash:
        raise SystemExit("requirements.txt SHA-256 mismatch")

    print(
        "Dependency lock check passed: "
        f"{len(direct)} direct, {len(lock)} total packages, SHA-256 verified"
    )


if __name__ == "__main__":
    main()
