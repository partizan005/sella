import os
import sys
from pathlib import Path

from observability import log_event


BASE_DIR = Path(__file__).resolve().parent
RUNTIME_TARGET_ENV = "DZ_RUNTIME_TARGET"
TARGETS = {
    "api": BASE_DIR / "api_server.py",
    "bot": BASE_DIR / "bot_service.py",
    "fastapi": BASE_DIR / "fastapi_runtime_entrypoint.py",
}


def resolve_runtime_target(raw: str | None = None) -> Path:
    role = (
        str(raw if raw is not None else os.getenv(RUNTIME_TARGET_ENV, "api"))
        .strip()
        .lower()
        or "api"
    )
    target = TARGETS.get(role)
    if target is None:
        allowed = ", ".join(sorted(TARGETS))
        raise RuntimeError(
            f"{RUNTIME_TARGET_ENV} must be one of: {allowed}; got {role!r}"
        )
    return target


def main() -> None:
    target = resolve_runtime_target()
    role = next(name for name, path in TARGETS.items() if path == target)
    log_event(
        "runtime.exec",
        target=role,
        source=target.name,
    )
    os.execv(
        sys.executable,
        [sys.executable, str(target)],
    )


if __name__ == "__main__":
    main()
