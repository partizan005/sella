from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


bot_guard = read("bot/dz_payment_readiness.py")
bot_entrypoint = read("bot/dz_bot_entrypoint.py")
api_server = read("bot/api_server.py")
admin = read("webapp/admin.html")
runtime = read("webapp/js/runtime-stability.js")
composition = read("webapp/js/frontend-composition.js")
kill_switch = read("webapp/js/dz-payment-kill-switch.js")
early_launch = read("webapp/js/dz-early-launch-tariffs.js")

require("PreCheckoutQuery" in bot_guard, "bot kill switch must handle Telegram pre-checkout updates")
require(
    "runtime.dp.pre_checkout_query.outer_middleware(_PreCheckoutKillSwitchMiddleware())" in bot_guard,
    "pre-checkout kill switch must be installed before legacy handlers run",
)
require("event.successful_payment is not None" in bot_guard, "legacy successful payments must be intercepted")
require(
    "blocked legacy successful_payment" in bot_guard and "return None" in bot_guard,
    "legacy successful payment must fail closed before the old activation handler",
)
require(
    'command == "/start"' in bot_guard and '"subscription" in start_payload' in bot_guard,
    "legacy /start subscription deep links must be intercepted",
)
require(
    '"terms" in start_payload' in bot_guard,
    "legacy /start terms deep links must not expose obsolete subscription copy",
)
require(
    "subscribe_" in bot_guard and "confirm_subscribe_" in bot_guard,
    "obsolete subscription callbacks must stay blocked",
)
require(
    "Старое оформление через Telegram Stars отключено" in bot_guard,
    "pre-checkout rejection must clearly identify the retired Stars route",
)
require(
    bot_entrypoint.index("install_payment_readiness(bot_runtime)")
    < bot_entrypoint.index("asyncio.run(bot_runtime.main())"),
    "payment kill switch must install before the main bot polling runtime starts",
)

require('"/subscription-invoice"' in api_server, "legacy invoice route must remain explicitly guarded")
require(
    "SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server,
    "legacy HTTP invoice route must remain fail closed",
)

require("const BUILD = '17.1.0'" in kill_switch, "client kill switch must expose the Stage 17.1 build")
require("openSubscriptionSheet" in kill_switch, "standalone admin tariff entry must be intercepted")
require("[data-buy-plan]" in kill_switch, "standalone admin legacy buy buttons must be intercepted")
require("stopImmediatePropagation()" in kill_switch, "legacy click handler must be stopped before old inline checkout runs")
require("DZ_EARLY_LAUNCH_TARIFFS" in kill_switch, "legacy admin entry must redirect to the canonical DZ tariff sheet")
require("window.buySubscription = blockedBuy" in kill_switch, "direct legacy buy calls must fail closed")
require("setInterval(" not in kill_switch, "kill switch must not introduce recurring polling")
require("new MutationObserver" not in kill_switch, "kill switch must not introduce a DOM observer")

require(
    "dz-payment-kill-switch.js" in composition and "loadDzPaymentKillSwitch();" in composition,
    "frontend composition must load the payment kill switch on standalone admin pages",
)
require(
    "DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0'" in composition,
    "composition cache busting must track the Stage 17.1 kill switch build",
)

if "openSubscriptionSheet()" in admin:
    require(
        "openSubscriptionSheet" in kill_switch,
        "legacy admin subscription sheet must be guarded while it remains in the file",
    )
if "data-buy-plan" in admin:
    require(
        "[data-buy-plan]" in kill_switch,
        "legacy admin purchase buttons must be guarded while they remain in the file",
    )

require("subscription-invoice" not in early_launch, "canonical tariff UI must not create legacy invoices")
require("openInvoice" not in early_launch, "canonical tariff UI must not call Telegram invoice UI")
require("Stars" not in early_launch, "canonical tariff UI must not advertise the retired Stars flow")

for forbidden in ("X-MerchantId", "X-Secret", "app.platega.io"):
    require(forbidden not in kill_switch, f"kill switch must not contain provider integration or secrets: {forbidden}")

print("STAGE17_1_LEGACY_PAYMENT_KILL_SWITCH_OK")
