from __future__ import annotations

import importlib

import pytest


def product_color_media_module():
    try:
        return importlib.import_module("bot.product_color_media")
    except ModuleNotFoundError as exc:
        pytest.fail(f"product color media contract is not implemented yet: {exc}")


def test_normalize_color_media_shape_canonicalizes_keys_case_insensitively():
    pcm = product_color_media_module()

    result = pcm.normalize_color_media_shape(
        {"black": ["https://example.test/black.jpg"]},
        ["Black", "White"],
    )

    assert result == {"Black": ["https://example.test/black.jpg"]}
