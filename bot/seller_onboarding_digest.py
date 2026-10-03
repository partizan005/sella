"""Small, durable seller-onboarding digest for the DZ admin Telegram bot.

Uses existing sellers, products and append-only audit_logs data.
No new database tables, columns, RLS or RPCs are required.

The digest intentionally reports only actionable cohorts:
- seller registration started but no seller record was submitted;
- seller application has been pending for more than 24 hours;
- seller is active but still has zero products after 24 hours.

This gives the owner a daily follow-up list without claiming to know about people
who never opened the bot at all.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


LOOKBACK_DAYS = 30
ACTIONABLE_AFTER = timedelta(hours=24)


def _text(value: Any) -> str:
    return str(value or "").strip()


def _parse_dt(value: Any) -> datetime | None:
    raw = _text(value)
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _age_ready(created_at: Any, now: datetime) -> bool:
    created = _parse_dt(created_at)
    return bool(created and now - created >= ACTIONABLE_AFTER)


def _display_name(row: dict[str, Any], *, fallback: str = "Пользователь") -> str:
    username = _text(row.get("username")).lstrip("@")
    full_name = _text(row.get("full_name") or row.get("name"))
    if username:
        return f"@{username}"
    if full_name:
        return full_name[:80]
    telegram_id = _text(row.get("telegram_id"))
    return f"id:{telegram_id}" if telegram_id else fallback


def _date_label(value: Any) -> str:
    parsed = _parse_dt(value)
    return parsed.strftime("%d.%m") if parsed else "—"


def build_admin_digest(
    *,
    pending_sellers: list[dict[str, Any]] | None = None,
    active_sellers_without_products: list[dict[str, Any]] | None = None,
    abandoned_registrations: list[dict[str, Any]] | None = None,
) -> str | None:
    pending_sellers = pending_sellers or []
    active_sellers_without_products = active_sellers_without_products or []
    abandoned_registrations = abandoned_registrations or []

    if not any((pending_sellers, active_sellers_without_products, abandoned_registrations)):
        return None

    sections: list[str] = ["📊 DZ · контроль продавцов"]

    if abandoned_registrations:
        sections.append(
            "Не закончили регистрацию · "
            f"{len(abandoned_registrations)}\n"
            + "\n".join(
                f"• {_display_name(row)} · начали {_date_label(row.get('created_at'))}"
                for row in abandoned_registrations
            )
        )

    if pending_sellers:
        sections.append(
            "Заявки ждут больше 24 ч · "
            f"{len(pending_sellers)}\n"
            + "\n".join(
                f"• {_display_name(row)} · {row.get('shop_name') or 'магазин'} · "
                f"заявка {_date_label(row.get('created_at'))}"
                for row in pending_sellers
            )
        )

    if active_sellers_without_products:
        sections.append(
            "Магазин активен, товаров нет · "
            f"{len(active_sellers_without_products)}\n"
            + "\n".join(
                f"• {_display_name(row)} · {row.get('shop_name') or 'магазин'} · "
                f"активирован {_date_label(row.get('created_at'))}"
                for row in active_sellers_without_products
            )
        )

    sections.append("Открой Superadmin → Продавцы / Заявки и напиши тем, кто завис.")
    return "\n\n".join(sections)


def collect_admin_digest(client, *, now: datetime | None = None) -> str | None:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cutoff = now - timedelta(days=LOOKBACK_DAYS)
    cutoff_iso = cutoff.isoformat()

    sellers_result = (
        client.table("sellers")
        .select("id,telegram_id,shop_name,name,username,status,active,created_at")
        .execute()
    )
    sellers = [
        row for row in (sellers_result.data or [])
        if isinstance(row, dict)
    ]

    active_sellers = [
        row for row in sellers
        if str(row.get("status") or "").lower() == "active"
        and row.get("active") is True
        and _age_ready(row.get("created_at"), now)
    ]
    active_ids = [row.get("id") for row in active_sellers if row.get("id") is not None]

    product_counts: dict[str, int] = {}
    if active_ids:
        products_result = (
            client.table("products")
            .select("id,seller_id")
            .in_("seller_id", active_ids)
            .execute()
        )
        for product in products_result.data or []:
            seller_id = _text(product.get("seller_id"))
            if seller_id:
                product_counts[seller_id] = product_counts.get(seller_id, 0) + 1

    active_sellers_without_products = [
        row
        for row in active_sellers
        if product_counts.get(_text(row.get("id")), 0) == 0
    ]

    pending_sellers = [
        row
        for row in sellers
        if str(row.get("status") or "").lower() == "pending"
        and _age_ready(row.get("created_at"), now)
    ]

    starts_result = (
        client.table("audit_logs")
        .select("id,actor_telegram_id,action,metadata,created_at")
        .eq("action", "seller.registration_started")
        .gte("created_at", cutoff_iso)
        .order("created_at", desc=True)
        .limit(200)
        .execute()
    )
    submissions_result = (
        client.table("audit_logs")
        .select("id,actor_telegram_id,action,created_at")
        .eq("action", "seller.registration_submitted")
        .gte("created_at", cutoff_iso)
        .order("created_at", desc=True)
        .limit(200)
        .execute()
    )

    existing_telegram_ids = {
        _text(row.get("telegram_id"))
        for row in sellers
        if _text(row.get("telegram_id"))
    }
    submitted_ids = {
        _text(row.get("actor_telegram_id"))
        for row in (submissions_result.data or [])
        if _text(row.get("actor_telegram_id"))
    }

    latest_start_by_user: dict[str, dict[str, Any]] = {}
    for row in starts_result.data or []:
        if not isinstance(row, dict):
            continue
        telegram_id = _text(row.get("actor_telegram_id"))
        if not telegram_id or telegram_id in existing_telegram_ids or telegram_id in submitted_ids:
            continue
        created = _parse_dt(row.get("created_at"))
        if not created or now - created < ACTIONABLE_AFTER:
            continue
        if telegram_id in latest_start_by_user:
            continue
        metadata = row.get("metadata")
        metadata = metadata if isinstance(metadata, dict) else {}
        latest_start_by_user[telegram_id] = {
            "telegram_id": telegram_id,
            "created_at": row.get("created_at"),
            "username": metadata.get("username"),
            "full_name": metadata.get("full_name"),
            "name": metadata.get("full_name"),
        }

    abandoned_registrations = list(latest_start_by_user.values())
    abandoned_registrations.sort(
        key=lambda row: _text(row.get("created_at")),
        reverse=True,
    )

    return build_admin_digest(
        pending_sellers=pending_sellers,
        active_sellers_without_products=active_sellers_without_products,
        abandoned_registrations=abandoned_registrations,
    )
