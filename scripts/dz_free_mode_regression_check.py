#!/usr/bin/env python3
"""Behavioural and static regression gate for the DZ seller free mode."""

from __future__ import annotations

import inspect
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot import seller_entitlement as se  # noqa: E402
from bot import seller_plan_capabilities as spc  # noqa: E402
from bot.fastapi_admin_mutation_service import (  # noqa: E402
    AdminMutationError,
    set_seller_free_mode_sync,
)


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeRpc:
    def __init__(self, client):
        self.client = client

    def execute(self):
        self.client.calls.append((self.name, dict(self.params)))
        if self.client.error is not None:
            raise self.client.error
        result = self.client.result
        return FakeResponse(result(self.name, self.params) if callable(result) else result)


class FakeClient:
    def __init__(self, result, error=None):
        self.calls: list[tuple[str, dict]] = []
        self.result = result
        self.error = error

    def rpc(self, name, params=None):
        handle = FakeRpc(self)
        handle.name = name
        handle.params = params or {}
        return handle


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def check_entitlement_python() -> None:
    require(
        not hasattr(spc, "UNLIMITED_PRODUCT_LIMIT"),
        "artificial UNLIMITED_PRODUCT_LIMIT must be removed",
    )
    require(spc.seller_product_limit({"plan": "pro"}) is None, "pro plan must be unlimited")
    require(spc.seller_product_limit({"plan": "vip"}) is None, "vip plan must be unlimited")
    require(spc.seller_product_limit({"plan": "free"}) == 5, "free plan keeps 5 products")
    require(spc.seller_product_limit({"plan": "basic"}) == 30, "basic plan keeps 30 products")

    free_client = FakeClient(lambda name, params: [{
        "free_mode": True,
        "effective_plan": "free",
        "product_limit": None,
        "ai_enabled": True,
        "ai_daily_limit": 20,
    }])
    ent = se.seller_effective_entitlement_sync(free_client, {"id": 7, "plan": "free"})
    require(ent["free_mode"] is True, "free mode flag from RPC")
    require(ent["product_limit"] is None, "free mode must not impose a product limit")
    require(ent["ai_enabled"] is True and ent["ai_daily_limit"] == 20, "AI limit comes from RPC")
    require(
        free_client.calls[0][0] == "seller_effective_entitlement"
        and free_client.calls[0][1] == {"p_seller_id": 7},
        "entitlement RPC contract",
    )
    require(se.seller_effective_product_limit_sync(free_client, 7) is None, "limit helper")

    paid_client = FakeClient([{
        "free_mode": False,
        "effective_plan": "basic",
        "product_limit": 30,
        "ai_enabled": True,
        "ai_daily_limit": None,
    }])
    paid = se.seller_effective_entitlement_sync(paid_client, {"id": 8, "plan": "basic"})
    require(paid["product_limit"] == 30 and paid["free_mode"] is False, "paid plan stays limited")

    legacy = se.seller_effective_entitlement_sync(object(), {"id": 9, "plan": "free"})
    require(legacy["product_limit"] == 5 and legacy["free_mode"] is False, "legacy fallback")

    expired_seller = {
        "id": 10,
        "plan": "basic",
        "plan_expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
    }
    expired = se.seller_effective_entitlement_sync(object(), expired_seller)
    require(expired["effective_plan"] == "free" and expired["product_limit"] == 5, "expired plan")

    decorated = spc.decorate_seller_entitlement(
        se.apply_seller_entitlement({"id": 7, "plan": "free"}, ent)
    )
    require(decorated["free_mode"] is True, "decorated free mode")
    require(decorated["effective_product_limit"] is None, "decorated unlimited products")
    require(decorated["unlimited_products"] is True, "decorated unlimited flag")
    require(decorated["effective_plan_name"] == "Бесплатный режим", "decorated plan name")
    require("__entitlement" not in decorated, "hidden entitlement key must not leak")
    require(
        all(item["free_mode"] is True and item["product_limit"] is None
            for item in decorated["plan_catalog"]),
        "catalog reflects free mode",
    )

    paid_decorated = spc.decorate_seller_entitlement({"id": 8, "plan": "basic"})
    require(paid_decorated["effective_product_limit"] == 30, "paid decorated limit")
    require(paid_decorated["effective_plan_name"] == "Start", "paid plan name unchanged")
    require(
        all(item["free_mode"] is False for item in paid_decorated["plan_catalog"]),
        "paid catalog has no free mode",
    )

    blocked_seller = {"id": 11, "plan": "free", "status": "blocked"}
    blocked = se.seller_effective_entitlement_sync(free_client, blocked_seller)
    require(blocked["free_mode"] is False, "blocked seller must not get free mode")
    require(blocked["product_limit"] == 0, "blocked seller product limit must be 0")
    require(blocked["ai_enabled"] is False and blocked["ai_daily_limit"] == 0,
            "blocked seller must not get AI in free mode")
    blocked_legacy = se.seller_effective_entitlement_sync(object(), blocked_seller)
    require(blocked_legacy["product_limit"] == 0 and blocked_legacy["ai_enabled"] is False,
            "blocked seller legacy fallback must grant nothing")
    inactive_seller = {"id": 12, "plan": "basic", "status": "active", "active": False}
    inactive = se.seller_effective_entitlement_sync(free_client, inactive_seller)
    require(inactive["free_mode"] is False and inactive["product_limit"] == 0 and inactive["ai_enabled"] is False,
            "inactive seller must not get capabilities")
    blocked_decorated = spc.decorate_seller_entitlement(
        se.apply_seller_entitlement(blocked_seller, blocked)
    )
    require(blocked_decorated["effective_product_limit"] == 0, "blocked decorated limit is 0")
    require(blocked_decorated["unlimited_products"] is False, "blocked seller is not unlimited")
    server_zero = spc.decorate_seller_entitlement(
        {"id": 13, "plan": "free"},
        entitlement={"free_mode": True, "effective_plan": "free", "product_limit": 0,
                     "ai_enabled": False, "ai_daily_limit": 0},
    )
    require(server_zero["effective_product_limit"] == 0, "server product_limit 0 must not be overridden")


def check_free_mode_switch() -> None:
    on = FakeClient(True)
    require(se.seller_free_mode_enabled_sync(on) is True, "switch true")
    off = FakeClient(False)
    require(se.seller_free_mode_enabled_sync(off) is False, "switch false")
    missing = FakeClient(None, error=RuntimeError("PGRST202 Could not find the function"))
    require(se.seller_free_mode_enabled_sync(missing) is True, "missing RPC keeps payments blocked")
    forbidden = FakeClient(None, error=RuntimeError("permission denied for function"))
    require(se.seller_free_mode_enabled_sync(forbidden) is True, "access error keeps payments blocked")
    broken = FakeClient(None, error=RuntimeError("connection reset"))
    require(se.seller_free_mode_enabled_sync(broken) is True, "DB error fails closed as on")
    require(se.seller_free_mode_enabled_sync(object()) is True, "no rpc client keeps payments blocked")
    require(se.seller_free_mode_enabled_sync(FakeClient(None)) is True, "null answer keeps payments blocked")
    require(se.seller_free_mode_enabled_sync(FakeClient([])) is True, "empty answer keeps payments blocked")


def check_ai_quota_python() -> None:
    client = FakeClient({"ok": True})
    reservation = se.reserve_ai_generation_sync(
        client, 5, reservation_id="11111111-1111-1111-1111-111111111111",
        input_bytes=1024, max_output_tokens=se.AI_GENERATION_MAX_OUTPUT_TOKENS,
    )
    require(reservation == "11111111-1111-1111-1111-111111111111", "reservation id kept")
    name, params = client.calls[0]
    require(name == "dz_ai_quota_reserve", "reserve RPC name")
    require(params["p_max_output_tokens"] == se.AI_GENERATION_MAX_OUTPUT_TOKENS, "output cap")

    try:
        se.reserve_ai_generation_sync(client, 5, input_bytes=se.AI_GENERATION_MAX_INPUT_BYTES + 1)
        raise AssertionError("oversized AI input must be rejected")
    except se.AIQuotaError as error:
        require(error.code == "AI_INPUT_TOO_LARGE" and error.status == 413, "oversized input code")
    try:
        se.reserve_ai_generation_sync(
            client, 5, input_bytes=10, max_output_tokens=se.AI_GENERATION_MAX_OUTPUT_TOKENS + 1
        )
        raise AssertionError("oversized AI output limit must be rejected")
    except se.AIQuotaError as error:
        require(error.code == "AI_OUTPUT_LIMIT_INVALID", "output limit code")

    limit_client = FakeClient(None, error=RuntimeError("ERROR: AI_DAILY_LIMIT"))
    try:
        se.reserve_ai_generation_sync(limit_client, 5, input_bytes=10)
        raise AssertionError("daily limit error must surface")
    except se.AIQuotaError as error:
        require(error.status == 429 and error.code == "AI_DAILY_LIMIT", "daily limit mapping")

    for unreserved_client, label in (
        (FakeClient(None, error=RuntimeError("PGRST202 Could not find the function")), "missing RPC"),
        (FakeClient(None, error=RuntimeError("connection reset")), "DB error"),
        (FakeClient({"skipped": True}), "skipped result"),
        (FakeClient({}), "empty result"),
        (None, "no client"),
    ):
        try:
            se.reserve_ai_generation_sync(unreserved_client, 5, input_bytes=10)
            raise AssertionError(f"AI reserve must fail closed on {label}")
        except se.AIQuotaError as error:
            require(
                error.status == 503 and error.code == "AI_QUOTA_UNAVAILABLE",
                f"AI reserve fail-closed mapping for {label}: {error.code}",
            )

    commit_client = FakeClient({"status": "committed"})
    se.commit_ai_generation_sync(commit_client, "res-1")
    refund_client = FakeClient({"status": "refunded"})
    se.refund_ai_generation_sync(refund_client, "res-1", "provider rejected")
    ambiguous_client = FakeClient({"status": "ambiguous"})
    se.mark_ai_generation_ambiguous_sync(ambiguous_client, "res-1", "timeout")
    require(commit_client.calls[0][0] == "dz_ai_quota_commit", "commit RPC")
    require(refund_client.calls[0][0] == "dz_ai_quota_refund", "refund RPC")
    require(refund_client.calls[0][1] == {"p_reservation_id": "res-1", "p_reason": "provider rejected"}, "refund params")
    require(ambiguous_client.calls[0][0] == "dz_ai_quota_mark_ambiguous", "ambiguous RPC")

    require(se.is_definite_provider_failure("AI_PROVIDER_IMAGE_REJECTED"), "definite failure")
    require(not se.is_definite_provider_failure("AI_TIMEOUT"), "timeout is ambiguous")
    require(not se.is_definite_provider_failure(None), "unknown is ambiguous")
    require(se.AI_GENERATION_MAX_INPUT_BYTES <= 64 * 1024, "bounded AI input")
    require(se.AI_GENERATION_MAX_OUTPUT_TOKENS == 800, "bounded AI output matches Gemini config")
    api_source = read("bot/api.py")
    require('"max_output_tokens": 800' in api_source, "legacy Gemini config keeps bounded output 800")


def check_admin_switch() -> None:
    client = FakeClient({"enabled": True})
    result = set_seller_free_mode_sync(
        client, "12345", True, "launch", ai_daily_limit=10, ai_daily_global_limit=100
    )
    require(result == {"enabled": True}, "admin RPC result")
    name, params = client.calls[0]
    require(name == "dz_admin_set_seller_free_mode", "admin RPC name")
    require(params == {
        "p_enabled": True,
        "p_actor_telegram_id": "12345",
        "p_reason": "launch",
        "p_ai_daily_limit_per_seller": 10,
        "p_ai_daily_global_limit": 100,
    }, f"admin RPC params mismatch: {params}")

    for bad_call in (
        lambda: set_seller_free_mode_sync(client, "abc", True),
        lambda: set_seller_free_mode_sync(client, "12345", "yes"),
        lambda: set_seller_free_mode_sync(client, "12345", True, "x" * 201),
    ):
        try:
            bad_call()
            raise AssertionError("invalid admin free-mode call must fail")
        except AdminMutationError:
            pass

    rejected = FakeClient(None, error=RuntimeError("NEVO_ERROR:FREE_MODE_ACTOR_REQUIRED"))
    try:
        set_seller_free_mode_sync(rejected, "12345", True)
        raise AssertionError("SQL rejection must map to AdminMutationError")
    except AdminMutationError:
        pass

    signature = inspect.signature(set_seller_free_mode_sync)
    require(
        {"ai_daily_limit", "ai_daily_global_limit"}.issubset(signature.parameters),
        "admin switch accepts AI limit overrides",
    )


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def check_static_contracts() -> None:
    for path in list((ROOT / "bot").glob("*.py")) + list((ROOT / "webapp").rglob("*.js")) + list((ROOT / "webapp").rglob("*.html")):
        if path.name in {"seller_entitlement.py"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        require("999999" not in text, f"artificial unlimited limit leaked into {path.relative_to(ROOT)}")

    selector = read("bot/dz_seller_payment_selector.py")
    require("seller_free_mode_enabled_sync" in selector, "selector checks free mode")
    require("selector_blocked_free_mode" in selector, "selector logs blocked checkout")
    checkout = read("bot/dz_seller_payment_checkout.py")
    require("seller_free_mode_enabled_sync" in checkout, "Platega checkout checks free mode")
    require("checkout_blocked_free_mode" in checkout, "Platega checkout blocks payment")
    require("method_blocked_free_mode" in checkout, "Platega method selection blocked")
    stars = read("bot/dz_seller_stars_checkout.py")
    require("seller_free_mode_enabled_sync" in stars, "Stars checkout checks free mode")
    require("Бесплатный режим" in stars, "Stars free mode copy")

    admin_mutations = read("bot/fastapi_admin_mutations.py")
    require('"/seller-free-mode"' in admin_mutations, "admin free mode endpoint")
    require("ADMIN_CHAT_ID" in admin_mutations, "admin endpoint is admin-only")
    admin_service = read("bot/fastapi_admin_mutation_service.py")
    require("launch_protected" in admin_service, "hide over limit skips launch protected")
    require("p_ai_daily_limit_per_seller" in admin_service, "ai limit param matches SQL")

    ai_endpoint = read("bot/fastapi_ai_description.py")
    require("reserve_ai_generation_sync" in ai_endpoint, "AI quota reserved")
    require("commit_ai_generation_sync" in ai_endpoint, "AI quota committed")
    require("refund_ai_generation_sync" in ai_endpoint, "AI quota refunded on definite failure")
    require("mark_ai_generation_ambiguous_sync" in ai_endpoint, "ambiguous AI marked")
    require("is_definite_provider_failure" in ai_endpoint, "definite failure classification")
    require("AI_IMAGE_RESPONSE_MAX_BYTES" in ai_endpoint, "image size cap")
    require("AI_DESCRIPTION_REQUEST_MAX_BYTES" in ai_endpoint, "request size cap")
    require("AI_PROVIDER_RESPONSE_MAX_BYTES" in ai_endpoint, "provider response cap")
    require("AI_GENERATION_MAX_INPUT_BYTES" in ai_endpoint, "input size cap")
    require("AI_GENERATION_MAX_PROVIDER_ATTEMPTS = 2" in ai_endpoint, "bounded provider attempts")
    handler_at = ai_endpoint.index("_reserve_quota_sync,")
    provider_at = ai_endpoint.index("description = await provider_generate(")
    require(handler_at < provider_at, "provider must not be called before quota reservation")
    require("AI_QUOTA_UNAVAILABLE" in read("bot/seller_entitlement.py"), "AI reserve fails closed")
    update_service = read("bot/fastapi_product_update_service.py")
    require("Seller not active" in update_service, "update rejects inactive seller")
    require("launch_protected" in update_service, "protected products republish above limit")

    plan_capabilities = read("bot/seller_plan_capabilities.py")
    require("if free_mode:\n        product_limit = None" not in plan_capabilities,
            "server product_limit must not be overwritten by free mode")

    tariffs = read("webapp/js/dz-early-launch-tariffs.js")
    require("Бесплатный режим" in tariffs, "tariffs free mode status")
    require("Без ограничений" in tariffs, "tariffs unlimited label")
    require("free_mode === true" in tariffs, "tariffs read backend free mode")
    require("dz-seller-free-mode" in tariffs, "tariffs free mode section")
    require("Оформить" in tariffs, "paid checkout CTA preserved")

    profile = read("webapp/js/seller-workspace-profile.js")
    require("DZ_SELLER_FREE_MODE" in profile, "profile publishes free mode")
    require("window.DZ_SELLER_PLAN_CATALOG = seller.plan_catalog" in profile, "catalog bridge preserved")

    admin = read("webapp/admin.html")
    require("Бесплатный режим" in admin, "admin free mode status")
    require("Без ограничений" in admin, "admin unlimited label")
    require("free_mode === true" in admin, "admin reads free mode")
    require("subscriptionPlansBlock" in admin, "admin hides paid plans in free mode")

    sql_files = sorted((ROOT / "sql").glob("20261220_stage_dz_*.sql"))
    require(len(sql_files) == 3, "three free mode migrations present")
    all_sql = "\n".join(path.read_text(encoding="utf-8") for path in sql_files)
    for needle in (
        "platform_flags",
        "seller_free_mode",
        "launch_protected",
        "pg_advisory_xact_lock",
        "for share",
        "dz_admin_set_seller_free_mode",
        "dz_ai_quota_reserve",
        "dz_ai_quota_commit",
        "dz_ai_quota_refund",
        "dz_ai_quota_mark_ambiguous",
        "dz_ai_quota_admin_refund",
    ):
        require(needle in all_sql, f"SQL migration missing {needle}")
    for rpc_name in (
        se.RPC_AI_QUOTA_RESERVE,
        se.RPC_AI_QUOTA_COMMIT,
        se.RPC_AI_QUOTA_REFUND,
        se.RPC_AI_QUOTA_MARK_AMBIGUOUS,
        se.RPC_ADMIN_SET_SELLER_FREE_MODE,
        se.RPC_SELLER_EFFECTIVE_ENTITLEMENT,
        se.RPC_SELLER_FREE_MODE_ENABLED,
    ):
        require(rpc_name in all_sql, f"RPC {rpc_name} must exist in SQL migrations")
        require("nevo_" not in rpc_name, f"RPC {rpc_name} must use canonical dz_ prefix")
    require("revoke all on table public.platform_flags" in all_sql, "platform_flags revoked from public")
    require("from public, anon, authenticated" in all_sql, "anon/authenticated revoked")
    require("to service_role" in all_sql, "service_role grants")


def main() -> int:
    check_entitlement_python()
    check_free_mode_switch()
    check_ai_quota_python()
    check_admin_switch()
    check_static_contracts()
    print("DZ_FREE_MODE_REGRESSION_OK: entitlement, AI quotas, payment kill-switch, admin switch, frontend and SQL contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
