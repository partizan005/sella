import asyncio
import importlib.util
from pathlib import Path
import sys
import types
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


audit = read("bot/audit_integrity.py")
moderation = read("bot/dz_control_plane_integrity.py")
entrypoint = read("bot/dz_bot_entrypoint.py")
api_server = read("bot/api_server.py")
composition = read("webapp/js/frontend-composition.js")
ui_boundary = read("webapp/js/dz-control-plane-integrity.js")
legacy_bot = read("bot/bot.py")
legacy_index = read("webapp/index.html")

# Canonical moderation authority: legacy commands may remain as historical code,
# but the outer middleware must consume them before bot.py handlers execute.
require("/approve_" in legacy_bot and "/reject_" in legacy_bot, "legacy moderation handlers unexpectedly disappeared")
require("LEGACY_MODERATION_PREFIXES" in moderation, "legacy moderation command prefixes must be explicit")
require("runtime.dp.message.outer_middleware" in moderation, "legacy moderation must be guarded by outer middleware")
require("SUPERADMIN_WEBAPP_URL" in entrypoint or "control_plane_url=runtime.SUPERADMIN_WEBAPP_URL" in moderation,
        "legacy moderation must redirect to the embedded Control Plane")
require("Legacy-команды /approve_… и /reject_… больше не изменяют данные" in moderation,
        "owner must receive explicit legacy-mutation retirement copy")
require(".table(" not in moderation,
        "moderation guard must not become a direct table mutation authority")
require("create_client(" not in moderation and "SUPABASE_KEY" not in moderation,
        "moderation guard must not configure database authority")
require(
    entrypoint.index("install_control_plane_integrity(bot_runtime)")
    < entrypoint.index("asyncio.run(bot_runtime.main())"),
    "Control Plane moderation guard must install before polling starts",
)

# Request-scoped audit lifecycle: successful requested records are tracked and
# unresolved ones receive a sanitized failure when the handler exits.
require("api_module.record_audit_event = tracked_record" in audit,
        "audit guard must wrap the canonical record_audit_event function")
require('outcome == "requested"' in audit, "audit guard must track requested outcomes")
require("_TERMINAL_OUTCOMES" in audit and '"success"' in audit and '"failure"' in audit,
        "audit guard must recognize both terminal outcomes")
require("AUDIT_TERMINAL_OUTCOME_MISSING" in audit,
        "missing terminal outcomes need an explicit failure code")
require("app.middlewares.append(audit_terminal_middleware)" in audit,
        "audit terminal guard must be an aiohttp middleware")
for forbidden in ("request.json(", "request.text(", "request.body", "metadata=kwargs.get"):
    require(forbidden not in audit, f"audit guard must not retain request/body metadata: {forbidden}")

require("install_audit_integrity(app, api_module=api_runtime)" in api_server,
        "API entrypoint must install audit integrity before serving requests")
require(
    api_server.index("install_audit_integrity(app, api_module=api_runtime)")
    < api_server.index("register_seller_identity_integrity("),
    "audit wrapper must exist before newer trusted route modules receive the audit function",
)
require("record_audit_event=api_runtime.record_audit_event" in api_server,
        "newer trusted modules must receive the wrapped audit function")

# Exercise the guard without installing production dependencies in this narrow
# workflow. audit_integrity only needs web.middleware + Application annotations.
if importlib.util.find_spec("aiohttp") is None:
    aiohttp_stub = types.ModuleType("aiohttp")
    aiohttp_stub.web = SimpleNamespace(
        Application=object,
        middleware=lambda function: function,
    )
    sys.modules["aiohttp"] = aiohttp_stub

spec = importlib.util.spec_from_file_location(
    "stage_p2_10c_audit_integrity",
    ROOT / "bot" / "audit_integrity.py",
)
audit_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_module)

calls = []


def fake_record(request, *args, **kwargs):
    request_id = str(kwargs.get("request_id") or "req-1")
    calls.append({**kwargs, "request_id": request_id})
    return request_id


class FakeApp(dict):
    def __init__(self):
        super().__init__()
        self.middlewares = []


fake_app = FakeApp()
fake_api = SimpleNamespace(record_audit_event=fake_record)
audit_module.install(fake_app, api_module=fake_api)
require(len(fake_app.middlewares) == 1, "audit middleware must install exactly once")

fake_request = {}
fake_api.record_audit_event(
    fake_request,
    actor_telegram_id="1",
    actor_role="seller",
    seller_id="2",
    action="product.update",
    entity_type="product",
    entity_id="43",
    outcome="requested",
    required=True,
)


async def fake_handler(_request):
    return SimpleNamespace(status=500)


asyncio.run(fake_app.middlewares[0](fake_request, fake_handler))
require(len(calls) == 2, "missing terminal outcome must append exactly one failure")
require(calls[0].get("outcome") == "requested", "first audit call must be requested")
require(calls[1].get("outcome") == "failure", "guard must append failure")
require(calls[1].get("request_id") == calls[0].get("request_id"), "terminal failure must reuse request_id")
require(calls[1].get("metadata", {}).get("error_code") == "AUDIT_TERMINAL_OUTCOME_MISSING",
        "terminal failure must use canonical error code")

# Explicit terminal success must clear the pending request and not add failure.
calls.clear()
fake_request = {}
fake_api.record_audit_event(
    fake_request,
    actor_telegram_id="1",
    actor_role="seller",
    seller_id="2",
    action="product.update",
    entity_type="product",
    entity_id="43",
    outcome="requested",
    required=True,
)
fake_api.record_audit_event(
    fake_request,
    actor_telegram_id="1",
    actor_role="seller",
    seller_id="2",
    action="product.update",
    entity_type="product",
    entity_id="43",
    outcome="success",
    request_id="req-1",
)
asyncio.run(fake_app.middlewares[0](fake_request, fake_handler))
require([call.get("outcome") for call in calls] == ["requested", "success"],
        "explicit terminal success must prevent synthetic failure")

# Storefront boundary: remove the misleading custody/payout placeholder only.
require("Финансы" in legacy_index and "Баланс и выплаты" in legacy_index,
        "expected legacy finance placeholder is no longer present; retire this compatibility guard")
require("Финансы" in ui_boundary and "Баланс и выплаты" in ui_boundary,
        "boundary module must target the exact legacy finance placeholder")
require("card.remove()" in ui_boundary, "legacy finance placeholder must be removed from seller UI")
require("MutationObserver" not in ui_boundary and "setInterval(" not in ui_boundary,
        "storefront boundary must not add observers or polling")
require("fetch(" not in ui_boundary and "apiFetch" not in ui_boundary and "apiJson" not in ui_boundary,
        "storefront boundary UI must have no network or data authority")
require("DZ_CONTROL_PLANE_INTEGRITY_BUILD = 'P2.10C.0'" in composition,
        "frontend composition must own P2.10C cache busting")
require("loadDzControlPlaneIntegrity();" in composition,
        "frontend composition must load the P2.10C boundary")
require("if (!isMarketplace) return;" in composition,
        "P2.10C storefront cleanup must stay marketplace-scoped")

print("STAGE_P2_10C_CONTROL_PLANE_AUDIT_INTEGRITY_OK")
