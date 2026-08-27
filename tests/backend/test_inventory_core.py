from __future__ import annotations

import pytest


def test_exact_sku_matrix_preserves_zero_stock_and_aggregates_sizes(api_module):
    variants, stock, size_stock = api_module._normalize_variant_inventory(
        ["M", "L"],
        ["Чёрный", "Белый"],
        [
            {"size": "M", "color": "Чёрный", "stock": 3},
            {"size": "M", "color": "Белый", "stock": 1},
            {"size": "L", "color": "Чёрный", "stock": 2},
            {"size": "L", "color": "Белый", "stock": 0},
        ],
    )

    assert variants == [
        {"size": "M", "color": "Чёрный", "stock": 3},
        {"size": "M", "color": "Белый", "stock": 1},
        {"size": "L", "color": "Чёрный", "stock": 2},
        {"size": "L", "color": "Белый", "stock": 0},
    ]
    assert stock == 0
    assert size_stock == {"M": 4, "L": 2}


def test_colors_require_explicit_variant_matrix(api_module):
    with pytest.raises(ValueError, match="Распределите остатки"):
        api_module._normalize_variant_inventory(
            ["M"],
            ["Чёрный"],
            None,
            legacy_stock=9,
        )


def test_duplicate_exact_variant_is_rejected(api_module):
    with pytest.raises(ValueError, match="повторяющийся вариант"):
        api_module._normalize_variant_inventory(
            ["M"],
            ["Чёрный"],
            [
                {"size": "M", "color": "Чёрный", "stock": 2},
                {"size": "m", "color": "чёрный", "stock": 3},
            ],
        )


def test_unknown_color_is_rejected(api_module):
    with pytest.raises(ValueError, match="неизвестный цвет"):
        api_module._normalize_variant_inventory(
            ["M"],
            ["Чёрный"],
            [{"size": "M", "color": "Красный", "stock": 1}],
        )


def test_legacy_size_only_inventory_remains_explicit(api_module):
    variants, stock, size_stock = api_module._normalize_variant_inventory(
        ["M", "L"],
        [],
        None,
        legacy_size_stock={"m": 5, "L": 2, "XL": 99},
    )

    assert variants == [
        {"size": "M", "color": None, "stock": 5},
        {"size": "L", "color": None, "stock": 2},
    ]
    assert stock == 0
    assert size_stock == {"M": 5, "L": 2}


def test_variant_matrix_limit_is_enforced(api_module):
    sizes = [f"S{index}" for index in range(15)]
    colors = [f"C{index}" for index in range(14)]

    with pytest.raises(ValueError, match="максимум 200"):
        api_module._normalize_variant_inventory(sizes, colors, [])


def test_csv_options_are_trimmed_case_insensitive_and_stable(api_module):
    assert api_module._normalize_csv_options(" M, m , L, ,XL, l ") == [
        "M",
        "L",
        "XL",
    ]
