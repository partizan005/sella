"""Stage P2.11 — read-only seller entitlement origin classification.

This module never changes seller access. It only explains the strongest evidence
available for the current plan so legacy/manual access survives future cutovers.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from aiohttp import web


ENTITLEMENT_ROUTE = "/control/entitlements/inspect"
FAR_FUTURE_DAYS = 3650
EVIDENCE_EXPIRY_TOLERANCE_SECONDS = 60
FREE_PLANS = frozenset({"", "free", "start"})
PROVIDER_HISTORY_STATUSES = frozenset({"paid", "applied"})
CURRENT_PROVIDER_STATUS = "applied"


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _parse_ts(value: Any) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _same_expiry(current_value: Any, evidence_value: Any) -> bool:
    """Require both expiries and treat only near-identical timestamps as current proof."""

    current = _parse_ts(current_value)
    evidence = _parse_ts(evidence_value)
    if current is None or evidence is None:
        return False
    return abs((current - evidence).total_seconds()) <= EVIDENCE_EXPIRY_TOLERANCE_SECONDS


def _seller_key(value: Any) -> str:
    return str(value or "").strip()


def _latest(rows: Iterable[dict[str, Any]], *fields: str) -> dict[str, Any] | None:
    def score(row: dict[str, Any]) -> datetime:
        for field in fields:
            parsed = _parse_ts(row.get(field))
            if parsed is not None:
                return parsed
        return datetime.min.replace(tzinfo=timezone.utc)

    candidates = list(rows)
    if not candidates:
        return None
    return max(candidates, key=score)


def classify_entitlement(
    seller: dict[str, Any],
    *,
    manual_audits: Iterable[dict[str, Any]] = (),
    provider_orders: Iterable[dict[str, Any]] = (),
    legacy_payments: Iterable[dict[str, Any]] = (),
    trial_grants: Iterable[dict[str, Any]] = (),
    trial_history_available: bool = True,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return an explanation only; never normalize or mutate the seller row."""

    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    plan = _norm(seller.get("plan"))
    expiry = _parse_ts(seller.get("plan_expires_at"))
    warnings: list[str] = []
    evidence: dict[str, Any] = {}
    confidence = "high"

    if plan in FREE_PLANS:
        return {
            "origin": "FREE_START",
            "confidence": "high",
            "expiry_provenance": "not_applicable",
            "warnings": [],
            "evidence": {},
        }

    provider_history = [
        row
        for row in provider_orders
        if _norm(row.get("status")) in PROVIDER_HISTORY_STATUSES
    ]
    legacy_payment_history = [
        row
        for row in legacy_payments
        if _norm(row.get("status")) == CURRENT_PROVIDER_STATUS
    ]
    same_plan_provider_history = [
        row
        for row in [*provider_history, *legacy_payment_history]
        if _norm(row.get("plan")) == plan
    ]
    current_provider_rows = [
        row
        for row in same_plan_provider_history
        if _norm(row.get("status")) == CURRENT_PROVIDER_STATUS
        and _same_expiry(seller.get("plan_expires_at"), row.get("applied_expires_at"))
    ]

    paid = _latest(
        current_provider_rows,
        "applied_at",
        "paid_at",
        "created_at",
    )
    if paid is not None:
        evidence = {
            "provider": str(paid.get("provider") or "telegram_stars_legacy")[:80],
            "paid_at": paid.get("paid_at"),
            "applied_at": paid.get("applied_at"),
            "applied_expires_at": paid.get("applied_expires_at"),
        }
        return {
            "origin": "PROVIDER_PAID",
            "confidence": "high",
            "expiry_provenance": "provider_record",
            "warnings": warnings,
            "evidence": evidence,
        }

    if same_plan_provider_history:
        warnings.append("PROVIDER_HISTORY_NOT_CURRENT")
    elif provider_history or legacy_payment_history:
        warnings.append("PROVIDER_HISTORY_PLAN_MISMATCH")

    matching_active_trials = []
    stale_matching_trials = []
    for row in trial_grants:
        if row.get("revoked_at"):
            continue
        if _norm(row.get("plan")) != plan:
            continue
        trial_expiry = _parse_ts(row.get("expires_at"))
        if not trial_expiry or trial_expiry <= now:
            continue
        if _same_expiry(seller.get("plan_expires_at"), row.get("expires_at")):
            matching_active_trials.append(row)
        else:
            stale_matching_trials.append(row)

    trial = _latest(matching_active_trials, "activated_at", "created_at")
    if trial is not None:
        evidence = {
            "trial_kind": str(trial.get("trial_kind") or "standard")[:40],
            "source": str(trial.get("source") or "system")[:80],
            "activated_at": trial.get("activated_at"),
            "expires_at": trial.get("expires_at"),
        }
        return {
            "origin": "TRIAL",
            "confidence": "high",
            "expiry_provenance": "trial_grant",
            "warnings": warnings,
            "evidence": evidence,
        }

    if stale_matching_trials:
        warnings.append("TRIAL_HISTORY_NOT_CURRENT")
    if not trial_history_available:
        warnings.append("TRIAL_EVIDENCE_UNAVAILABLE")
        confidence = "partial"

    manual_history = list(manual_audits)
    latest_manual = _latest(manual_history, "created_at")
    if latest_manual is not None and _norm((latest_manual.get("metadata") or {}).get("plan")) == plan:
        evidence = {"changed_at": latest_manual.get("created_at")}
        expiry_provenance = "unverified"
        if expiry is not None:
            warnings.append("EXPIRY_SOURCE_NOT_AUDITED")
        else:
            warnings.append("MANUAL_PLAN_WITHOUT_EXPIRY")
        return {
            "origin": "MANUAL_ADMIN",
            "confidence": confidence,
            "expiry_provenance": expiry_provenance,
            "warnings": warnings,
            "evidence": evidence,
        }

    if manual_history:
        warnings.append("MANUAL_HISTORY_NOT_CURRENT")

    if expiry is None:
        origin = "LEGACY_INDEFINITE"
        expiry_provenance = "legacy_unknown"
    elif expiry > now + timedelta(days=FAR_FUTURE_DAYS):
        origin = "LEGACY_FAR_FUTURE"
        expiry_provenance = "legacy_unknown"
    elif expiry > now:
        origin = "LEGACY_TIMED"
        expiry_provenance = "legacy_unknown"
    elif expiry <= now:
        origin = "LEGACY_EXPIRED"
        expiry_provenance = "legacy_unknown"
    else:
        origin = "LEGACY_UNKNOWN"
        expiry_provenance = "legacy_unknown"

    warnings.append("LEGACY_ACCESS_PRESERVE")
    return {
        "origin": origin,
        "confidence": confidence,
        "expiry_provenance": expiry_provenance,
        "warnings": warnings,
        "evidence": evidence,
    }


def _group_by_seller(rows: Iterable[dict[str, Any]], fields: tuple[str, ...]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        key = ""
        for field in fields:
            key = _seller_key(row.get(field))
            if key:
                break
        if key:
            grouped.setdefault(key, []).append(row)
    return grouped


def _select_rows(supabase: Any, table: str, fields: str) -> list[dict[str, Any]]:
    result = supabase.table(table).select(fields).execute()
    return list(result.data or [])


def _optional_trial_rows(supabase: Any) -> tuple[list[dict[str, Any]], bool]:
    try:
        return (
            _select_rows(
                supabase,
                "seller_trial_grants",
                "seller_id,trial_kind,plan,activated_at,expires_at,source,revoked_at,created_at",
            ),
            True,
        )
    except Exception:
        # P2.7 migration is intentionally held from production until release.
        # Missing trial evidence is surfaced in the response; it never causes
        # a legacy entitlement to be rewritten or silently treated as paid.
        return [], False


def _build_snapshot(supabase: Any) -> dict[str, Any]:
    sellers = _select_rows(
        supabase,
        "sellers",
        "id,shop_name,plan,plan_expires_at,active,status",
    )
    manual_audits = (
        supabase.table("audit_logs")
        .select("seller_id,entity_id,created_at,metadata")
        .eq("actor_role", "superadmin")
        .eq("action", "seller.change_plan")
        .eq("entity_type", "seller")
        .eq("outcome", "success")
        .execute()
    ).data or []
    provider_orders = _select_rows(
        supabase,
        "seller_subscription_orders",
        "seller_id,plan,status,provider,paid_at,applied_at,applied_expires_at,created_at",
    )
    legacy_payments = _select_rows(
        supabase,
        "subscription_payments",
        "seller_id,plan,status,currency,paid_at,applied_expires_at,created_at",
    )
    trial_grants, trial_history_available = _optional_trial_rows(supabase)

    audits_by_seller = _group_by_seller(manual_audits, ("seller_id", "entity_id"))
    orders_by_seller = _group_by_seller(provider_orders, ("seller_id",))
    payments_by_seller = _group_by_seller(legacy_payments, ("seller_id",))
    trials_by_seller = _group_by_seller(trial_grants, ("seller_id",))

    now = datetime.now(timezone.utc)
    safe_sellers = []
    counts: Counter[str] = Counter()
    for seller in sellers:
        seller_id = _seller_key(seller.get("id"))
        classification = classify_entitlement(
            seller,
            manual_audits=audits_by_seller.get(seller_id, ()),
            provider_orders=orders_by_seller.get(seller_id, ()),
            legacy_payments=payments_by_seller.get(seller_id, ()),
            trial_grants=trials_by_seller.get(seller_id, ()),
            trial_history_available=trial_history_available,
            now=now,
        )
        counts[classification["origin"]] += 1
        safe_sellers.append(
            {
                "id": seller.get("id"),
                "shop_name": str(seller.get("shop_name") or "Магазин")[:100],
                "plan": str(seller.get("plan") or "start")[:32],
                "plan_expires_at": seller.get("plan_expires_at"),
                "active": seller.get("active") is True,
                "status": str(seller.get("status") or "")[:32],
                **classification,
            }
        )

    return {
        "generated_at": now.isoformat(),
        "read_only": True,
        "sellers": safe_sellers,
        "summary": {
            "seller_count": len(safe_sellers),
            "origins": dict(sorted(counts.items())),
        },
        "evidence_availability": {
            "manual_audit": True,
            "provider_history": True,
            "trial_history": trial_history_available,
        },
    }


def register_seller_entitlement_origin(
    app: web.Application,
    *,
    supabase: Any,
    parse_and_verify_init_data: Any,
    admin_chat_id: Any,
    check_rate_limit: Any,
    rate_limit_response: Any,
    api_version: str,
) -> None:
    async def inspect_entitlements(request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        caller_telegram_id, auth_error = parse_and_verify_init_data(
            str(data.get("init_data") or "")
        )
        if auth_error or str(caller_telegram_id) != str(admin_chat_id):
            return web.json_response({"ok": False, "error": "Forbidden"}, status=403)
        if check_rate_limit(
            f"superadmin-entitlement-origin:{caller_telegram_id}",
            max_calls=30,
            window=60,
        ):
            return rate_limit_response()

        try:
            snapshot = _build_snapshot(supabase)
        except Exception as error:
            print(
                f"[seller_entitlement_origin] snapshot failed: error_type={type(error).__name__}",
                flush=True,
            )
            return web.json_response(
                {
                    "ok": False,
                    "error": "Entitlement evidence is temporarily unavailable",
                    "code": "ENTITLEMENT_EVIDENCE_UNAVAILABLE",
                    "api_version": api_version,
                },
                status=503,
            )

        return web.json_response({"ok": True, **snapshot, "api_version": api_version})

    app.router.add_post(ENTITLEMENT_ROUTE, inspect_entitlements)
