from __future__ import annotations

import json
from pathlib import Path

from bot.fastapi_admin_mutation_service import SELLER_PLANS
from bot.fastapi_ai_description_service import (
    DEFAULT_GEMINI_MODEL,
    description_is_complete,
    select_gemini_model,
)
from bot.fastapi_control_mutation_service import (
    ControlMutationError,
    RELATION_ID_MAX_LENGTH,
    _normalize_relation_id,
)

ROOT = Path(__file__).resolve().parents[2]


def test_f63_manifest_tracks_55_native_operations_after_superadmin2c():
    manifest = json.loads(
        (ROOT / "tooling/fastapi-migration-status.json").read_text(encoding="utf-8")
    )
    operations = manifest["native_operations"]
    assert manifest["canonical_route_target"] == 55
    assert len(operations) == len(set(operations)) == 55
    assert {
        "GET /public/categories",
        "POST /control/categories/list",
        "POST /control/categories/save",
        "POST /seller-action",
        "POST /generate-description",
        "POST /control/home/banners/save",
        "POST /control/home/promo/save",
        "POST /control/media/upload",
    }.issubset(operations)


def test_f63_plan_and_ai_allowlists_are_fail_closed():
    assert SELLER_PLANS == frozenset({"free", "basic", "pro", "vip"})
    assert select_gemini_model("gemini-3.6-flash") == "gemini-3.6-flash"
    assert select_gemini_model("gemini-3.5-flash") == "gemini-3.5-flash"
    assert select_gemini_model("browser-controlled-model") == DEFAULT_GEMINI_MODEL


def test_f63_ai_description_completeness_gate():
    valid = (
        "Прямой силуэт выглядит собранно и подходит для повседневных образов. "
        "Материал визуально плотный, а аккуратные детали кроя делают модель выразительной и универсальной."
    )
    assert 160 <= len(valid) <= 420
    assert description_is_complete(valid) is True
    assert description_is_complete("Слишком коротко.") is False


def test_f63_control_relation_id_matches_legacy_bounded_contract():
    assert RELATION_ID_MAX_LENGTH == 100
    assert _normalize_relation_id("sku_AB-12", "product_id") == "sku_AB-12"
    for invalid in ("", "bad id", "x" * 101):
        try:
            _normalize_relation_id(invalid, "product_id")
        except ControlMutationError as error:
            assert error.status == 400
        else:
            raise AssertionError("invalid relation id accepted")


def test_f63_runtime_source_tracks_55_routes_after_superadmin2c():
    source = (ROOT / "bot/fastapi_server.py").read_text(encoding="utf-8")
    assert 'FASTAPI_FOUNDATION_VERSION = "FAPI.6.3"' in source
    assert "NATIVE_ROUTE_COUNT = 55" in source
    assert "register_fastapi_category_control(app, **read_kwargs)" in source
    assert "register_fastapi_return_reads(app, **read_kwargs)" in source
    assert "register_fastapi_return_mutations(app, **read_kwargs)" in source
    assert "register_fastapi_admin_mutations(app, **read_kwargs)" in source
    assert "register_fastapi_ai_description(app, **read_kwargs)" in source
    assert "register_fastapi_control_mutations(app, **read_kwargs)" in source
