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


def test_normalize_color_media_shape_rejects_non_object_values():
    pcm = product_color_media_module()

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape([], ["Black"])


def test_normalize_color_media_shape_rejects_unknown_color_in_strict_mode():
    pcm = product_color_media_module()

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape(
            {"White": ["https://example.test/white.jpg"]},
            ["Black"],
        )


def test_normalize_color_media_shape_rejects_casefold_duplicate_keys():
    pcm = product_color_media_module()

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape(
            {
                "Black": ["https://example.test/black-1.jpg"],
                "black": ["https://example.test/black-2.jpg"],
            },
            ["Black"],
        )


def test_normalize_color_media_shape_rejects_more_than_40_color_keys():
    pcm = product_color_media_module()
    colors = [f"Color {index}" for index in range(41)]
    mapping = {
        color: [f"https://example.test/{index}.jpg"]
        for index, color in enumerate(colors)
    }

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape(mapping, colors)


def test_normalize_color_media_shape_requires_array_gallery():
    pcm = product_color_media_module()

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape(
            {"Black": "https://example.test/black.jpg"},
            ["Black"],
        )


def test_normalize_color_media_shape_rejects_more_than_five_photos_per_color():
    pcm = product_color_media_module()
    photos = [f"https://example.test/black-{index}.jpg" for index in range(6)]

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape({"Black": photos}, ["Black"])


def test_normalize_color_media_shape_deduplicates_gallery_urls_in_order():
    pcm = product_color_media_module()
    first = "https://example.test/black-1.jpg"
    second = "https://example.test/black-2.jpg"

    result = pcm.normalize_color_media_shape(
        {"Black": [first, second, first, second]},
        ["Black"],
    )

    assert result == {"Black": [first, second]}


def test_normalize_color_media_shape_prunes_empty_galleries():
    pcm = product_color_media_module()

    result = pcm.normalize_color_media_shape(
        {"Black": [], "White": ["https://example.test/white.jpg"]},
        ["Black", "White"],
    )

    assert result == {"White": ["https://example.test/white.jpg"]}
