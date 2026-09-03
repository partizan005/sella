"""Framework-neutral product-media stock policy for DZ.

This module deliberately has no FastAPI, database, storage, or HTTP dependency.
It operates only on already-normalized/canonical product color options and
variant-like dictionaries so trusted services can share one policy contract.
"""

from __future__ import annotations

from typing import Any, Iterable


def _canonical_colors(color_options: Iterable[Any] | None) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for raw in color_options or []:
        color = str(raw or "").strip()
        key = color.casefold()
        if not color or key in seen:
            continue
        seen.add(key)
        result.append(color)
    return result


def _safe_non_negative_stock(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def aggregate_color_stock(
    variants: Iterable[Any] | None,
    color_options: Iterable[Any] | None,
) -> dict[str, int]:
    """Aggregate stock per canonical product color across all variant sizes."""
    colors = _canonical_colors(color_options)
    lookup = {color.casefold(): color for color in colors}
    result = {color: 0 for color in colors}

    for raw in variants or []:
        if not isinstance(raw, dict):
            continue
        color_value = str(raw.get("color") or "").strip()
        canonical = lookup.get(color_value.casefold())
        if not canonical:
            continue
        result[canonical] += _safe_non_negative_stock(raw.get("stock"))

    return result


def required_color_media_on_create(
    variants: Iterable[Any] | None,
    color_options: Iterable[Any] | None,
) -> set[str]:
    """Return canonical colors that are sellable on a newly created product."""
    totals = aggregate_color_stock(variants, color_options)
    return {color for color, stock in totals.items() if stock > 0}


def required_color_media_on_update(
    previous_variants: Iterable[Any] | None,
    requested_variants: Iterable[Any] | None,
    color_options: Iterable[Any] | None,
) -> set[str]:
    """Return newly sellable colors that must gain dedicated media.

    Colors that already had positive aggregate stock are grandfathered, while a
    new color or a previous zero-stock color becoming positive is strict.
    """
    previous = aggregate_color_stock(previous_variants, color_options)
    requested = aggregate_color_stock(requested_variants, color_options)
    return {
        color
        for color, requested_stock in requested.items()
        if requested_stock > 0 and previous.get(color, 0) <= 0
    }


def missing_required_color_media(
    required_colors: Iterable[Any] | None,
    color_media: Any,
    color_options: Iterable[Any] | None,
) -> list[str]:
    """Return missing required colors in stable canonical product order."""
    required_keys = {
        str(raw or "").strip().casefold()
        for raw in required_colors or []
        if str(raw or "").strip()
    }
    mapping = color_media if isinstance(color_media, dict) else {}
    missing: list[str] = []

    for canonical in _canonical_colors(color_options):
        if canonical.casefold() not in required_keys:
            continue
        gallery = mapping.get(canonical)
        has_photo = isinstance(gallery, list) and any(
            isinstance(url, str) and bool(url.strip())
            for url in gallery
        )
        if not has_photo:
            missing.append(canonical)

    return missing
