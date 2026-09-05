from __future__ import annotations

from collections.abc import Iterable
import pathlib
import sys


BACKEND_PREFIXES = (
    "bot/",
    "tests/backend/",
    "openapi/",
    "tooling/",
    "sql/",
)

FRONTEND_PREFIXES = (
    "webapp/",
    "tests/e2e/",
    "tests/unit/",
)

BACKEND_SCRIPT_MARKERS = (
    "payment",
    "platega",
    "stage17_2",
    "stage17_3",
    "stage17_7",
    "stage17_8",
    "stage_p2_4",
    "stage_p2_5a",
    "stage_p3_",
    "tooling_openapi",
    "dependency_lock",
    "fastapi",
)

FRONTEND_SCRIPT_MARKERS = (
    "ui6_",
    "ui7_",
    "stage_ui8_",
    "ui9_",
)


def classify_paths(paths: Iterable[str]) -> dict[str, bool]:
    backend = False
    frontend = False
    for raw in paths:
        path = str(raw).strip().replace("\\", "/")
        if not path:
            continue
        if path.startswith(".github/workflows/"):
            backend = True
            frontend = True
        if path.startswith(BACKEND_PREFIXES) or path.startswith("requirements"):
            backend = True
        if path.startswith(FRONTEND_PREFIXES) or path in {
            "package.json",
            "package-lock.json",
            "playwright.config.js",
        }:
            frontend = True
        if path.startswith("scripts/"):
            name = pathlib.PurePosixPath(path).name.lower()
            if any(marker in name for marker in BACKEND_SCRIPT_MARKERS):
                backend = True
            if any(marker in name for marker in FRONTEND_SCRIPT_MARKERS):
                frontend = True
    return {"backend": backend, "frontend": frontend}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: ci1_scope.py <changed-files.txt>", file=sys.stderr)
        return 2
    paths = pathlib.Path(argv[1]).read_text(encoding="utf-8").splitlines()
    scope = classify_paths(paths)
    print(f"backend={'true' if scope['backend'] else 'false'}")
    print(f"frontend={'true' if scope['frontend'] else 'false'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
