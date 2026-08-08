import os
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

ROLE = (
    os.getenv("NEVO_RUNTIME_ROLE", "api")
    .strip()
    .lower()
    or "api"
)

TARGETS = {
    "api": BASE_DIR / "api_server.py",
    "bot": BASE_DIR / "bot_service.py",
}

target = TARGETS.get(ROLE)

if target is None:
    allowed = ", ".join(sorted(TARGETS))
    raise SystemExit(
        f"Unknown NEVO_RUNTIME_ROLE={ROLE!r}; "
        f"expected one of: {allowed}"
    )

print(
    f"[runtime] role={ROLE} target={target.name}",
    flush=True,
)

os.execv(
    sys.executable,
    [sys.executable, str(target)],
)
