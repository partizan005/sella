"""Stage P2.10A trusted seller/order identity boundary for the DZ API."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from aiohttp import web

from seller_identity import (
    make_bot_contact_token,
    make_contact_token,
    parse_contact_token,
)


CONTACT_RESOLVE_PATH = "/seller-contact/resolve"
_SANITIZED_RESPONSE_SCOPES = {
    "/public-catalog": "catalog",
    "/public/home": "catalog",
    "/my-orders": "order",
    "/send-order": "order",
}


def _sanitize_identity_payload(value, *, scope: str):
    if isinstance(value, list):
        return [_sanitize_identity_payload(item, scope=scope) for item in value]
    if not isinstance(value, dict):
        return value

    raw_seller_id = value.get("seller_id")
    try:
        normalized_seller_id = int(raw_seller_id)
    except (TypeError, ValueError):
        normalized_seller_id = 0

    sanitized = {}
    for key, item in value.items():
        if key == "seller_telegram_id":
            continue
        if key == "telegram_id" and normalized_seller_id > 0:
            # /send-order historically exposed the seller Telegram ID under
            # this generic key. Once seller_id is present, that identifier is
            # internal routing data and must not leave the trusted API.
            continue
        sanitized[key] = _sanitize_identity_payload(item, scope=scope)

    seller_id = sanitized.get("seller_id")
    try:
        normalized_seller_id = int(seller_id)
    except (TypeError, ValueError):
        normalized_seller_id = 0
    if normalized_seller_id > 0:
        sanitized["seller_contact_token"] = make_contact_token(
            normalized_seller_id,
            scope=scope,
        )
    return sanitized


def _rewrite_json_response_identity(response: web.StreamResponse, *, scope: str):
    if not isinstance(response, web.Response) or response.body is None:
        return response
    content_type = str(response.content_type or "").lower()
    if content_type != "application/json":
        return response
    try:
        payload = json.loads(response.body.decode(response.charset or "utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return response

    sanitized = _sanitize_identity_payload(payload, scope=scope)
    response.body = json.dumps(
        sanitized,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return response


def register_seller_identity_integrity(
    app,
    *,
    supabase,
    parse_and_verify_init_data,
    admin_chat_id,
    check_rate_limit,
    rate_limit_response,
    record_audit_event,
    audit_unavailable_response,
    api_version,
):
    async def resolve_seller_contact(request):
        try:
            data = await request.json()
            buyer_telegram_id, auth_error = parse_and_verify_init_data(
                data.get("init_data", "")
            )
            if auth_error or not buyer_telegram_id:
                return web.json_response(
                    {"ok": False, "error": "Auth required"},
                    status=403,
                )
            if check_rate_limit(
                f"seller-contact-resolve:{buyer_telegram_id}",
                max_calls=30,
                window=60,
            ):
                return rate_limit_response()

            try:
                seller_id, scope = parse_contact_token(data.get("contact_token", ""))
            except ValueError:
                return web.json_response(
                    {"ok": False, "error": "Invalid contact route"},
                    status=400,
                )

            if scope == "order":
                order_match = (
                    supabase.table("orders")
                    .select("id")
                    .eq("buyer_telegram_id", str(buyer_telegram_id))
                    .eq("seller_id", seller_id)
                    .limit(1)
                    .execute()
                )
                if not order_match.data:
                    return web.json_response(
                        {"ok": False, "error": "Order contact unavailable"},
                        status=403,
                    )

            seller_result = (
                supabase.table("sellers")
                .select("id,status,active")
                .eq("id", seller_id)
                .limit(1)
                .execute()
            )
            seller = seller_result.data[0] if seller_result.data else None
            if not seller:
                return web.json_response(
                    {"ok": False, "error": "Seller unavailable"},
                    status=404,
                )

            # Catalog contact is only for a currently public shop. Historical
            # order routing survives product removal but intentionally stops if
            # the seller account itself is blocked or archived.
            if seller.get("active") is not True or str(seller.get("status") or "") != "active":
                return web.json_response(
                    {"ok": False, "error": "Seller unavailable"},
                    status=409,
                )

            bot_token = make_bot_contact_token(seller_id)
            return web.json_response({
                "ok": True,
                "contact_url": f"https://t.me/dz_app_bot?start=contactv1_{bot_token}",
                "api_version": api_version,
            })
        except Exception as error:
            print(
                f"[seller_identity] contact resolve failed: {type(error).__name__}",
                flush=True,
            )
            return web.json_response(
                {"ok": False, "error": "Contact unavailable"},
                status=500,
            )

    @web.middleware
    async def seller_identity_integrity_middleware(request, handler):
        if request.method == "POST" and request.path == "/seller-action":
            try:
                data = await request.json()
            except Exception:
                data = {}
            action = str(data.get("action") or "").strip().lower()
            if action == "delete":
                admin_id, auth_error = parse_and_verify_init_data(
                    data.get("init_data", "")
                )
                if auth_error or str(admin_id) != str(admin_chat_id):
                    return web.json_response(
                        {"ok": False, "error": "Forbidden"},
                        status=403,
                    )
                if check_rate_limit(
                    f"seller-action:{admin_id}",
                    max_calls=20,
                    window=60,
                ):
                    return rate_limit_response()

                telegram_id = str(data.get("telegram_id") or "").strip()
                if not telegram_id:
                    return web.json_response(
                        {"ok": False, "error": "Missing telegram_id"},
                        status=400,
                    )
                result = (
                    supabase.table("sellers")
                    .select("id,telegram_id,status,active")
                    .eq("telegram_id", telegram_id)
                    .limit(1)
                    .execute()
                )
                seller = result.data[0] if result.data else None
                if not seller:
                    return web.json_response(
                        {"ok": False, "error": "Seller not found"},
                        status=404,
                    )

                audit_request_id = record_audit_event(
                    request,
                    actor_telegram_id=admin_id,
                    actor_role="superadmin",
                    seller_id=seller["id"],
                    action="seller.archive",
                    entity_type="seller",
                    entity_id=seller["id"],
                    outcome="requested",
                    metadata={"previous_status": str(seller.get("status") or "")[:32]},
                    required=True,
                )
                if not audit_request_id:
                    return audit_unavailable_response()

                try:
                    archived_at = datetime.now(timezone.utc).isoformat()
                    updated = (
                        supabase.table("sellers")
                        .update({"status": "archived", "active": False})
                        .eq("id", seller["id"])
                        .eq("telegram_id", telegram_id)
                        .execute()
                    )
                    if not updated.data:
                        raise RuntimeError("seller archive was not confirmed")
                    record_audit_event(
                        request,
                        actor_telegram_id=admin_id,
                        actor_role="superadmin",
                        seller_id=seller["id"],
                        action="seller.archive",
                        entity_type="seller",
                        entity_id=seller["id"],
                        outcome="success",
                        request_id=audit_request_id,
                        metadata={
                            "archived_at": archived_at,
                            "products_preserved": True,
                            "orders_preserved": True,
                        },
                    )
                    return web.json_response({
                        "ok": True,
                        "archived": True,
                        "seller_id": seller["id"],
                        "api_version": api_version,
                    })
                except Exception as archive_error:
                    record_audit_event(
                        request,
                        actor_telegram_id=admin_id,
                        actor_role="superadmin",
                        seller_id=seller["id"],
                        action="seller.archive",
                        entity_type="seller",
                        entity_id=seller["id"],
                        outcome="failure",
                        request_id=audit_request_id,
                        metadata={"error_type": type(archive_error).__name__},
                    )
                    print(
                        f"[seller_identity] archive failed: {type(archive_error).__name__}",
                        flush=True,
                    )
                    return web.json_response(
                        {"ok": False, "error": "Seller archive failed"},
                        status=500,
                    )

        response = await handler(request)
        scope = _SANITIZED_RESPONSE_SCOPES.get(request.path)
        if scope and request.method != "OPTIONS":
            response = _rewrite_json_response_identity(response, scope=scope)
        return response

    app.router.add_post(CONTACT_RESOLVE_PATH, resolve_seller_contact)
    app.router.add_route("OPTIONS", CONTACT_RESOLVE_PATH, lambda request: web.Response())
    app.middlewares.append(seller_identity_integrity_middleware)
