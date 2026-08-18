"""DZ seller trial lifecycle Control Plane.

P2.7 keeps trial authority entirely on the trusted backend/database:
- automatic standard trial activation is owned by the PostgreSQL product trigger;
- founding grants are explicit superadmin actions;
- browser code never mutates trial tables directly;
- settings use optimistic versioning and default fail-closed.
"""

from __future__ import annotations

from datetime import datetime, timezone

from aiohttp import web

import api


TRIAL_CONTROL_VERSION = "P2.7.0"
TRIAL_SETTINGS_ID = "default"
TRIAL_SETTINGS_FIELDS = (
    "id,auto_trial_enabled,standard_trial_days,founding_trial_days,"
    "trial_plan,standard_eligible_from,version,updated_at"
)


def _response(payload: dict, *, status: int = 200) -> web.Response:
    return web.json_response(
        {
            **payload,
            "api_version": api.API_VERSION,
            "trial_control_version": TRIAL_CONTROL_VERSION,
        },
        status=status,
    )


def _rpc_payload(response) -> dict:
    data = getattr(response, "data", None)
    if isinstance(data, dict):
        return data
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return {}


def _bounded_int(value, *, minimum: int, maximum: int, field: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid {field}") from error
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"Invalid {field}")
    return parsed


def _seller_id(value) -> int:
    try:
        parsed = int(str(value or "").strip())
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid seller_id") from error
    if parsed <= 0:
        raise ValueError("Invalid seller_id")
    return parsed


def _verify_superadmin(request: web.Request, data: dict, *, scope: str):
    telegram_id, auth_error = api.parse_and_verify_init_data(
        str(data.get("init_data") or "")
    )
    if auth_error or str(telegram_id) != str(api.ADMIN_CHAT_ID):
        return None, _response({"ok": False, "error": "Forbidden"}, status=403)

    if api.check_rate_limit(
        f"{scope}:{telegram_id}",
        max_calls=30,
        window=60,
    ):
        retry_after = max(1, int(api._RATE_LIMIT_RETRY_AFTER.get()))
        response = _response(
            {
                "ok": False,
                "error": "Too many requests",
                "retry_after": retry_after,
            },
            status=429,
        )
        response.headers["Retry-After"] = str(retry_after)
        return None, response

    return str(telegram_id), None


def _load_settings() -> dict:
    result = (
        api.supabase.table("seller_trial_settings")
        .select(TRIAL_SETTINGS_FIELDS)
        .eq("id", TRIAL_SETTINGS_ID)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise RuntimeError("Seller trial settings unavailable")
    return dict(result.data[0])


def _public_settings(row: dict) -> dict:
    return {
        "auto_trial_enabled": row.get("auto_trial_enabled") is True,
        "standard_trial_days": int(row.get("standard_trial_days") or 14),
        "founding_trial_days": int(row.get("founding_trial_days") or 60),
        "trial_plan": str(row.get("trial_plan") or "basic"),
        "standard_eligible_from": row.get("standard_eligible_from"),
        "version": int(row.get("version") or 1),
        "updated_at": row.get("updated_at"),
    }


async def control_trial_get(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        _, error_response = _verify_superadmin(
            request,
            data,
            scope="control-trials-read",
        )
        if error_response:
            return error_response

        settings = _load_settings()
        grants = (
            api.supabase.table("seller_trial_grants")
            .select("id")
            .limit(1000)
            .execute()
        )
        return _response(
            {
                "ok": True,
                "settings": _public_settings(settings),
                "grant_count": len(grants.data or []),
            }
        )
    except Exception as error:
        print(
            f"[seller_trial_control] get failed: {type(error).__name__}",
            flush=True,
        )
        return _response(
            {"ok": False, "error": "Trial settings unavailable"},
            status=503,
        )


async def control_trial_save(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        telegram_id, error_response = _verify_superadmin(
            request,
            data,
            scope="control-trials-write",
        )
        if error_response:
            return error_response

        current = _load_settings()
        try:
            expected_version = int(data.get("expected_version"))
        except (TypeError, ValueError):
            return _response(
                {"ok": False, "error": "Invalid version"},
                status=400,
            )

        if expected_version != int(current.get("version") or 1):
            return _response(
                {
                    "ok": False,
                    "error": "Trial settings changed on another device",
                    "code": "VERSION_CONFLICT",
                },
                status=409,
            )

        auto_trial_enabled = data.get("auto_trial_enabled")
        if not isinstance(auto_trial_enabled, bool):
            return _response(
                {"ok": False, "error": "Invalid auto_trial_enabled"},
                status=400,
            )

        standard_days = _bounded_int(
            data.get("standard_trial_days"),
            minimum=1,
            maximum=90,
            field="standard_trial_days",
        )
        founding_days = _bounded_int(
            data.get("founding_trial_days"),
            minimum=1,
            maximum=180,
            field="founding_trial_days",
        )

        changed_fields = []
        if (current.get("auto_trial_enabled") is True) != auto_trial_enabled:
            changed_fields.append("auto_trial_enabled")
        if int(current.get("standard_trial_days") or 0) != standard_days:
            changed_fields.append("standard_trial_days")
        if int(current.get("founding_trial_days") or 0) != founding_days:
            changed_fields.append("founding_trial_days")

        if not changed_fields:
            return _response(
                {
                    "ok": True,
                    "unchanged": True,
                    "settings": _public_settings(current),
                }
            )

        audit_request_id = api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="seller_trial.settings.update",
            entity_type="seller_trial_settings",
            entity_id=TRIAL_SETTINGS_ID,
            outcome="requested",
            metadata={"changed_fields": changed_fields},
            required=True,
        )
        if not audit_request_id:
            return api.audit_unavailable_response()

        now_iso = datetime.now(timezone.utc).isoformat()
        update_payload = {
            "auto_trial_enabled": auto_trial_enabled,
            "standard_trial_days": standard_days,
            "founding_trial_days": founding_days,
            "version": expected_version + 1,
            "updated_at": now_iso,
            "updated_by_telegram_id": telegram_id,
        }

        # Turning automatic trials on defines a clean eligibility boundary.
        # Sellers created while the feature was disabled are not silently
        # backfilled when the switch is enabled later.
        if (
            current.get("auto_trial_enabled") is not True
            and auto_trial_enabled is True
        ):
            update_payload["standard_eligible_from"] = now_iso
            changed_fields.append("standard_eligible_from")

        result = (
            api.supabase.table("seller_trial_settings")
            .update(update_payload)
            .eq("id", TRIAL_SETTINGS_ID)
            .eq("version", expected_version)
            .execute()
        )
        saved = result.data[0] if result.data else None
        if not saved:
            api.record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="seller_trial.settings.update",
                entity_type="seller_trial_settings",
                entity_id=TRIAL_SETTINGS_ID,
                outcome="failure",
                request_id=audit_request_id,
                metadata={"error_code": "VERSION_CONFLICT"},
            )
            return _response(
                {
                    "ok": False,
                    "error": "Trial settings changed on another device",
                    "code": "VERSION_CONFLICT",
                },
                status=409,
            )

        api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="seller_trial.settings.update",
            entity_type="seller_trial_settings",
            entity_id=TRIAL_SETTINGS_ID,
            outcome="success",
            request_id=audit_request_id,
            metadata={
                "changed_fields": changed_fields,
                "version": expected_version + 1,
            },
        )

        confirmed = _load_settings()
        return _response(
            {
                "ok": True,
                "settings": _public_settings(confirmed),
            }
        )
    except ValueError as error:
        return _response({"ok": False, "error": str(error)}, status=400)
    except Exception as error:
        print(
            f"[seller_trial_control] save failed: {type(error).__name__}",
            flush=True,
        )
        return _response(
            {"ok": False, "error": "Trial settings unavailable"},
            status=503,
        )


async def control_trial_sellers(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        _, error_response = _verify_superadmin(
            request,
            data,
            scope="control-trials-sellers",
        )
        if error_response:
            return error_response

        sellers = (
            api.supabase.table("sellers")
            .select(
                "id,shop_name,plan,plan_expires_at,active,status,created_at"
            )
            .order("created_at", desc=True)
            .limit(200)
            .execute()
        )
        grants = (
            api.supabase.table("seller_trial_grants")
            .select("seller_id,trial_kind,plan,activated_at,expires_at,revoked_at")
            .limit(500)
            .execute()
        )
        grant_by_seller = {
            str(row.get("seller_id")): row
            for row in (grants.data or [])
            if row.get("seller_id") is not None
        }

        rows = []
        for seller in sellers.data or []:
            seller_key = str(seller.get("id") or "")
            grant = grant_by_seller.get(seller_key)
            rows.append(
                {
                    "id": seller_key,
                    "shop_name": str(seller.get("shop_name") or "Магазин"),
                    "plan": str(seller.get("plan") or "free"),
                    "plan_expires_at": seller.get("plan_expires_at"),
                    "active": seller.get("active") is True,
                    "status": str(seller.get("status") or ""),
                    "created_at": seller.get("created_at"),
                    "trial": (
                        {
                            "trial_kind": grant.get("trial_kind"),
                            "plan": grant.get("plan"),
                            "activated_at": grant.get("activated_at"),
                            "expires_at": grant.get("expires_at"),
                            "revoked_at": grant.get("revoked_at"),
                        }
                        if grant
                        else None
                    ),
                }
            )

        return _response({"ok": True, "sellers": rows})
    except Exception as error:
        print(
            f"[seller_trial_control] seller list failed: {type(error).__name__}",
            flush=True,
        )
        return _response(
            {"ok": False, "error": "Seller list unavailable"},
            status=503,
        )


async def control_trial_grant_founding(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        telegram_id, error_response = _verify_superadmin(
            request,
            data,
            scope="control-trials-grant",
        )
        if error_response:
            return error_response

        seller_id = _seller_id(data.get("seller_id"))

        seller_result = (
            api.supabase.table("sellers")
            .select("id,shop_name")
            .eq("id", seller_id)
            .limit(1)
            .execute()
        )
        seller = seller_result.data[0] if seller_result.data else None
        if not seller:
            return _response(
                {"ok": False, "error": "Seller not found"},
                status=404,
            )

        audit_request_id = api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="seller_trial.founding_grant",
            entity_type="seller",
            entity_id=str(seller_id),
            outcome="requested",
            metadata={"trial_kind": "founding"},
            required=True,
        )
        if not audit_request_id:
            return api.audit_unavailable_response()

        rpc_response = api.supabase.rpc(
            "dz_activate_seller_trial",
            {
                "p_seller_id": seller_id,
                "p_kind": "founding",
            },
        ).execute()
        result = _rpc_payload(rpc_response)

        if result.get("ok") is not True:
            code = str(result.get("code") or "TRIAL_GRANT_FAILED")
            api.record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="seller_trial.founding_grant",
                entity_type="seller",
                entity_id=str(seller_id),
                outcome="failure",
                request_id=audit_request_id,
                metadata={"error_code": code},
            )
            messages = {
                "SELLER_NOT_ACTIVE": "Продавец должен быть активным",
                "EXISTING_ENTITLEMENT_ACTIVE": (
                    "У продавца уже есть активный тариф с будущей датой окончания"
                ),
                "PAID_ACCESS_HISTORY": (
                    "Founding trial не выдаётся продавцу с историей оплаченного доступа"
                ),
                "TRIAL_SETTINGS_UNAVAILABLE": "Настройки trial недоступны",
            }
            return _response(
                {
                    "ok": False,
                    "code": code,
                    "error": messages.get(code, "Не удалось выдать бесплатный период"),
                },
                status=409,
            )

        api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="seller_trial.founding_grant",
            entity_type="seller",
            entity_id=str(seller_id),
            outcome="success",
            request_id=audit_request_id,
            metadata={
                "trial_kind": result.get("trial_kind"),
                "reused": result.get("reused") is True,
            },
        )

        return _response(
            {
                "ok": True,
                "seller": {
                    "id": str(seller_id),
                    "shop_name": str(seller.get("shop_name") or "Магазин"),
                },
                "grant": result,
            }
        )
    except ValueError as error:
        return _response({"ok": False, "error": str(error)}, status=400)
    except Exception as error:
        print(
            f"[seller_trial_control] founding grant failed: {type(error).__name__}",
            flush=True,
        )
        return _response(
            {"ok": False, "error": "Trial grant unavailable"},
            status=503,
        )


def register_seller_trial_lifecycle(app: web.Application) -> None:
    routes = (
        ("/control/trials/get", control_trial_get),
        ("/control/trials/save", control_trial_save),
        ("/control/trials/sellers", control_trial_sellers),
        ("/control/trials/grant-founding", control_trial_grant_founding),
    )
    for path, handler in routes:
        app.router.add_post(path, handler)
        app.router.add_route("OPTIONS", path, lambda _request: web.Response())
