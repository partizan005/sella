from __future__ import annotations

from pathlib import Path

import pytest

from bot.fastapi_control_mutation_service import (
    ControlMutationError,
    _validate_target_sync,
    control_media_object_prefix,
    normalize_control_media_kind,
    validate_control_image_dimensions,
)


class _UnavailableTaxonomyClient:
    def table(self, _name):
        raise RuntimeError("taxonomy unavailable")


def test_control_media_kind_defaults_to_home_banner_and_has_separate_paths():
    assert normalize_control_media_kind(None) == "home_banner"
    assert normalize_control_media_kind("") == "home_banner"
    assert normalize_control_media_kind("home_banner") == "home_banner"
    assert normalize_control_media_kind("category_image") == "category_image"
    assert control_media_object_prefix("home_banner") == "control/home-banners"
    assert control_media_object_prefix("category_image") == "control/category-images"
    with pytest.raises(ControlMutationError):
        normalize_control_media_kind("product_photo")


def test_home_banner_dimensions_keep_existing_contract():
    validate_control_image_dimensions("home_banner", 1200, 500)
    validate_control_image_dimensions("home_banner", 1800, 900)
    with pytest.raises(ControlMutationError):
        validate_control_image_dimensions("home_banner", 512, 512)
    with pytest.raises(ControlMutationError):
        validate_control_image_dimensions("home_banner", 1200, 1200)


def test_category_image_dimensions_are_squareish_and_bounded():
    validate_control_image_dimensions("category_image", 512, 512)
    validate_control_image_dimensions("category_image", 1200, 600)
    with pytest.raises(ControlMutationError):
        validate_control_image_dimensions("category_image", 255, 512)
    with pytest.raises(ControlMutationError):
        validate_control_image_dimensions("category_image", 1400, 600)


def test_home_banner_category_target_uses_taxonomy_authority_and_fails_closed():
    client = _UnavailableTaxonomyClient()
    with pytest.raises(ControlMutationError):
        _validate_target_sync(client, "category", "clothes")
    with pytest.raises(ControlMutationError):
        _validate_target_sync(client, "category", "made_up_category")

    source = Path("bot/fastapi_control_mutation_service.py").read_text(encoding="utf-8")
    assert "KNOWN_HOME_CATEGORIES" not in source
    assert "category_is_visible_sync(client, value)" in source


def test_control_media_endpoint_accepts_explicit_kind_header_without_new_upload_owner():
    source = Path("bot/fastapi_control_mutations.py").read_text(encoding="utf-8")
    assert 'X-Control-Media-Kind' in source
    assert 'normalize_control_media_kind' in source
    assert 'control_media_object_prefix' in source
    assert '@app.post("/control/media/upload"' in source
