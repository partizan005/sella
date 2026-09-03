from __future__ import annotations

import importlib

import pytest


def product_media_policy_module():
    try:
        return importlib.import_module("bot.product_media_policy")
    except ModuleNotFoundError as exc:
        pytest.fail(f"product media policy is not implemented yet: {exc}")


def test_aggregate_color_stock_uses_canonical_colors_and_sums_sizes():
    policy = product_media_policy_module()

    result = policy.aggregate_color_stock(
        [
            {"size": "M", "color": "black", "stock": 2},
            {"size": "L", "color": "BLACK", "stock": 3},
            {"size": "M", "color": "White", "stock": 0},
        ],
        ["Black", "White"],
    )

    assert result == {"Black": 5, "White": 0}


def test_aggregate_color_stock_ignores_unknown_and_non_positive_malformed_rows():
    policy = product_media_policy_module()

    result = policy.aggregate_color_stock(
        [
            {"color": "Ghost", "stock": 10},
            {"color": "Black", "stock": -5},
            {"color": "Black", "stock": "broken"},
            {"color": None, "stock": 8},
            "broken-row",
        ],
        ["Black"],
    )

    assert result == {"Black": 0}


def test_required_color_media_on_create_requires_only_positive_stock_colors():
    policy = product_media_policy_module()

    required = policy.required_color_media_on_create(
        [
            {"size": "M", "color": "Black", "stock": 1},
            {"size": "L", "color": "Black", "stock": 0},
            {"size": "M", "color": "White", "stock": 0},
        ],
        ["Black", "White"],
    )

    assert required == {"Black"}


def test_required_color_media_on_update_grandfathers_existing_positive_stock():
    policy = product_media_policy_module()

    required = policy.required_color_media_on_update(
        [
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "M", "color": "White", "stock": 0},
        ],
        [
            {"size": "M", "color": "black", "stock": 4},
            {"size": "M", "color": "WHITE", "stock": 1},
            {"size": "M", "color": "Brown", "stock": 3},
        ],
        ["Black", "White", "Brown"],
    )

    assert required == {"White", "Brown"}


def test_required_color_media_on_update_does_not_require_requested_zero_stock():
    policy = product_media_policy_module()

    required = policy.required_color_media_on_update(
        [{"color": "Black", "stock": 5}],
        [{"color": "Black", "stock": 0}],
        ["Black"],
    )

    assert required == set()


def test_missing_required_color_media_returns_canonical_order_for_empty_galleries():
    policy = product_media_policy_module()

    missing = policy.missing_required_color_media(
        {"White", "Black"},
        {
            "Black": ["https://example.test/black.jpg"],
            "White": [],
        },
        ["Black", "White"],
    )

    assert missing == ["White"]


def test_missing_required_color_media_treats_non_list_gallery_as_missing():
    policy = product_media_policy_module()

    missing = policy.missing_required_color_media(
        {"Black"},
        {"Black": "https://example.test/not-an-array.jpg"},
        ["Black"],
    )

    assert missing == ["Black"]
