import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SELLER_PATH = ROOT / "bot/dz_seller_bot.py"
ADAPTER_PATH = ROOT / "bot/dz_stars_technical_verification.py"
READINESS_PATH = ROOT / "bot/dz_payment_readiness.py"
MARKETPLACE_PATH = ROOT / "bot/bot.py"
PROCFILE_PATH = ROOT / "Procfile"
WORKFLOW_PATH = ROOT / ".github/workflows/nevo-regression.yml"

seller = SELLER_PATH.read_text(encoding="utf-8")
adapter = ADAPTER_PATH.read_text(encoding="utf-8")
readiness = READINESS_PATH.read_text(encoding="utf-8")
marketplace = MARKETPLACE_PATH.read_text(encoding="utf-8")
procfile = PROCFILE_PATH.read_text(encoding="utf-8")
workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
tree = ast.parse(adapter, filename=str(ADAPTER_PATH))
violations = []


def need(value, message):
    if not value:
        violations.append(message)


def find_function(name):
    matches = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    ]
    return matches[0] if len(matches) == 1 else None


# Bank-review-facing behavior remains byte-for-byte guarded by the established
# P2.2/P2.3 checks. The technical payment code must stay in an isolated module.
need(
    "from dz_stars_technical_verification import install_technical_verification"
    in seller,
    "isolated technical adapter is not imported",
)
need(
    "install_technical_verification(" in seller,
    "technical adapter is not installed",
)
need("send_invoice" not in seller, "public DZ Seller file gained invoice code")
need("XTR" not in seller, "public DZ Seller file gained Stars currency code")
need(
    'f"user={getattr(' not in readiness,
    "legacy payment kill switch still writes raw Telegram IDs to stdout",
)
need(
    "install_payment_readiness(sys.modules[__name__])" in marketplace,
    "direct Marketplace bot execution can bypass the payment kill switch",
)
marketplace_main = marketplace[marketplace.index("async def main():"):]
need(
    marketplace_main.index("install_payment_readiness(sys.modules[__name__])")
    < marketplace_main.index("await wait_for_bot_runtime_lease()")
    < marketplace_main.index("await run_lease_owned_bot()"),
    "Marketplace kill switch is not installed before lease-owned polling",
)
need(
    "python bot/bot.py" not in procfile
    and "NEVO_RUNTIME_ROLE=bot python bot/runtime_entrypoint.py" in procfile,
    "Procfile can bypass the guarded bot runtime entrypoint",
)
need(
    "Сейчас списание не выполняется" in seller,
    "Platega bank-review checkout is no longer fail-closed",
)
need(
    "def _pick_canonical_seller(rows):" in seller
    and "return _pick_canonical_seller(response.data or [])" in seller,
    "technical payment seller lookup is not duplicate-safe",
)
need(
    "Business · 9 990 ₽ · 30 дней" in seller
    and "Pro · 19 990 ₽ · 30 дней" in seller,
    "bank-review tariff presentation changed",
)

# Dual explicit gate, owner binding and a hidden command are mandatory. An
# absent/invalid owner ID must disable the flow even if the boolean flag is set.
for marker in (
    'SMOKE_ENABLED_ENV = "DZ_SELLER_STARS_SMOKE_ENABLED"',
    'SMOKE_OWNER_ENV = "DZ_SELLER_STARS_SMOKE_OWNER_ID"',
    "_env_flag(SMOKE_ENABLED_ENV) and configured_owner_id() > 0",
    'SMOKE_COMMAND = "stars_test"',
    "user.id != owner_id",
    "message.chat.id != owner_id",
    "query.from_user.id == owner_id",
    "user.id != owner_id or not is_expected_payload",
):
    need(marker in adapter, f"owner-only fail-closed marker missing: {marker}")
need("BotCommand" not in adapter, "hidden smoke command leaked into bot menu")

# The smoke invoice is an official one-Star Telegram XTR invoice. It must not
# call Starsov or any other top-up/reseller API.
for marker in (
    'SMOKE_CURRENCY = "XTR"',
    "SMOKE_AMOUNT = 1",
    'provider_token=""',
    "chat_id=owner_id",
    "LabeledPrice",
    "start_parameter=SMOKE_START_PARAMETER",
    "protect_content=True",
    "bot.send_invoice(",
    "bot.answer_pre_checkout_query(",
    "F.successful_payment",
):
    need(marker in adapter, f"official Stars smoke marker missing: {marker}")
need("starsov" not in adapter.lower(), "third-party Stars reseller entered checkout")
need("http://" not in adapter.lower() and "https://" not in adapter.lower(),
     "technical adapter makes an external HTTP integration")

# Both Telegram payment callbacks validate the server-authoritative identity,
# payload, currency and amount. The pre-checkout database guard is bounded well
# below Telegram's ten-second response deadline.
need(adapter.count("query.currency == SMOKE_CURRENCY") == 1,
     "pre-checkout currency validation is missing or duplicated")
need(adapter.count("query.total_amount == SMOKE_AMOUNT") == 1,
     "pre-checkout amount validation is missing or duplicated")
need("payment.currency != SMOKE_CURRENCY" in adapter,
     "successful payment currency is not revalidated")
need("payment.total_amount != SMOKE_AMOUNT" in adapter,
     "successful payment amount is not revalidated")
need("asyncio.wait_for(seller_lookup(owner_id), timeout=4.0)" in adapter,
     "pre-checkout seller validation has no bounded deadline")
need(adapter.count('seller.get("active") is not True') >= 3,
     "active seller is not checked at invoice, pre-checkout and success")

# Persistence reuses the already-verified atomic test RPC. p_is_test=True is the
# database guarantee that the one-Star verification never changes plan/expiry.
for marker in (
    '"nevo_apply_subscription_payment"',
    '"p_payment_key": f"{charge_id}:p2.4-smoke"',
    '"p_stars": SMOKE_AMOUNT',
    '"p_currency": SMOKE_CURRENCY',
    '"p_is_recurring": False',
    '"p_is_first_recurring": False',
    '"p_subscription_expiration_date": None',
    '"p_is_test": True',
    'result.get("test_mode") is not True',
    "asyncio.to_thread(",
    'if result.get("reused"):',
):
    need(marker in adapter, f"atomic test persistence marker missing: {marker}")
need(".table(" not in adapter, "adapter bypasses the atomic payment RPC")
need(".update(" not in adapter, "adapter can update seller/order state directly")

# Observability is required, but raw payment identifiers must never reach logs
# or Sentry tags. The raw charge is only passed to the protected payment RPC.
for node in ast.walk(tree):
    if not isinstance(node, ast.Call):
        continue
    function_name = ""
    if isinstance(node.func, ast.Name):
        function_name = node.func.id
    elif isinstance(node.func, ast.Attribute):
        function_name = node.func.attr
    if function_name not in {"log_event", "capture_exception"}:
        continue
    keyword_names = {keyword.arg for keyword in node.keywords if keyword.arg}
    need(
        not keyword_names.intersection(
            {"charge_id", "payment_key", "telegram_id", "user_id"}
        ),
        f"sensitive payment identity passed to {function_name}",
    )

for function_name in (
    "configured_owner_id",
    "smoke_enabled",
    "expected_payload",
    "is_expected_payload",
    "_apply_test_payment",
    "install_technical_verification",
):
    need(find_function(function_name) is not None, f"{function_name}() missing")

for marker in (
    "bot/dz_stars_technical_verification.py",
    "scripts/stage_p2_4_stars_technical_verification_regression_check.py",
    "scripts/stage_p2_4_stars_technical_verification_runtime_check.py",
    "Stage P2.4 Telegram Stars technical verification regression",
    "Stage P2.4 Telegram Stars technical verification runtime contract",
):
    need(marker in workflow, f"CI marker missing: {marker}")

if violations:
    print("STAGE_P2_4_STARS_TECHNICAL_VERIFICATION: FAILED")
    for violation in violations:
        print(f"- {violation}")
    raise SystemExit(1)

print(
    "STAGE_P2_4_STARS_TECHNICAL_VERIFICATION_OK: official one-XTR owner-only "
    "smoke is disabled by default, public Platega review behavior is unchanged, "
    "pre-checkout and successful payment are revalidated, persistence is atomic "
    "and test-safe, and no third-party Stars reseller enters the payment path."
)
