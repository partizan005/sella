"""Seller-owned product color-media validation for DZ FastAPI mutations."""

from __future__ import annotations

from typing import Any

from bot.fastapi_media_policy import owned_media_url
from bot.fastapi_product_mutation_common import ProductMutationError
from bot.product_color_media import (
    ColorMediaShapeError,
    iter_color_media_urls,
    normalize_color_media_shape,
    sanitize_stored_color_media,
)


def validated_product_color_media(
    seller_id,
    raw_color_media,
    color_options,
    *,
    existing: dict[str, Any] | None = None,
) -> dict[str, list[str]]:
    """Return a canonical mapping after enforcing seller media ownership."""
    try:
        normalized = normalize_color_media_shape(raw_color_media, color_options)
    except ColorMediaShapeError as error:
        raise ProductMutationError(
            400,
            "Invalid color media",
            code="INVALID_COLOR_MEDIA",
        ) from error

    existing_urls = set(
        iter_color_media_urls((existing or {}).get("color_media"))
    )
    for gallery in normalized.values():
        for url in gallery:
            if owned_media_url(url, seller_id, "product_image") or url in existing_urls:
                continue
            raise ProductMutationError(
                400,
                "Invalid color media photo",
                code="INVALID_COLOR_MEDIA",
            )
    return normalized


def preserved_product_color_media(
    existing: dict[str, Any] | None,
    color_options,
) -> dict[str, list[str]]:
    """Preserve compatible stored mappings while pruning colors no longer valid."""
    return sanitize_stored_color_media(
        (existing or {}).get("color_media"),
        color_options,
    )
