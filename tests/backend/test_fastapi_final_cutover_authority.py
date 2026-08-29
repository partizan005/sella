from __future__ import annotations

import ast
from pathlib import Path

from bot.fastapi_runtime_policy import resolve_fastapi_runtime_profile


ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "bot" / "fastapi_server.py"


def _literal_assignment(name: str):
    tree = ast.parse(SERVER.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == name:
                return ast.literal_eval(node.value)
    raise AssertionError(f"assignment {name} not found")


def test_final_cutover_release_enables_code_authority():
    assert _literal_assignment("PRODUCTION_AUTHORITY") is True


def test_shadow_profile_stays_side_effect_free_even_with_release_authority():
    profile = resolve_fastapi_runtime_profile(
        "shadow",
        production_authority=True,
    )
    assert profile.runtime_lifecycle_enabled is False
    assert profile.external_lifecycle_enabled is False
