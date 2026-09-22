"""Framework-neutral seller profile mutations for DZ FastAPI.

Seller identity is re-resolved inside each synchronous worker-thread operation
immediately before any write. PostgreSQL remains authoritative for final slug
uniqueness; security audit logging is required before profile/logo mutations.
"""

from __future__ import annotations

import re
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.fastapi_media_policy import owned_media_url
from bot.fastapi_read_service import ADMIN_CHAT_ID, resolve_seller_for_user_sync


class SellerProfileMutationError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def slugify_shop_name(value: str) -> str:
    translit = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
        "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i",
        "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
        "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
        "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
        "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "",
        "э": "e", "ю": "yu", "я": "ya",
    }
    raw = "".join(translit.get(char, char) for char in str(value or "").lower())
    canonical = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    return canonical[:72]


def _normalize_seller_phone(value: Any) -> str | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 11:
        raise SellerProfileMutationError(400, "Invalid phone")
    if digits.startswith("8"):
        digits = "7" + digits[1:]
    if not re.fullmatch(r"79\d{9}", digits):
        raise SellerProfileMutationError(400, "Invalid phone")
    return "+" + digits


def _audit_unavailable():
    raise SellerProfileMutationError(
        503,
        "Журнал безопасности временно недоступен. Повторите позже.",
        code="AUDIT_UNAVAILABLE",
    )


def update_shop_sync(
    client,
    telegram_id: str,
    requested_seller_id: str | None,
    fields: dict[str, Any],
    client_address: str | None,
):
    seller, _ = resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
    if not seller:
        raise SellerProfileMutationError(404, "Seller not found")
    seller_id = seller["id"]

    shop_name = (fields.get("shop_name") or "").strip()
    if not shop_name or len(shop_name) > 100:
        raise SellerProfileMutationError(400, "Invalid shop_name")

    description = (fields.get("description") or "").strip()[:500] or None
    instagram = (fields.get("instagram") or "").strip()[:200] or None
    phone = _normalize_seller_phone(fields.get("phone"))
    delivery_info = (fields.get("delivery_info") or "").strip()[:300] or None
    return_policy = (fields.get("return_policy") or "").strip()[:300] or None
    pickup_city = (fields.get("pickup_city") or "").strip()[:50] or None
    pickup_address = (fields.get("pickup_address") or "").strip()[:200] or None

    if (pickup_city and not pickup_address) or (pickup_address and not pickup_city):
        raise SellerProfileMutationError(
            400,
            "Pickup city and address must both be filled",
        )

    requested_slug = slugify_shop_name(shop_name) or f"shop-{seller_id}"
    update_payload = {
        "shop_name": shop_name,
        "description": description,
        "instagram": instagram,
        "phone": phone,
        "delivery_info": delivery_info,
        "return_policy": return_policy,
        "pickup_city": pickup_city,
        "pickup_address": pickup_address,
        "slug": requested_slug,
    }
    changed_fields = [
        field
        for field, value in update_payload.items()
        if (seller.get(field) or None) != (value or None)
    ]

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=(
            "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"
        ),
        seller_id=seller_id,
        action="shop.profile_update",
        entity_type="seller",
        entity_id=seller_id,
        outcome="requested",
        metadata={"changed_fields": changed_fields},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        _audit_unavailable()

    client.table("sellers").update(update_payload).eq("id", seller_id).execute()
    saved_result = (
        client.table("sellers").select("*").eq("id", seller_id).limit(1).execute()
    )
    saved_seller = saved_result.data[0] if saved_result.data else None
    if not saved_seller:
        raise SellerProfileMutationError(500, "Save was not confirmed")

    is_owner = str(saved_seller.get("telegram_id") or "") == str(telegram_id)
    is_admin = str(telegram_id) == str(ADMIN_CHAT_ID)
    if not (is_owner or is_admin):
        raise SellerProfileMutationError(403, "Forbidden")

    saved_slug = str(saved_seller.get("slug") or "").strip()
    slug_shape_ok = bool(
        re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", saved_slug)
        and len(saved_slug) <= 80
    )
    persisted_ok = (
        str(saved_seller.get("shop_name") or "") == shop_name
        and slug_shape_ok
        and (saved_seller.get("description") or None) == description
        and (saved_seller.get("instagram") or None) == instagram
        and (saved_seller.get("phone") or None) == phone
        and (saved_seller.get("delivery_info") or None) == delivery_info
        and (saved_seller.get("return_policy") or None) == return_policy
        and (saved_seller.get("pickup_city") or None) == pickup_city
        and (saved_seller.get("pickup_address") or None) == pickup_address
    )
    if not persisted_ok:
        raise SellerProfileMutationError(500, "Changes were not persisted")

    append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=(
            "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"
        ),
        seller_id=seller_id,
        action="shop.profile_update",
        entity_type="seller",
        entity_id=seller_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={
            "changed_fields": changed_fields,
            "slug_changed": saved_slug != str(seller.get("slug") or ""),
        },
        client_address=client_address,
        required=False,
    )
    return saved_slug, saved_seller


def update_logo_sync(
    client,
    telegram_id: str,
    requested_seller_id: str | None,
    logo_url: str,
    client_address: str | None,
):
    seller, _ = resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
    if not seller:
        raise SellerProfileMutationError(404, "Seller not found")
    seller_id = seller["id"]

    logo_url = (logo_url or "").strip()
    if len(logo_url) > 500 or not owned_media_url(
        logo_url,
        seller_id,
        "shop_logo",
    ):
        raise SellerProfileMutationError(400, "Invalid logo url")

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=(
            "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"
        ),
        seller_id=seller_id,
        action="shop.logo_update",
        entity_type="seller",
        entity_id=seller_id,
        outcome="requested",
        metadata={},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        _audit_unavailable()

    client.table("sellers").update({"logo": logo_url}).eq("id", seller_id).execute()
    saved_result = (
        client.table("sellers").select("*").eq("id", seller_id).limit(1).execute()
    )
    saved_seller = saved_result.data[0] if saved_result.data else None
    if not saved_seller or str(saved_seller.get("logo") or "") != logo_url:
        raise SellerProfileMutationError(500, "Logo save was not confirmed")

    append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=(
            "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"
        ),
        seller_id=seller_id,
        action="shop.logo_update",
        entity_type="seller",
        entity_id=seller_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={},
        client_address=client_address,
        required=False,
    )
    return saved_seller
