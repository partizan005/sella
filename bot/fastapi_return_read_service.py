"""Framework-neutral reads for the returns and exchange domain."""

from __future__ import annotations


LIST_BUYER_RETURNS_RPC = "dz_list_buyer_returns"
LIST_SELLER_RETURNS_RPC = "dz_list_seller_returns"


def _rows(response) -> list[dict]:
    data = getattr(response, "data", None)
    if isinstance(data, dict):
        nested = data.get("requests")
        if isinstance(nested, list):
            data = nested
        else:
            data = [data]
    return [dict(row) for row in (data or []) if isinstance(row, dict)]


def buyer_returns_list_sync(
    client,
    buyer_telegram_id: str,
    limit: int,
    offset: int,
) -> list[dict]:
    response = client.rpc(
        LIST_BUYER_RETURNS_RPC,
        {
            "p_buyer_telegram_id": str(buyer_telegram_id),
            "p_limit": int(limit),
            "p_offset": int(offset),
        },
    ).execute()
    return _rows(response)


def seller_returns_list_sync(
    client,
    seller_id: str,
    limit: int,
    offset: int,
) -> list[dict]:
    response = client.rpc(
        LIST_SELLER_RETURNS_RPC,
        {
            "p_seller_id": str(seller_id),
            "p_limit": int(limit),
            "p_offset": int(offset),
        },
    ).execute()
    return _rows(response)
