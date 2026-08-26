#!/usr/bin/env python3
"""One-shot, source-preserving cleanup for P3.6B legacy seller payments.

This script intentionally edits only the two large legacy monoliths that are
awkward to replace safely through GitHub's whole-file Contents API. It is
fail-closed:

* exact audited Git blob SHA is required for bot.py and api.py;
* edits are derived from top-level AST node spans, preserving unrelated source;
* cleaned Python must parse before either target is written;
* retired payment markers must be absent after transformation.

Run from the repository root on branch stage-p3-6-telegram-stars.
"""

from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT_PATH = ROOT / "bot" / "bot.py"
API_PATH = ROOT / "bot" / "api.py"

EXPECTED_BLOBS = {
    BOT_PATH: "2567b529c5b852c2c3dd93d046c0e4a747f551e3",
    API_PATH: "9e2eb3900cafe1bbe0624f3c5be3022a2e3407e0",
}

SELLER_BOT_URL = "https://t.me/dz_seller_bot"


def git_blob_sha(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def line_offsets(text: str) -> list[int]:
    offsets = [0]
    total = 0
    for line in text.splitlines(keepends=True):
        total += len(line)
        offsets.append(total)
    return offsets


def node_span(node: ast.AST, offsets: list[int]) -> tuple[int, int]:
    start_line = int(getattr(node, "lineno"))
    decorators = getattr(node, "decorator_list", None) or []
    if decorators:
        start_line = min(start_line, *(int(item.lineno) for item in decorators))
    end_line = int(getattr(node, "end_lineno"))
    return offsets[start_line - 1], offsets[end_line]


def assignment_names(node: ast.AST) -> set[str]:
    targets: list[ast.AST] = []
    if isinstance(node, ast.Assign):
        targets.extend(node.targets)
    elif isinstance(node, ast.AnnAssign):
        targets.append(node.target)
    else:
        return set()

    names: set[str] = set()
    for target in targets:
        if isinstance(target, ast.Name):
            names.add(target.id)
    return names


def apply_edits(text: str, edits: list[tuple[int, int, str]]) -> str:
    previous_start = len(text) + 1
    for start, end, replacement in sorted(edits, key=lambda item: item[0], reverse=True):
        if start < 0 or end < start or end > len(text):
            raise RuntimeError(f"Invalid edit span: {start}:{end}")
        if end > previous_start:
            raise RuntimeError("Overlapping cleanup edits detected")
        text = text[:start] + replacement + text[end:]
        previous_start = start
    return text


def find_top_level(tree: ast.Module, *, name: str) -> ast.AST:
    matches = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    ]
    if len(matches) != 1:
        raise RuntimeError(f"Expected exactly one top-level function {name!r}, found {len(matches)}")
    return matches[0]


def find_assignment(tree: ast.Module, *, name: str) -> ast.AST:
    matches = [node for node in tree.body if name in assignment_names(node)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected exactly one assignment {name!r}, found {len(matches)}")
    return matches[0]


def clean_marketplace_bot(source: str) -> str:
    tree = ast.parse(source, filename=str(BOT_PATH))
    offsets = line_offsets(source)
    edits: list[tuple[int, int, str]] = []

    terms_node = find_assignment(tree, name="SUBSCRIPTION_TERMS_TEXT")
    start, end = node_span(terms_node, offsets)
    edits.append((
        start,
        end,
        'SELLER_BOT_URL = "https://t.me/dz_seller_bot"\n'
        'SUBSCRIPTION_TERMS_TEXT = (\n'
        '    "📄 Условия подписки DZ\\n\\n"\n'
        '    "Платные функции продавца оформляются только в @dz_seller_bot "\n'
        '    "через Telegram Stars. Каждый период оплачивается отдельно; "\n'
        '    "автопродление и годовые Stars-подписки не используются.\\n\\n"\n'
        '    "Актуальные тарифы, стоимость и срок доступа показываются "\n'
        '    "непосредственно перед созданием счёта в DZ Seller.\\n\\n"\n'
        '    "Если Telegram уже подтвердил платёж, не оплачивайте повторно — "\n'
        '    "используйте /paysupport."\n'
        ')',
    ))

    for constant_name in ("SUBSCRIPTION_OFFERS", "TEST_SUBSCRIPTION_OFFER"):
        node = find_assignment(tree, name=constant_name)
        edits.append((*node_span(node, offsets), ""))

    remove_functions = {
        "parse_subscription_payload",
        "payment_field",
        "parse_utc_datetime",
        "subscription_table_ready",
        "recurring_is_enabled",
        "get_active_recurring_subscription",
        "create_recurring_invoice_link",
        "legacy_subscription_payment",
        "show_subscription_confirmation",
        "process_subscription",
        "pre_checkout",
        "successful_payment",
    }
    for function_name in sorted(remove_functions):
        node = find_top_level(tree, name=function_name)
        edits.append((*node_span(node, offsets), ""))

    menu_node = find_top_level(tree, name="send_subscription_menu")
    menu_code = '''async def send_subscription_menu(message: Message):
    seller, _seller_rows = get_canonical_seller(message.from_user.id)
    if not seller:
        await message.answer(
            "Вы не зарегистрированы как продавец.",
            reply_markup=get_main_menu(),
        )
        return

    plan = str(seller.get("plan") or "free").strip().lower()
    plan_name = {
        "free": "Старт",
        "basic": "Business",
        "pro": "Pro",
        "vip": "VIP",
    }.get(plan, "Старт")
    expires = str(seller.get("plan_expires_at") or "").strip()
    expires_text = f"\\nДействует до: {expires[:10]}" if expires else ""

    await message.answer(
        "Моя подписка DZ\\n\\n"
        f"Магазин: {seller.get('shop_name') or 'Мой магазин'}\\n"
        f"Тариф: {plan_name}{expires_text}\\n\\n"
        "Актуальные тарифы, оплата Telegram Stars и управление доступом "
        "находятся в @dz_seller_bot.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            nevo_button(text="Открыть DZ Seller", url=SELLER_BOT_URL)
        ]]),
    )
'''
    edits.append((*node_span(menu_node, offsets), menu_code.rstrip("\n")))

    check_node = find_top_level(tree, name="check_subscriptions")
    check_code = '''async def check_subscriptions():
    while True:
        try:
            now = datetime.now(timezone.utc)
            soon = (now + timedelta(days=3)).isoformat()
            today = now.date().isoformat()

            expiring = await asyncio.to_thread(
                lambda: supabase.table("sellers")
                .select("*")
                .neq("plan", "free")
                .lte("plan_expires_at", soon)
                .gte("plan_expires_at", now.isoformat())
                .execute()
            )
            for seller in expiring.data or []:
                last = str(seller.get("subscription_expiring_notified_at") or "")
                if last and last[:10] == today:
                    continue

                expires = str(seller.get("plan_expires_at") or "")[:10]
                plan_name = "Business" if seller.get("plan") == "basic" else "Pro"
                try:
                    await bot.send_message(
                        int(seller["telegram_id"]),
                        f"⚠️ Тариф {plan_name} истекает {expires}.\\n\\n"
                        "После окончания магазин останется активным на тарифе Старт. "
                        "Товары сверх лимита 5 будут скрыты. Продление оформляется "
                        "отдельным платежом в DZ Seller.",
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                            nevo_button(text="Открыть DZ Seller", url=SELLER_BOT_URL)
                        ]]),
                    )
                    await asyncio.to_thread(
                        lambda: supabase.table("sellers")
                        .update({"subscription_expiring_notified_at": now.isoformat()})
                        .eq("id", seller["id"])
                        .execute()
                    )
                except Exception as error:
                    print(f"Subscription warning error: {error}", flush=True)

            expired = await asyncio.to_thread(
                lambda: supabase.table("sellers")
                .select("*")
                .neq("plan", "free")
                .lt("plan_expires_at", now.isoformat())
                .execute()
            )
            for seller in expired.data or []:
                hidden_count = hide_products_over_limit(
                    seller["id"], PRODUCT_LIMITS["free"]
                )
                await asyncio.to_thread(
                    lambda: supabase.table("sellers")
                    .update({
                        "plan": "free",
                        "plan_expires_at": None,
                        "active": True,
                        "subscription_expired_notified_at": now.isoformat(),
                    })
                    .eq("id", seller["id"])
                    .execute()
                )
                try:
                    await bot.send_message(
                        int(seller["telegram_id"]),
                        "ℹ️ Платный тариф завершён.\\n\\n"
                        "Магазин продолжает работать на тарифе Старт.\\n"
                        f"Скрыто товаров сверх лимита: {hidden_count}.\\n\\n"
                        "Новый период можно оформить в DZ Seller.",
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                            nevo_button(text="Открыть DZ Seller", url=SELLER_BOT_URL)
                        ]]),
                    )
                except Exception as error:
                    print(f"Subscription expiry notice error: {error}", flush=True)
        except Exception as error:
            print(f"Subscription check error: {error}", flush=True)

        await asyncio.sleep(3600)
'''
    edits.append((*node_span(check_node, offsets), check_code.rstrip("\n")))

    cleaned = apply_edits(source, edits)
    cleaned = cleaned.replace(
        "# Owner-only live payment smoke test. It verifies Telegram checkout and\n"
        "# subscription_payments persistence without changing the seller tariff.\n",
        "",
    )

    ast.parse(cleaned, filename=str(BOT_PATH))
    forbidden = (
        "nevo_apply_subscription_payment",
        "subscription_payments",
        "TEST_SUBSCRIPTION_OFFER",
        '"stars": 1290',
        '"stars": 2490',
        '"stars": 12900',
        '"stars": 24900',
        "createInvoiceLink",
        "subscription_period",
    )
    leftovers = [needle for needle in forbidden if needle in cleaned]
    if leftovers:
        raise RuntimeError(f"bot.py still contains retired payment markers: {leftovers}")
    return cleaned


def clean_api(source: str) -> str:
    tree = ast.parse(source, filename=str(API_PATH))
    offsets = line_offsets(source)
    edits: list[tuple[int, int, str]] = []

    for constant_name in (
        "SUBSCRIPTION_TERMS_VERSION",
        "SUBSCRIPTION_PLANS",
        "SUBSCRIPTION_PLAN_ALIASES",
    ):
        node = find_assignment(tree, name=constant_name)
        edits.append((*node_span(node, offsets), ""))

    for function_name in (
        "subscription_table_ready",
        "get_latest_recurring_payment",
        "create_subscription_invoice",
        "subscription_status",
        "manage_subscription_renewal",
    ):
        node = find_top_level(tree, name=function_name)
        edits.append((*node_span(node, offsets), ""))

    cleaned = apply_edits(source, edits)

    route_patterns = (
        r"^app\.router\.add_post\(\"/subscription-invoice\", create_subscription_invoice\)\s*$",
        r"^app\.router\.add_route\('OPTIONS', '/subscription-invoice', lambda r: web\.Response\(\)\)\s*$",
        r"^app\.router\.add_post\(\"/subscription-status\", subscription_status\)\s*$",
        r"^app\.router\.add_route\('OPTIONS', '/subscription-status', lambda r: web\.Response\(\)\)\s*$",
        r"^app\.router\.add_post\(\"/subscription-renewal\", manage_subscription_renewal\)\s*$",
        r"^app\.router\.add_route\('OPTIONS', '/subscription-renewal', lambda r: web\.Response\(\)\)\s*$",
    )
    for pattern in route_patterns:
        cleaned, count = re.subn(pattern, "", cleaned, count=1, flags=re.MULTILINE)
        if count != 1:
            raise RuntimeError(f"Expected one legacy API route matching {pattern!r}, found {count}")

    health_pattern = re.compile(
        r'\n\s*"subscription_prices": \{\n'
        r'\s*key: value\["stars"\]\n'
        r'\s*for key, value in SUBSCRIPTION_PLANS\.items\(\)\n'
        r'\s*\},'
    )
    cleaned, count = health_pattern.subn("", cleaned, count=1)
    if count != 1:
        raise RuntimeError(f"Expected one legacy subscription_prices health block, found {count}")

    cleaned, count = re.subn(
        r"stars=recurring-monthly\+annual",
        "stars=telegram-stars-one-time",
        cleaned,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Expected legacy API startup Stars marker exactly once")

    ast.parse(cleaned, filename=str(API_PATH))
    forbidden = (
        "subscription_payments",
        "SUBSCRIPTION_PLANS",
        "SUBSCRIPTION_PLAN_ALIASES",
        "createInvoiceLink",
        "editUserStarSubscription",
        '"stars": 1290',
        '"stars": 2490',
        '"stars": 12900',
        '"stars": 24900',
    )
    leftovers = [needle for needle in forbidden if needle in cleaned]
    if leftovers:
        raise RuntimeError(f"api.py still contains retired payment markers: {leftovers}")
    return cleaned


def read_verified(path: Path) -> str:
    data = path.read_bytes()
    actual = git_blob_sha(data)
    expected = EXPECTED_BLOBS[path]
    if actual != expected:
        raise SystemExit(
            f"P3.6B STOP: {path.relative_to(ROOT)} blob changed. "
            f"expected={expected} actual={actual}. No files were modified."
        )
    return data.decode("utf-8")


def main() -> None:
    bot_source = read_verified(BOT_PATH)
    api_source = read_verified(API_PATH)

    cleaned_bot = clean_marketplace_bot(bot_source)
    cleaned_api = clean_api(api_source)

    # Validate both before writing either file.
    ast.parse(cleaned_bot, filename=str(BOT_PATH))
    ast.parse(cleaned_api, filename=str(API_PATH))

    BOT_PATH.write_text(cleaned_bot, encoding="utf-8", newline="\n")
    API_PATH.write_text(cleaned_api, encoding="utf-8", newline="\n")

    print("P3.6B_SOURCE_CLEANUP_OK")
    print(f"bot.py blob={git_blob_sha(BOT_PATH.read_bytes())}")
    print(f"api.py blob={git_blob_sha(API_PATH.read_bytes())}")


if __name__ == "__main__":
    main()
