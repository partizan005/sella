"""Rollback-only aiohttp adapter for the UI18C public seller payload."""

from __future__ import annotations

from typing import Any

from bot.store_merchandising_service import (
    DEFAULT_STORE_MERCHANDISING,
    public_store_merchandising_map_sync,
)


def enrich_public_catalog_payload_sync(client, payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise TypeError("public catalog payload must be an object")

    seller_ids = set()
    for product in payload.get("products") or []:
        if not isinstance(product, dict):
            continue
        seller = product.get("sellers")
        if isinstance(seller, dict) and seller.get("id") is not None:
            seller_ids.add(str(seller.get("id")))
    shop = payload.get("shop")
    if isinstance(shop, dict) and shop.get("id") is not None:
        seller_ids.add(str(shop.get("id")))

    merchandising = {
        seller_id: dict(DEFAULT_STORE_MERCHANDISING)
        for seller_id in seller_ids
    }
    if seller_ids:
        try:
            merchandising.update(
                public_store_merchandising_map_sync(client, sorted(seller_ids))
            )
        except Exception:
            # Promotional configuration is fail-open; product/seller availability
            # has already been decided by the legacy public-catalog handler.
            pass

    for product in payload.get("products") or []:
        if not isinstance(product, dict):
            continue
        seller = product.get("sellers")
        if not isinstance(seller, dict) or seller.get("id") is None:
            continue
        seller_id = str(seller.get("id"))
        seller["merchandising"] = dict(
            merchandising.get(seller_id, DEFAULT_STORE_MERCHANDISING)
        )

    if isinstance(shop, dict) and shop.get("id") is not None:
        seller_id = str(shop.get("id"))
        shop["merchandising"] = dict(
            merchandising.get(seller_id, DEFAULT_STORE_MERCHANDISING)
        )

    return payload
