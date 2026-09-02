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


def test_normalize_color_media_shape_strips_urls_and_drops_empty_strings():
    pcm = product_color_media_module()
    url = "https://example.test/black.jpg"

    result = pcm.normalize_color_media_shape(
        {"Black": [f"  {url}  ", "", "   ", url]},
        ["Black"],
    )

    assert result == {"Black": [url]}


def test_normalize_color_media_shape_rejects_non_string_gallery_items():
    pcm = product_color_media_module()

    with pytest.raises(pcm.ColorMediaShapeError):
        pcm.normalize_color_media_shape({"Black": [123]}, ["Black"])


def test_sanitize_stored_color_media_keeps_valid_known_entries_only():
    pcm = product_color_media_module()
    black = "https://example.test/black.jpg"

    result = pcm.sanitize_stored_color_media(
        {
            "BLACK": [f" {black} ", black, ""],
            "Ghost": ["https://example.test/ghost.jpg"],
            "White": "not-an-array",
        },
        ["Black", "White"],
    )

    assert result == {"Black": [black]}


def test_sanitize_stored_color_media_fails_contained_for_non_object():
    pcm = product_color_media_module()

    assert pcm.sanitize_stored_color_media(["broken"], ["Black"]) == {}


def test_iter_color_media_urls_flattens_and_deduplicates_valid_strings():
    pcm = product_color_media_module()
    first = "https://example.test/first.jpg"
    second = "https://example.test/second.jpg"
    third = "https://example.test/third.jpg"

    result = list(
        pcm.iter_color_media_urls(
            {
                "Black": [first, second, first],
                "White": [second, third],
                "Broken": {"nested": "https://example.test/not-a-gallery.jpg"},
                "Other": [None, 123, ""],
            }
        )
    )

    assert result == [first, second, third]


def test_iter_color_media_urls_fails_contained_for_non_object():
    pcm = product_color_media_module()

    assert list(pcm.iter_color_media_urls(["broken"])) == []
