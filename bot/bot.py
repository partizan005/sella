import os as _observability_os

from observability import (
	capture_exception,
	flush_observability,
	init_observability,
	log_event,
)


init_observability(
	service="dz-marketplace-bot",
	runtime_role="telegram-polling",
	release=_observability_os.getenv("SENTRY_RELEASE", "").strip()
	or "dz-marketplace@stage17.8",
)

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardRemove, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton as TelegramInlineKeyboardButton, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramConflictError, TelegramNetworkError
import asyncio
import os
import re
import hmac
import uuid
import aiohttp
import base64
import json
import sys
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from supabase import create_client

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
	raise RuntimeError("BOT_TOKEN environment variable is not set")
SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"


def _decode_supabase_jwt_role(value: str) -> str:
	try:
		parts = str(value or "").split(".")
		if len(parts) != 3:
			return ""
		payload = parts[1] + "=" * (-len(parts[1]) % 4)
		decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
		data = json.loads(decoded.decode("utf-8"))
		return str(data.get("role") or "").strip().lower()
	except Exception:
		return ""


def _resolve_supabase_server_key():
	for key in (
		os.getenv("SUPABASE_SECRET_KEY", "").strip(),
		os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
		os.getenv("SUPABASE_KEY", "").strip(),
	):
		if not key:
			continue
		if key.startswith("sb_secret_"):
			return key
		if _decode_supabase_jwt_role(key) == "service_role":
			return key
		raise RuntimeError(
			"Backend Supabase key is publishable/anon. Configure "
			"SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY."
		)
	raise RuntimeError(
		"SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY is missing"
	)


SUPABASE_KEY = _resolve_supabase_server_key()
ADMIN_CHAT_ID = 8730894327
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "")
YOOMONEY_WALLET = os.getenv("YOOMONEY_WALLET", "")
YOOMONEY_SECRET = os.getenv("YOOMONEY_SECRET", "")

BOT_BUILD = "3C.10.3"
WEBAPP_RUNTIME_VERSION = "3C.34.0"
WEBAPP_BASE_URL = "https://sella-chi.vercel.app/index.html"


def build_marketplace_url(**params):
	query = {
		"v": WEBAPP_RUNTIME_VERSION,
		"cb": uuid.uuid4().hex[:12],
	}
	for key, value in params.items():
		if value is not None and str(value) != "":
			query[str(key)] = str(value)
	return f"{WEBAPP_BASE_URL}?{urlencode(query)}"


WEBAPP_ENTRY_URL = build_marketplace_url()
SUPERADMIN_WEBAPP_URL = f"https://sella-chi.vercel.app/superadmin.html?v={WEBAPP_RUNTIME_VERSION}"
SUBSCRIPTION_TERMS_VERSION = "2026-07-25-v1"
SUBSCRIPTION_TERMS_TEXT = (
    "📄 Условия подписки DZ\n\n"
    "1. Подписка открывает цифровые функции панели продавца.\n"
    "2. Месячный тариф оплачивается в Telegram Stars и автоматически "
    "продлевается каждые 30 дней, пока автопродление не отключено.\n"
    "3. Годовой тариф оплачивается один раз и действует 365 дней.\n"
    "4. Автопродление можно отключить в админке. Уже оплаченный доступ "
    "останется активным до даты окончания.\n"
    "5. После окончания платного периода магазин переходит на тариф "
    "Старт. Товары сверх его лимита скрываются, но не удаляются.\n"
    "6. Вопросы по платежам и возвратам рассматривает поддержка DZ "
    "через команду /paysupport.\n"
    "7. Продавец отвечает за свои товары, описания, цены и исполнение "
    "заказов.\n\n"
    "Оплачивая тариф, пользователь подтверждает согласие с этими условиями."
)

SUBSCRIPTION_OFFERS = {
    ("basic", "monthly"): {
        "stars": 1290,
        "days": 30,
        "name": "Бизнес",
        "recurring": True,
    },
    ("basic", "yearly"): {
        "stars": 12900,
        "days": 365,
        "name": "Бизнес",
        "recurring": False,
    },
    ("pro", "monthly"): {
        "stars": 2490,
        "days": 30,
        "name": "Pro",
        "recurring": True,
    },
    ("pro", "yearly"): {
        "stars": 24900,
        "days": 365,
        "name": "Pro",
        "recurring": False,
    },
}

# Owner-only live payment smoke test. It verifies Telegram checkout and
# subscription_payments persistence without changing the seller tariff.
TEST_SUBSCRIPTION_OFFER = {
    "stars": 1,
    "days": 0,
    "name": "Бизнес · тест",
    "recurring": False,
}

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Stage 14.3: distributed singleton ownership for Telegram long polling.
BOT_RUNTIME_LEASE_NAME = "telegram-polling"
BOT_RUNTIME_LEASE_TTL_SECONDS = 60
BOT_RUNTIME_LEASE_HEARTBEAT_SECONDS = 10
BOT_RUNTIME_LEASE_SAFE_WINDOW_SECONDS = 45
BOT_RUNTIME_LEASE_RETRY_SECONDS = 5
BOT_RUNTIME_OWNER_ID = str(uuid.uuid4())

# Dedicated client for lease RPC traffic.
lease_supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

BOT_UI_SETTINGS_TABLE = "nevo_bot_ui_settings"
BOT_UI_SETTINGS_ID = "default"
BOT_UI_CACHE_TTL_SECONDS = 60
BOT_UI_EMOJI_SLOTS = (
	("brand", "Фирменный знак DZ"),
	("open", "Открыть DZ"),
	("orders", "Заказы"),
	("store", "Магазин"),
	("admin", "Управление магазином"),
	("link", "Ссылка на магазин"),
	("support", "Поддержка"),
	("assembly", "В сборку"),
	("shipping", "Отправлен"),
	("pickup", "Готов к выдаче"),
	("done", "Выполнен"),
	("cancel", "Отменить"),
)
_BOT_UI_CACHE = {"loaded_at": 0.0, "emoji_ids": {}}
_BOT_UI_MISSING_TABLE_LOGGED = False
CONTACT_RELAY_MAX_MESSAGES = 5
CONTACT_RELAY_WINDOW_SECONDS = 5 * 60
CONTACT_RELAY_MAX_BUCKETS = 5_000
_CONTACT_RELAY_BUCKETS = OrderedDict()


def _contact_relay_rate_limited(buyer_id):
	"""Bound bot-mediated buyer messages without storing identities durably."""
	key = str(buyer_id or "").strip()
	if not key:
		return True
	now = time.monotonic()
	bucket = [
		stamp
		for stamp in _CONTACT_RELAY_BUCKETS.get(key, ())
		if now - stamp < CONTACT_RELAY_WINDOW_SECONDS
	]
	_CONTACT_RELAY_BUCKETS[key] = bucket
	_CONTACT_RELAY_BUCKETS.move_to_end(key)
	while len(_CONTACT_RELAY_BUCKETS) > CONTACT_RELAY_MAX_BUCKETS:
		_CONTACT_RELAY_BUCKETS.popitem(last=False)
	if len(bucket) >= CONTACT_RELAY_MAX_MESSAGES:
		return True
	bucket.append(now)
	return False


def _bot_ui_env_emoji_ids():
	return {
		key: value
		for key, _label in BOT_UI_EMOJI_SLOTS
		if (value := os.getenv(f"NEVO_EMOJI_{key.upper()}", "").strip())
	}


def get_bot_emoji_ids(force=False):
	"""Load persistent custom emoji IDs with a short in-process cache."""
	global _BOT_UI_MISSING_TABLE_LOGGED
	now = time.monotonic()
	if (
		not force
		and _BOT_UI_CACHE["loaded_at"]
		and now - _BOT_UI_CACHE["loaded_at"] < BOT_UI_CACHE_TTL_SECONDS
	):
		return dict(_BOT_UI_CACHE["emoji_ids"])

	emoji_ids = _bot_ui_env_emoji_ids()
	try:
		response = (
			supabase.table(BOT_UI_SETTINGS_TABLE)
			.select("emoji_ids")
			.eq("id", BOT_UI_SETTINGS_ID)
			.limit(1)
			.execute()
		)
		if response.data:
			stored = response.data[0].get("emoji_ids") or {}
			if isinstance(stored, dict):
				emoji_ids.update({
					str(key): str(value)
					for key, value in stored.items()
					if str(value or "").strip()
				})
		_BOT_UI_MISSING_TABLE_LOGGED = False
	except Exception as error:
		if not _BOT_UI_MISSING_TABLE_LOGGED:
			print(f"[bot_ui] settings unavailable: {error}", flush=True)
			_BOT_UI_MISSING_TABLE_LOGGED = True

	_BOT_UI_CACHE["loaded_at"] = now
	_BOT_UI_CACHE["emoji_ids"] = emoji_ids
	return dict(emoji_ids)


def save_bot_emoji_ids(emoji_ids, updated_by):
	clean = {
		key: str(emoji_ids.get(key) or "").strip()
		for key, _label in BOT_UI_EMOJI_SLOTS
		if str(emoji_ids.get(key) or "").strip()
	}
	supabase.table(BOT_UI_SETTINGS_TABLE).upsert(
		{
			"id": BOT_UI_SETTINGS_ID,
			"emoji_ids": clean,
			"updated_by": str(updated_by),
			"updated_at": datetime.now(timezone.utc).isoformat(),
		},
		on_conflict="id",
	).execute()
	_BOT_UI_CACHE["loaded_at"] = 0.0
	_BOT_UI_CACHE["emoji_ids"] = {}
	return get_bot_emoji_ids(force=True)


def _infer_button_appearance(text):
	value = str(text or "").strip().lower()
	if "отмен" in value or "удал" in value:
		return "cancel", "danger"
	if "выполн" in value or "готово" in value:
		return "done", "success"
	if "отправ" in value or "достав" in value:
		return "shipping", "primary"
	if "готов к выдаче" in value or "самовывоз" in value:
		return "pickup", "primary"
	if "в сбор" in value or "принять заказ" in value:
		return "assembly", "primary"
	if "поддерж" in value or "написать" in value or "ответить" in value:
		return "support", None
	if "оплат" in value or "тариф" in value or "подпис" in value or "услов" in value:
		return "brand", "primary"
	if "ссылка" in value or "поделиться" in value:
		return "link", None
	if "супер админ" in value or "управлен" in value or "админк" in value:
		return "admin", "primary"
	if "магазин" in value or "продавц" in value:
		return "store", None
	if "заказ" in value or "покупк" in value:
		return "orders", None
	if "nevo" in value or "открыть" in value:
		return "open", "primary"
	return None, None


def nevo_button(*, text, emoji_key=None, style=None, **kwargs):
	"""Build an inline button with persistent custom emoji and semantic color."""
	inferred_emoji, inferred_style = _infer_button_appearance(text)
	emoji_key = emoji_key or inferred_emoji
	style = style or inferred_style
	payload = {"text": text, **kwargs}
	custom_emoji_id = get_bot_emoji_ids().get(str(emoji_key or ""))
	if custom_emoji_id:
		payload["icon_custom_emoji_id"] = custom_emoji_id
	if style:
		payload["style"] = style
	return TelegramInlineKeyboardButton(**payload)


def _extract_custom_emoji_id(message):
	for entity in list(message.entities or []) + list(message.caption_entities or []):
		entity_type = getattr(entity.type, "value", entity.type)
		if entity_type == "custom_emoji" and entity.custom_emoji_id:
			return str(entity.custom_emoji_id)
	return ""


async def remove_legacy_reply_keyboard(message):
	"""Silently retire the old persistent reply keyboard for existing users."""
	try:
		marker = await message.answer("\u2063", reply_markup=ReplyKeyboardRemove())
		await marker.delete()
	except Exception as error:
		print(f"[bot_ui] legacy keyboard cleanup skipped: {error}", flush=True)


NOTIFICATION_PREFERENCES_TABLE = "buyer_notification_preferences"


def buyer_notifications_enabled(telegram_id) -> bool:
    """Honor explicit buyer opt-out; fail open if a legacy database lacks the table."""
    subject = str(telegram_id or "").strip()
    if not subject:
        return False
    try:
        response = (
            supabase.table(NOTIFICATION_PREFERENCES_TABLE)
            .select("order_updates_enabled")
            .eq("telegram_id", subject)
            .limit(1)
            .execute()
        )
        if not response.data:
            return True
        return response.data[0].get("order_updates_enabled") is not False
    except Exception as error:
        print(f"[notifications] preference lookup failed for {subject}: {error}")
        return True


def set_buyer_notifications_enabled(telegram_id, enabled: bool) -> None:
    subject = str(telegram_id or "").strip()
    if not subject:
        return
    try:
        supabase.table(NOTIFICATION_PREFERENCES_TABLE).upsert(
            {
                "telegram_id": subject,
                "order_updates_enabled": enabled is True,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="telegram_id",
        ).execute()
    except Exception as error:
        print(f"[notifications] preference update failed for {subject}: {error}")

_AUDIT_SENSITIVE_KEY_RE = re.compile(
	r"(?:phone|address|token|secret|password|init[_-]?data|email|charge[_-]?id|"
	r"payment[_-]?id|provider[_-]?id|authorization|cookie)",
	re.IGNORECASE,
)


def _sanitize_audit_metadata(value, depth=0):
	if depth > 3:
		return None
	if value is None or isinstance(value, (bool, int)):
		return value
	if isinstance(value, float):
		return round(value, 4)
	if isinstance(value, str):
		return re.sub(r"[\x00-\x1f\x7f]+", " ", value).strip()[:240]
	if isinstance(value, (list, tuple)):
		return [_sanitize_audit_metadata(item, depth + 1) for item in list(value)[:20]]
	if isinstance(value, dict):
		result = {}
		for raw_key, raw_value in list(value.items())[:30]:
			key = re.sub(r"[^a-zA-Z0-9._-]+", "_", str(raw_key or ""))[:80]
			if not key or _AUDIT_SENSITIVE_KEY_RE.search(key):
				continue
			result[key] = _sanitize_audit_metadata(raw_value, depth + 1)
		return result
	return str(value)[:240]


def record_bot_audit_event(
	*,
	actor_telegram_id,
	actor_role,
	action,
	entity_type,
	entity_id=None,
	seller_id=None,
	outcome="success",
	request_id=None,
	metadata=None,
):
	try:
		response = supabase.rpc(
			"nevo_append_audit_log",
			{
				"p_actor_telegram_id": str(actor_telegram_id or "system"),
				"p_actor_role": str(actor_role or "system"),
				"p_seller_id": str(seller_id) if seller_id is not None else None,
				"p_action": str(action),
				"p_entity_type": str(entity_type),
				"p_entity_id": str(entity_id) if entity_id is not None else None,
				"p_outcome": str(outcome),
				"p_request_id": str(request_id or uuid.uuid4().hex),
				"p_ip_hash": None,
				"p_metadata": _sanitize_audit_metadata(metadata or {}),
			},
		).execute()
		return getattr(response, "data", response)
	except Exception as error:
		print(f"[bot_audit] write failed action={action}: {error}", flush=True)
		return None


PRODUCT_LIMITS = {
    "free": 5,
    "basic": 30,
    "pro": 999999,
    "vip": 999999,
}


def parse_subscription_payload(payload):
    parts = str(payload or "").split("_")
    if len(parts) >= 4 and parts[0] == "sub":
        _, plan, billing_period, telegram_id = parts[:4]
    elif len(parts) >= 3 and parts[0] == "sub":
        _, plan, telegram_id = parts[:3]
        billing_period = "monthly"
    else:
        return None

    marker = parts[4] if len(parts) >= 5 else ""
    is_test = marker == "test1"

    if is_test:
        if plan != "basic" or billing_period != "monthly":
            return None
        offer = TEST_SUBSCRIPTION_OFFER
    else:
        offer = SUBSCRIPTION_OFFERS.get((plan, billing_period))

    if not offer:
        return None

    return {
        "plan": plan,
        "billing_period": billing_period,
        "telegram_id": str(telegram_id),
        "offer": offer,
        "test_mode": is_test,
    }


def payment_field(payment, name, default=None):
    value = getattr(payment, name, None)
    if value is not None:
        return value
    extra = getattr(payment, "model_extra", None) or {}
    return extra.get(name, default)


def parse_utc_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _rpc_json_payload(response):
	data = getattr(response, "data", response)
	if isinstance(data, list):
		return data[0] if data and isinstance(data[0], dict) else {}
	return data if isinstance(data, dict) else {}


def _order_transition_error_code(error):
	raw = str(error or "")
	marker = "NEVO_ERROR:"
	token = raw.split(marker, 1)[1].split("\n", 1)[0] if marker in raw else ""
	return token.split(":", 1)[0]


def _order_status_kind(status_value):
	value = str(status_value or "").strip().lower()
	if "cancel" in value or "отмен" in value:
		return "cancelled"
	if "done" in value or "completed" in value or "выполн" in value:
		return "done"
	if "ready" in value or "готов" in value:
		return "ready"
	if "shipped" in value or "отправ" in value:
		return "shipped"
	if (
		"assembly" in value
		or "accepted" in value
		or "сбор" in value
		or "принят" in value
	):
		return "assembly"
	if value in {"", "pending", "new", "новый"} or "нов" in value:
		return "pending"
	return "unknown"


def _order_status_reply_markup(order_id, seller_id, delivery_method, status_value):
	admin_url = build_marketplace_url(page="seller", seller_view="orders")
	open_admin_row = [
		nevo_button(
			text="Открыть заказы",
			web_app=WebAppInfo(url=admin_url),
		)
	]
	cancel_row = [
		nevo_button(
			text="Отменить",
			emoji_key="cancel",
			style="danger",
			callback_data=f"order_status_{order_id}_cancelled",
		)
	]
	kind = _order_status_kind(status_value)
	if kind == "pending":
		rows = [[
			nevo_button(
				text="В сборку",
				emoji_key="assembly",
				style="primary",
				callback_data=f"order_status_{order_id}_assembly",
			)
		], cancel_row, open_admin_row]
	elif kind == "assembly":
		next_button = (
			nevo_button(
				text="Готов к выдаче",
				emoji_key="pickup",
				style="primary",
				callback_data=f"order_status_{order_id}_ready",
			)
			if delivery_method == "pickup"
			else nevo_button(
				text="Отправлен",
				emoji_key="shipping",
				style="primary",
				callback_data=f"order_status_{order_id}_shipped",
			)
		)
		rows = [[next_button], cancel_row, open_admin_row]
	elif kind in {"ready", "shipped"}:
		rows = [[
			nevo_button(
				text="Выполнен",
				emoji_key="done",
				style="success",
				callback_data=f"order_status_{order_id}_done",
			)
		], cancel_row, open_admin_row]
	else:
		rows = [open_admin_row]
	return InlineKeyboardMarkup(inline_keyboard=rows)


def subscription_table_ready():
    try:
        supabase.table("subscription_payments").select("id").limit(1).execute()
        return True
    except Exception as error:
        print(f"Subscription migration unavailable: {error}", flush=True)
        return False


def recurring_is_enabled(seller_id):
    try:
        result = (
            supabase.table("subscription_payments")
            .select("auto_renew_enabled")
            .eq("seller_id", seller_id)
            .eq("is_recurring", True)
            .eq("status", "applied")
            .order("paid_at", desc=True)
            .limit(1)
            .execute()
        )
        return bool(
            result.data
            and result.data[0].get("auto_renew_enabled") is True
        )
    except Exception:
        return False


def get_active_recurring_subscription(seller_id):
    try:
        result = (
            supabase.table("subscription_payments")
            .select(
                "plan,auto_renew_enabled,subscription_expiration_date,"
                "applied_expires_at"
            )
            .eq("seller_id", seller_id)
            .eq("is_recurring", True)
            .eq("status", "applied")
            .order("paid_at", desc=True)
            .limit(1)
            .execute()
        )
        if not result.data:
            return None
        recurring = result.data[0]
        expiry = parse_utc_datetime(
            recurring.get("subscription_expiration_date")
            or recurring.get("applied_expires_at")
        )
        if (
            recurring.get("auto_renew_enabled") is True
            and expiry
            and expiry > datetime.now(timezone.utc)
        ):
            return recurring
        return None
    except Exception as error:
        print(f"Recurring subscription lookup error: {error}", flush=True)
        return None


async def create_recurring_invoice_link(user_id, plan, billing_period):
    offer = SUBSCRIPTION_OFFERS.get((plan, billing_period))
    if not offer:
        raise ValueError("Unknown subscription offer")

    payload = f"sub_{plan}_{billing_period}_{user_id}_t1"
    request_data = {
        "title": f"DZ {offer['name']} — {'месяц' if billing_period == 'monthly' else 'год'}",
        "description": (
            f"Подписка DZ {offer['name']} "
            f"на {offer['days']} дней"
        ),
        "payload": payload,
        "provider_token": "",
        "currency": "XTR",
        "prices": [{
            "label": (
                f"DZ {offer['name']} / "
                f"{'месяц' if billing_period == 'monthly' else 'год'}"
            ),
            "amount": offer["stars"],
        }],
    }

    if offer.get("recurring"):
        request_data["subscription_period"] = 2592000

    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            f"https://api.telegram.org/bot{TOKEN}/createInvoiceLink",
            json=request_data,
        ) as response:
            result = await response.json(content_type=None)

    if not result.get("ok") or not result.get("result"):
        raise RuntimeError(
            result.get("description") or "Telegram did not create invoice"
        )

    return result["result"]


def hide_products_over_limit(seller_id, limit=5):
    """Keeps data intact and hides only published products above the Free limit."""
    try:
        result = (
            supabase.table("products")
            .select("id,extra_fields,created_at")
            .eq("seller_id", seller_id)
            .order("created_at", desc=True)
            .execute()
        )
        published_seen = 0
        hidden_count = 0
        for product in result.data or []:
            extra = product.get("extra_fields")
            if not isinstance(extra, dict):
                extra = {}
            if extra.get("is_published") is False:
                continue

            published_seen += 1
            if published_seen <= limit:
                continue

            extra = {**extra, "is_published": False}
            (
                supabase.table("products")
                .update({"extra_fields": extra})
                .eq("id", product["id"])
                .eq("seller_id", seller_id)
                .execute()
            )
            hidden_count += 1
        return hidden_count
    except Exception as error:
        print(f"Product downgrade hide error: {error}", flush=True)
        return 0

def _seller_priority(seller):
	status = str(seller.get("status") or "").strip().lower()
	active = seller.get("active") is True
	status_rank = {
		"active": 4,
		"pending": 3,
		"rejected": 1,
		"blocked": 0,
	}.get(status, 2 if active else 1)
	completeness = sum(
		1
		for key in ("shop_name", "slug", "phone", "description")
		if str(seller.get(key) or "").strip()
	)
	return (
		status_rank,
		1 if active else 0,
		completeness,
		str(seller.get("created_at") or ""),
		str(seller.get("id") or ""),
	)

def pick_canonical_seller(rows):
	rows = [row for row in (rows or []) if isinstance(row, dict)]
	return max(rows, key=_seller_priority) if rows else None

def get_canonical_seller(telegram_id, fields="*"):
	result = (
		supabase.table("sellers")
		.select(fields)
		.eq("telegram_id", str(telegram_id))
		.execute()
	)
	return pick_canonical_seller(result.data or []), result.data or []

# ===== СОСТОЯНИЯ =====
class SellerRegistration(StatesGroup):
	waiting_shop_name = State()
	waiting_description = State()
	waiting_phone = State()

class ContactSeller(StatesGroup):
	waiting_message = State()
	waiting_reply_message = State()

class SupportState(StatesGroup):
	waiting_message = State()
	waiting_reply = State()

class EmojiSetupState(StatesGroup):
	waiting_custom_emoji = State()

# ===== МЕНЮ =====
def get_main_menu():
	return InlineKeyboardMarkup(inline_keyboard=[
		[nevo_button(
			text="Открыть DZ",
			emoji_key="open",
			style="primary",
			web_app=WebAppInfo(url=build_marketplace_url()),
		)],
		[nevo_button(
			text="Мои заказы",
			emoji_key="orders",
			web_app=WebAppInfo(url=build_marketplace_url(page="orders")),
		)],
		[nevo_button(
			text="Стать продавцом",
			emoji_key="store",
			callback_data="menu_become_seller",
		)],
		[nevo_button(
			text="Поддержка",
			emoji_key="support",
			callback_data="menu_support",
		)],
	])


def get_owner_menu(seller_id=None):
	admin_url = (
		f"https://sella-chi.vercel.app/admin.html?seller_id={seller_id}"
		if seller_id
		else "https://sella-chi.vercel.app/admin.html"
	)
	return InlineKeyboardMarkup(inline_keyboard=[
		[nevo_button(
			text="Открыть DZ",
			emoji_key="open",
			style="primary",
			web_app=WebAppInfo(url=build_marketplace_url()),
		)],
		[nevo_button(
			text="Управление магазином",
			emoji_key="admin",
			style="primary",
			web_app=WebAppInfo(url=admin_url),
		)],
		[nevo_button(
			text="Суперадмин",
			emoji_key="admin",
			web_app=WebAppInfo(url=SUPERADMIN_WEBAPP_URL),
		)],
		[nevo_button(
			text="Настроить эмодзи",
			emoji_key="brand",
			callback_data="emoji_setup_start",
		)],
	])


def get_seller_menu(seller_id=None, is_admin=False):
	if is_admin:
		return get_owner_menu(seller_id=seller_id)
	admin_url = (
		f"https://sella-chi.vercel.app/admin.html?seller_id={seller_id}"
		if seller_id
		else "https://sella-chi.vercel.app/admin.html"
	)
	orders_url = f"{admin_url}&tab=orders" if "?" in admin_url else f"{admin_url}?tab=orders"
	return InlineKeyboardMarkup(inline_keyboard=[
		[nevo_button(
			text="Открыть DZ",
			emoji_key="open",
			style="primary",
			web_app=WebAppInfo(url=build_marketplace_url()),
		)],
		[nevo_button(
			text="Управление магазином",
			emoji_key="admin",
			style="primary",
			web_app=WebAppInfo(url=admin_url),
		)],
		[nevo_button(
			text="Заказы магазина",
			emoji_key="orders",
			web_app=WebAppInfo(url=orders_url),
		)],
		[nevo_button(
			text="Ссылка на магазин",
			emoji_key="link",
			callback_data="menu_shop_link",
		)],
		[nevo_button(
			text="Поддержка",
			emoji_key="support",
			callback_data="menu_support",
		)],
	])


async def send_subscription_menu(message: Message):
	seller, seller_rows = get_canonical_seller(message.from_user.id)

	if not seller:
		await message.answer(
			"Вы не зарегистрированы как продавец.",
			reply_markup=get_main_menu()
		)
		return

	plan = str(seller.get("plan") or "free").lower()
	expires = seller.get("plan_expires_at")

	if plan == "free":
		status_text = "🆓 Старт"
		limits_text = (
			"• До 5 товаров\n"
			"• Базовая витрина\n"
			"• Корзина и заказы\n"
			"• Чат с клиентом"
		)
	elif plan == "basic":
		status_text = "📦 Бизнес"
		limits_text = (
			"• До 30 товаров\n"
			"• Заказы и аналитика\n"
			"• Публичная ссылка магазина\n"
			"• Уведомления покупателям"
		)
	elif plan == "pro":
		status_text = "🚀 Pro"
		limits_text = (
			"• Безлимит товаров\n"
			"• Всё из тарифа Бизнес\n"
			"• ИИ-описание товаров\n"
			"• Максимальные лимиты магазина"
		)
	elif plan == "vip":
		status_text = "👑 VIP"
		limits_text = (
			"• Настройка под ключ\n"
			"• Персональное сопровождение\n"
			"• Всё включено"
		)
	else:
		status_text = "🆓 Старт"
		limits_text = "• До 5 товаров"

	expires_text = (
		f"\n📅 Действует до: {str(expires)[:10]}"
		if expires
		else ""
	)

	await message.answer(
		f"💎 Ваша подписка\n\n"
		f"Магазин: {seller.get('shop_name') or 'Мой магазин'}\n"
		f"Тариф: {status_text}\n"
		f"{limits_text}"
		f"{expires_text}\n\n"
		f"Выберите тариф для оплаты:",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(
				text="Бизнес — 1290 ⭐ / 30 дней · автопродление",
				callback_data="subscribe_basic_monthly"
			)],
			[nevo_button(
				text="Бизнес — 12900 ⭐ / год",
				callback_data="subscribe_basic_yearly"
			)],
			[nevo_button(
				text="Pro — 2490 ⭐ / 30 дней · автопродление",
				callback_data="subscribe_pro_monthly"
			)],
			[nevo_button(
				text="Pro — 24900 ⭐ / год",
				callback_data="subscribe_pro_yearly"
			)],
		])
	)

# ===== СТАРТ =====

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
	await state.clear()
	await remove_legacy_reply_keyboard(message)

	if message.text and 'terms' in message.text:
		await message.answer(SUBSCRIPTION_TERMS_TEXT)
		return

	if message.text and 'subscription' in message.text:
		await send_subscription_menu(message)
		return

	if message.text and 'contact_' in message.text:
		seller_telegram_id = message.text.split("contact_", 1)[1].strip()
		if not re.fullmatch(r"[1-9][0-9]{4,19}", seller_telegram_id):
			await message.answer("❌ Продавец не найден или временно недоступен.")
			return
		seller, _seller_rows = get_canonical_seller(
			seller_telegram_id,
			fields="telegram_id,shop_name,status,active,created_at",
		)
		if (
			not seller
			or seller.get("active") is not True
			or str(seller.get("status") or "").strip().lower() != "active"
		):
			await message.answer("❌ Продавец не найден или временно недоступен.")
			return
		shop_name = str(seller.get("shop_name") or "Продавец").strip()[:100]
		await message.answer(
			f"💬 Написать продавцу {shop_name}\n\n"
			f"Напишите ваше сообщение — мы передадим его продавцу:",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[nevo_button(
					text=f"Написать {shop_name}",
					callback_data=f"msg_seller_{seller_telegram_id}"
				)],
			])
		)
		return

	if message.text and 'shop_' in message.text:
		slug = message.text.split("shop_", 1)[1].strip().lower()
		if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", slug):
			await message.answer("Магазин не найден или временно недоступен.", reply_markup=get_main_menu())
			return
		result = (
			supabase.table("sellers")
			.select("id,shop_name,description,slug,active,status")
			.eq("slug", slug)
			.eq("active", True)
			.eq("status", "active")
			.limit(1)
			.execute()
		)
		seller = result.data[0] if result.data else None
		if not seller:
			await message.answer("Магазин не найден или временно недоступен.", reply_markup=get_main_menu())
			return
		shop_url = build_marketplace_url(shop=slug)
		shop_name = str(seller.get("shop_name") or "Магазин").strip()[:100]
		shop_desc = str(seller.get("description") or "").strip()[:1000]
		await message.answer(
			f"🛍 {shop_name}\n\n"
			f"{shop_desc}\n\n"
			f"Нажмите кнопку чтобы открыть магазин 👇",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[nevo_button(text=f"Открыть {shop_name}", web_app=WebAppInfo(url=shop_url))],
			])
		)
		return

	if message.text and 'product_' in message.text:
		try:
			product_id = message.text.split("product_", 1)[1].strip()
			if not re.fullmatch(r"[1-9][0-9]{0,19}", product_id):
				await message.answer("Товар не найден или временно недоступен.", reply_markup=get_main_menu())
				return
			result = (
				supabase.table("products")
				.select("id,name,price,brand,seller_id,extra_fields")
				.eq("id", product_id)
				.limit(1)
				.execute()
			)
			product = result.data[0] if result.data else None
			extra_fields = product.get("extra_fields") if product else None
			if not isinstance(extra_fields, dict):
				extra_fields = {}
			seller_id = product.get("seller_id") if product else None
			seller_result = (
				supabase.table("sellers")
				.select("id")
				.eq("id", seller_id)
				.eq("active", True)
				.eq("status", "active")
				.limit(1)
				.execute()
			) if seller_id is not None else None
			if (
				product
				and extra_fields.get("is_published") is not False
				and seller_result
				and seller_result.data
			):
				product_url = build_marketplace_url(product=product_id)
				name = product.get('name', 'Товар')
				price = product.get('price', 0)
				brand = product.get('brand', '')
				title = f"{brand} {name}".strip() if brand else name
				await message.answer(
					f"🛍 {title}\n\n"
					f"💰 {int(price):,} ₽\n\n"
					f"Нажмите кнопку чтобы открыть товар 👇",
					reply_markup=InlineKeyboardMarkup(inline_keyboard=[
						[nevo_button(text=f"Открыть в DZ", web_app=WebAppInfo(url=product_url))],
					])
				)
			else:
				await message.answer(
					"Товар не найден или временно недоступен.",
					reply_markup=get_main_menu()
				)
		except Exception as e:
			await message.answer("Ошибка открытия товара.", reply_markup=get_main_menu())
		return

	seller, seller_rows = get_canonical_seller(message.from_user.id)
	if seller:
		if seller["status"] == "active":
			await message.answer(
				"DZ для продавца\n\n"
				f"{seller['shop_name']}\n"
				"Магазин активен. Управляйте товарами, заказами и витриной в одном месте.",
				reply_markup=get_seller_menu(seller_id=seller['id'], is_admin=(message.from_user.id == ADMIN_CHAT_ID))
			)
		elif seller["status"] == "pending":
			await message.answer(
				"⏳ Ваша заявка на рассмотрении.\n\n"
				"Мы проверим данные и активируем магазин в течение 24 часов.",
				reply_markup=get_main_menu()
			)
		else:
			await message.answer(
				"❌ Ваш аккаунт заблокирован.\n"
				"Свяжитесь с поддержкой.",
				reply_markup=get_main_menu()
			)
	else:
		await message.answer(
			"DZ\n\n"
			"Покупки и магазины внутри Telegram.\n\n"
			"Находите товары, оформляйте заказы и следите за их статусом в одном приложении.",
			reply_markup=get_main_menu()
		)
@dp.callback_query(F.data == "menu_become_seller")
async def menu_become_seller(callback: CallbackQuery, state: FSMContext):
	await callback.answer()
	seller, _seller_rows = get_canonical_seller(callback.from_user.id)
	if seller:
		status = str(seller.get("status") or "").lower()
		if status == "rejected":
			await state.update_data(existing_seller_id=seller.get("id"))
		elif status == "pending":
			await callback.message.answer(
				"Ваша заявка уже на рассмотрении. Мы сообщим, когда магазин будет активирован."
			)
			return
		else:
			await callback.message.answer(
				"Ваш магазин уже создан.",
				reply_markup=get_seller_menu(
					seller_id=seller.get("id"),
					is_admin=callback.from_user.id == ADMIN_CHAT_ID,
				),
			)
			return
	await callback.message.answer(
		"Создание магазина в DZ\n\nВведите название магазина."
	)
	await state.set_state(SellerRegistration.waiting_shop_name)


@dp.callback_query(F.data == "menu_support")
async def menu_support(callback: CallbackQuery, state: FSMContext):
	await callback.answer()
	await state.clear()
	await state.update_data(support_kind="general")
	await callback.message.answer(
		"Поддержка DZ\n\nОпишите вопрос одним сообщением. Мы ответим в этом чате.",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[[nevo_button(
			text="Отменить",
			emoji_key="cancel",
			style="danger",
			callback_data="support_cancel",
		)]])
	)
	await state.set_state(SupportState.waiting_message)


@dp.callback_query(F.data == "menu_shop_link")
async def menu_shop_link(callback: CallbackQuery):
	await callback.answer()
	seller, _seller_rows = get_canonical_seller(callback.from_user.id)
	if not seller:
		await callback.message.answer("Магазин не найден.")
		return
	slug = str(seller.get("slug") or "").strip()
	if not slug:
		await callback.message.answer("Публичная ссылка магазина ещё не создана.")
		return
	tg_url = f"https://t.me/nevo_app_bot/nevo?startapp=shop_{slug}"
	await callback.message.answer(
		f"Ссылка на магазин\n\n{tg_url}\n\nЕё можно отправлять покупателям и размещать в каналах.",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[[nevo_button(
			text="Открыть магазин",
			emoji_key="store",
			style="primary",
			web_app=WebAppInfo(url=build_marketplace_url(shop=slug)),
		)]])
	)


async def _start_emoji_setup(target_message, actor_id, state):
	if actor_id != ADMIN_CHAT_ID:
		return False
	await state.clear()
	await state.update_data(emoji_index=0, emoji_ids={})
	key, label = BOT_UI_EMOJI_SLOTS[0]
	await target_message.answer(
		"Настройка анимированных эмодзи DZ\n\n"
		f"1/{len(BOT_UI_EMOJI_SLOTS)} · {label}\n\n"
		"Отправьте один Telegram Custom Emoji отдельным сообщением.\n"
		"Для выхода: /emoji_cancel"
	)
	await state.set_state(EmojiSetupState.waiting_custom_emoji)
	return True


@dp.message(Command("emoji_setup"))
async def emoji_setup_command(message: Message, state: FSMContext):
	await _start_emoji_setup(message, message.from_user.id, state)


@dp.callback_query(F.data == "emoji_setup_start")
async def emoji_setup_callback(callback: CallbackQuery, state: FSMContext):
	if callback.from_user.id != ADMIN_CHAT_ID:
		await callback.answer("Нет доступа", show_alert=True)
		return
	await callback.answer()
	await _start_emoji_setup(callback.message, callback.from_user.id, state)


@dp.message(Command("emoji_cancel"))
async def emoji_setup_cancel_command(message: Message, state: FSMContext):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	await state.clear()
	await message.answer("Настройка эмодзи отменена.")


@dp.message(EmojiSetupState.waiting_custom_emoji)
async def emoji_setup_receive(message: Message, state: FSMContext):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	custom_emoji_id = _extract_custom_emoji_id(message)
	if not custom_emoji_id:
		await message.answer(
			"Это не Telegram Custom Emoji. Отправьте один анимированный эмодзи из Premium-набора."
		)
		return
	data = await state.get_data()
	index = int(data.get("emoji_index") or 0)
	emoji_ids = dict(data.get("emoji_ids") or {})
	if index >= len(BOT_UI_EMOJI_SLOTS):
		await state.clear()
		return
	key, label = BOT_UI_EMOJI_SLOTS[index]
	emoji_ids[key] = custom_emoji_id
	index += 1
	if index < len(BOT_UI_EMOJI_SLOTS):
		next_key, next_label = BOT_UI_EMOJI_SLOTS[index]
		await state.update_data(emoji_index=index, emoji_ids=emoji_ids)
		await message.answer(
			f"Сохранено: {label}\n\n"
			f"{index + 1}/{len(BOT_UI_EMOJI_SLOTS)} · {next_label}\n"
			"Отправьте следующий анимированный эмодзи."
		)
		return
	try:
		saved = save_bot_emoji_ids(emoji_ids, message.from_user.id)
		record_bot_audit_event(
			actor_telegram_id=message.from_user.id,
			actor_role="superadmin",
			action="bot.ui.custom_emoji.updated",
			entity_type="bot_ui_settings",
			entity_id=BOT_UI_SETTINGS_ID,
			metadata={"slots": sorted(saved.keys()), "count": len(saved)},
		)
	except Exception as error:
		print(f"[bot_ui] emoji save failed: {error}", flush=True)
		await message.answer(
			"Не удалось сохранить эмодзи. Сначала примените SQL Stage 13.14.1 и повторите /emoji_setup."
		)
		await state.clear()
		return
	await state.clear()
	try:
		await message.answer(
			"Анимированные эмодзи сохранены. Ниже — живой предпросмотр.",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[nevo_button(text="Открыть DZ", emoji_key="open", style="primary", web_app=WebAppInfo(url=build_marketplace_url()))],
				[nevo_button(text="В сборку", emoji_key="assembly", style="primary", callback_data="emoji_preview")],
				[nevo_button(text="Отправлен", emoji_key="shipping", style="primary", callback_data="emoji_preview")],
				[nevo_button(text="Выполнен", emoji_key="done", style="success", callback_data="emoji_preview")],
				[nevo_button(text="Отменить", emoji_key="cancel", style="danger", callback_data="emoji_preview")],
			]),
		)
	except Exception as error:
		print(f"[bot_ui] custom emoji preview failed: {error}", flush=True)
		await message.answer(
			"ID сохранены, но Telegram не разрешил показать Custom Emoji. Проверьте Telegram Premium у владельца бота."
		)


@dp.callback_query(F.data == "emoji_preview")
async def emoji_preview_noop(callback: CallbackQuery):
	await callback.answer("Предпросмотр")


@dp.message(F.write_access_allowed)
async def write_access_allowed(message: Message):
	"""Confirm Telegram write access without treating client data as authorization."""
	user_id = message.from_user.id if message.from_user else message.chat.id
	write_access = message.write_access_allowed
	set_buyer_notifications_enabled(user_id, True)
	record_bot_audit_event(
		actor_telegram_id=user_id,
		actor_role="buyer",
		action="telegram.write_access_allowed",
		entity_type="telegram_permission",
		entity_id=user_id,
		metadata={
			"from_request": bool(getattr(write_access, "from_request", False)),
			"from_attachment_menu": bool(getattr(write_access, "from_attachment_menu", False)),
		},
	)
	await message.answer(
		"🔔 Уведомления DZ включены.\n\n"
		"Будем писать только о заказах, сообщениях продавцов и важных событиях вашего аккаунта."
	)


# ===== РЕГИСТРАЦИЯ ПРОДАВЦА =====

@dp.message(F.text.in_({"🏪 Стать продавцом", "Стать продавцом"}))
async def become_seller(message: Message, state: FSMContext):
	seller, seller_rows = get_canonical_seller(message.from_user.id)
	if seller:
		status = str(seller.get("status") or "").lower()
		if status == "rejected":
			# Переиспользуем отклонённую запись вместо создания дубля.
			await state.update_data(existing_seller_id=seller.get("id"))
		elif status == "pending":
			await message.answer("⏳ Ваша заявка уже на рассмотрении.\n\nМы проверим данные и активируем магазин в течение 24 часов.")
			return
		else:
			await message.answer("Вы уже зарегистрированы как продавец! 😊")
			return
	await message.answer(
		"🏪 Регистрация магазина в DZ\n\n"
		"Давайте создадим ваш магазин!\n\n"
		"Введите название вашего магазина:"
	)
	await state.set_state(SellerRegistration.waiting_shop_name)

@dp.message(SellerRegistration.waiting_shop_name)
async def process_shop_name(message: Message, state: FSMContext):
	shop_name = (message.text or "").strip()
	if len(shop_name) < 3:
		await message.answer("❌ Название слишком короткое. Минимум 3 символа.\n\nПопробуйте ещё раз:")
		return
	if len(shop_name) > 50:
		await message.answer("❌ Название слишком длинное. Максимум 50 символов.\n\nПопробуйте ещё раз:")
		return
	await state.update_data(shop_name=shop_name)
	await message.answer(
		f"Отлично! Название: {shop_name}\n\n"
		"Теперь напишите короткое описание вашего магазина\n"
		"(что продаёте, для кого, чем отличаетесь):"
	)
	await state.set_state(SellerRegistration.waiting_description)

@dp.message(SellerRegistration.waiting_description)
async def process_description(message: Message, state: FSMContext):
	description = (message.text or "").strip()
	if len(description) < 10:
		await message.answer("❌ Описание слишком короткое. Минимум 10 символов.\n\nПопробуйте ещё раз:")
		return
	if len(description) > 500:
		await message.answer("❌ Описание слишком длинное. Максимум 500 символов.\n\nПопробуйте ещё раз:")
		return
	await state.update_data(description=description)
	await message.answer(
		"Хорошо! Последний шаг.\n\n"
		"Введите ваш номер телефона для связи:\n"
		"(формат: +79991234567)"
	)
	await state.set_state(SellerRegistration.waiting_phone)

@dp.message(SellerRegistration.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
	# Нормализация телефона
	raw_phone = (message.text or "").strip()
	phone = re.sub(r"[^\d+]", "", raw_phone)
	if phone.startswith("8") and len(phone) == 11:
		phone = "+7" + phone[1:]
	elif phone.startswith("7") and len(phone) == 11:
		phone = "+" + phone
	if not re.fullmatch(r"\+7\d{10}", phone):
		await message.answer(
			"❌ Неверный формат номера.\n\n"
			"Введите номер в формате: +79991234567\n"
			"или: 89991234567"
		)
		return

	data = await state.get_data()

	def transliterate(text):
		translit_map = {
			'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo',
			'ж':'zh','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m',
			'н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u',
			'ф':'f','х':'kh','ц':'ts','ч':'ch','ш':'sh','щ':'sch',
			'ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
		}
		result = ''
		for char in text.lower():
			result += translit_map.get(char, char)
		return result

	slug = transliterate(data["shop_name"])
	slug = re.sub(r'[^a-z0-9]', '-', slug)
	slug = re.sub(r'-+', '-', slug).strip('-')
	if not slug:
		slug = f"shop-{message.from_user.id}"

	# Stage 6: не делаем race-prone pre-check. База канонизирует slug и
	# атомарно добавляет suffix при конфликте через trigger + unique index.
	existing_seller_id = str(data.get("existing_seller_id") or "").strip()

	seller_data = {
		"name": message.from_user.full_name,
		"shop_name": data["shop_name"],
		"description": data["description"],
		"phone": phone,
		"telegram_id": str(message.from_user.id),
		"username": message.from_user.username or "",
		"plan": "free",
		"status": "pending",
		"slug": slug
	}

	try:
		# Повторная регистрация обновляет одну запись и не создаёт дубликат.
		if not existing_seller_id:
			existing_seller, _ = get_canonical_seller(message.from_user.id)
			if existing_seller:
				existing_seller_id = str(existing_seller.get("id") or "")

		if existing_seller_id:
			seller_data.update({"status": "pending", "active": False})
			result = (
				supabase.table("sellers")
				.update(seller_data)
				.eq("id", existing_seller_id)
				.execute()
			)
		else:
			result = supabase.table("sellers").insert(seller_data).execute()

		if not result.data:
			await message.answer("❌ Ошибка при создании магазина. Попробуйте ещё раз или обратитесь в поддержку.")
			await state.clear()
			return

		saved_seller = result.data[0]
		if not str(saved_seller.get("slug") or "").strip():
			await message.answer("❌ База не подтвердила публичную ссылку магазина. Попробуйте ещё раз.")
			await state.clear()
			return
		record_bot_audit_event(
			actor_telegram_id=message.from_user.id,
			actor_role="seller",
			seller_id=saved_seller.get("id"),
			action="seller.registration_submitted",
			entity_type="seller",
			entity_id=saved_seller.get("id"),
			metadata={"created": not bool(existing_seller_id), "slug": saved_seller.get("slug")},
		)
	except Exception as e:
		await message.answer(f"❌ Ошибка: {str(e)}\n\nПопробуйте ещё раз.")
		await state.clear()
		return

	await bot.send_message(
		ADMIN_CHAT_ID,
		f"🆕 Новая заявка продавца!\n\n"
		f"👤 Имя: {message.from_user.full_name}\n"
		f"🏪 Магазин: {data['shop_name']}\n"
		f"📝 Описание: {data['description']}\n"
		f"📞 Телефон: {phone}\n"
		f"🆔 Telegram ID: {message.from_user.id}\n\n"
		f"Для одобрения: /approve_{message.from_user.id}\n"
		f"Для отказа: /reject_{message.from_user.id}"
	)

	await message.answer(
		"✅ Заявка отправлена!\n\n"
		"Мы рассмотрим вашу заявку в течение 24 часов.\n"
		"После одобрения вы получите доступ к своей админке.",
		reply_markup=get_main_menu()
	)
	await state.clear()

# ===== ОДОБРЕНИЕ / ОТКЛОНЕНИЕ =====
@dp.message(lambda m: m.text and m.text.startswith("/activate_"))
async def activate_subscription(message: Message):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	parts = message.text.split("_")
	plan = parts[1]
	if plan not in ('basic', 'pro'):
		await message.answer("❌ Неверный тариф.")
		return
	telegram_id = parts[2]
	expires_at = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
	target = supabase.table("sellers").select("id,plan").eq("telegram_id", telegram_id).limit(1).execute()
	target_seller = target.data[0] if target.data else {}
	supabase.table("sellers").update({
		"plan": plan,
		"plan_expires_at": expires_at,
		"active": True
	}).eq("telegram_id", telegram_id).execute()
	record_bot_audit_event(
		actor_telegram_id=message.from_user.id,
		actor_role="superadmin",
		seller_id=target_seller.get("id"),
		action="subscription.plan_changed",
		entity_type="seller",
		entity_id=target_seller.get("id"),
		metadata={"from_plan": target_seller.get("plan"), "to_plan": plan, "source": "bot_command"},
	)
	await bot.send_message(
		int(telegram_id),
		f"🎉 Тариф {'Базовый' if plan == 'basic' else 'Pro'} активирован!\n\n"
		f"📅 Действует 30 дней\n"
		f"Спасибо за оплату! 🙏"
	)
	await message.answer(f"✅ Тариф {plan} активирован для {telegram_id}!")

@dp.message(lambda m: m.text and m.text.startswith("/approve_"))
async def approve_seller(message: Message):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	telegram_id = message.text.split("_")[1]
	supabase.table("sellers").update({"status": "active", "active": True}).eq("telegram_id", telegram_id).execute()
	result = supabase.table("sellers").select("*").eq("telegram_id", telegram_id).execute()
	seller_for_audit = result.data[0] if result.data else {}
	record_bot_audit_event(
		actor_telegram_id=message.from_user.id,
		actor_role="superadmin",
		seller_id=seller_for_audit.get("id"),
		action="seller.approve",
		entity_type="seller",
		entity_id=seller_for_audit.get("id"),
		metadata={"source": "bot_command"},
	)
	seller = result.data[0] if result.data else None
	shop_url = f"https://t.me/nevo_app_bot/nevo?startapp=shop_{seller['slug']}" if seller and seller.get('slug') else "https://t.me/nevo_app_bot/nevo"
	await bot.send_message(
		int(telegram_id),
		f"🎉 Ваш магазин одобрен!\n\n"
		f"Теперь вы можете добавлять товары через кнопку Моя админка.\n\n"
		f"🔗 Ссылка на ваш магазин:\n{shop_url}\n\n"
		f"Поделитесь этой ссылкой с покупателями!\n"
		f"Нажмите /start чтобы начать."
	)
	await message.answer(f"✅ Продавец {telegram_id} одобрен!")

@dp.message(lambda m: m.text and m.text.startswith("/reject_"))
async def reject_seller(message: Message):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	telegram_id = message.text.split("_")[1]
	target = supabase.table("sellers").select("id").eq("telegram_id", telegram_id).limit(1).execute()
	target_seller_id = target.data[0].get("id") if target.data else None
	supabase.table("sellers").delete().eq("telegram_id", telegram_id).execute()
	record_bot_audit_event(
		actor_telegram_id=message.from_user.id,
		actor_role="superadmin",
		seller_id=target_seller_id,
		action="seller.reject_delete",
		entity_type="seller",
		entity_id=target_seller_id,
		metadata={"source": "bot_command"},
	)
	await bot.send_message(
		int(telegram_id),
		"❌ К сожалению, ваша заявка отклонена.\n"
		"Свяжитесь с поддержкой для уточнения причин."
	)
	await message.answer(f"❌ Продавец {telegram_id} отклонён!")

# ===== ПОДПИСКА =====
@dp.message(Command("terms"))
async def subscription_terms_command(message: Message):
	await message.answer(SUBSCRIPTION_TERMS_TEXT)


@dp.message(Command("paysupport"))
async def payment_support_command(message: Message, state: FSMContext):
	await state.clear()
	await state.update_data(support_kind="payment")
	await message.answer(
		"💳 Поддержка по платежам DZ\n\n"
		"Опишите платёж: тариф, дату, сумму Stars и что произошло. "
		"Не отправляйте данные банковской карты.",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(text="Отменить", callback_data="support_cancel")]
		]),
	)
	await state.set_state(SupportState.waiting_message)


@dp.message(F.text == "📄 Моя подписка")
async def my_subscription(message: Message):
	await send_subscription_menu(message)


@dp.callback_query(lambda c: c.data == "subscription_terms")
async def subscription_terms_callback(callback: CallbackQuery):
	await callback.message.answer(SUBSCRIPTION_TERMS_TEXT)
	await callback.answer()


@dp.callback_query(
	lambda c: c.data.startswith("ym_")
	or c.data == "subscribe_sbp"
	or c.data.startswith("sbp_paid_")
)
async def legacy_subscription_payment(callback: CallbackQuery):
	await callback.answer(
		"Оплата подписки теперь проходит только через Telegram Stars.",
		show_alert=True,
	)


@dp.callback_query(lambda c: c.data.startswith("subscribe_"))
async def show_subscription_confirmation(callback: CallbackQuery):
	parts = callback.data.split("_")
	if len(parts) == 2:
		plan, billing_period = parts[1], "monthly"
	elif len(parts) == 3:
		plan, billing_period = parts[1], parts[2]
	else:
		await callback.answer("Неизвестный тариф", show_alert=True)
		return

	offer = SUBSCRIPTION_OFFERS.get((plan, billing_period))
	if not offer:
		await callback.answer("Неизвестный тариф", show_alert=True)
		return

	period_label = (
		"30 дней с автопродлением"
		if billing_period == "monthly"
		else "365 дней, разовая оплата"
	)
	await callback.message.answer(
		f"⭐ DZ {offer['name']}\n\n"
		f"Период: {period_label}\n"
		f"Стоимость: {offer['stars']} Stars\n\n"
		"Продолжая, вы подтверждаете, что прочитали и принимаете "
		"условия подписки.",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(
				text="Прочитать условия",
				callback_data="subscription_terms",
			)],
			[nevo_button(
				text=f"Согласен · оплатить {offer['stars']} ⭐",
				callback_data=(
					f"confirm_subscribe_{plan}_{billing_period}"
				),
			)],
		]),
	)
	await callback.answer()


@dp.callback_query(lambda c: c.data.startswith("confirm_subscribe_"))
async def process_subscription(callback: CallbackQuery):
	parts = callback.data.split("_")
	if len(parts) != 4:
		await callback.answer("Неизвестный тариф", show_alert=True)
		return

	plan, billing_period = parts[2], parts[3]
	offer = SUBSCRIPTION_OFFERS.get((plan, billing_period))
	if not offer:
		await callback.answer("Неизвестный тариф", show_alert=True)
		return

	if not subscription_table_ready():
		await callback.answer(
			"Оплата ещё настраивается. Попробуйте позже.",
			show_alert=True,
		)
		return

	seller, _ = get_canonical_seller(callback.from_user.id)
	if not seller or str(seller.get("status") or "") != "active":
		await callback.answer("Активный магазин не найден", show_alert=True)
		return

	if get_active_recurring_subscription(seller["id"]):
		await callback.answer(
			"Сначала отключите текущее автопродление в админке.",
			show_alert=True,
		)
		return

	try:
		invoice_url = await create_recurring_invoice_link(
			callback.from_user.id,
			plan,
			billing_period,
		)
		await callback.message.answer(
			f"Счёт готов: DZ {offer['name']}",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
				nevo_button(
					text=f"Оплатить {offer['stars']} ⭐",
					url=invoice_url,
				)
			]]),
		)
		await callback.answer()
	except Exception as error:
		print(f"Invoice link error: {error}", flush=True)
		await callback.answer(
			"Не удалось создать счёт Telegram Stars",
			show_alert=True,
		)


@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_query):
	parsed = parse_subscription_payload(
		pre_checkout_query.invoice_payload
	)
	if not parsed:
		await bot.answer_pre_checkout_query(
			pre_checkout_query.id,
			ok=False,
			error_message="Некорректный счёт DZ",
		)
		return

	if parsed["telegram_id"] != str(pre_checkout_query.from_user.id):
		await bot.answer_pre_checkout_query(
			pre_checkout_query.id,
			ok=False,
			error_message="Счёт создан для другого пользователя",
		)
		return

	if parsed.get("test_mode") and pre_checkout_query.from_user.id != ADMIN_CHAT_ID:
		await bot.answer_pre_checkout_query(
			pre_checkout_query.id,
			ok=False,
			error_message="Тестовый счёт доступен только владельцу DZ",
		)
		return

	offer = parsed["offer"]
	if (
		pre_checkout_query.currency != "XTR"
		or pre_checkout_query.total_amount != offer["stars"]
	):
		await bot.answer_pre_checkout_query(
			pre_checkout_query.id,
			ok=False,
			error_message="Стоимость тарифа изменилась. Создайте новый счёт.",
		)
		return

	seller, _ = get_canonical_seller(pre_checkout_query.from_user.id)
	if not seller or str(seller.get("status") or "") != "active":
		await bot.answer_pre_checkout_query(
			pre_checkout_query.id,
			ok=False,
			error_message="Активный магазин не найден",
		)
		return

	await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@dp.message(F.successful_payment)
async def successful_payment(message: Message):
	payment = message.successful_payment
	parsed = parse_subscription_payload(payment.invoice_payload)
	if not parsed:
		return

	plan = parsed["plan"]
	billing_period = parsed["billing_period"]
	offer = parsed["offer"]
	telegram_id = parsed["telegram_id"]
	is_test = bool(parsed.get("test_mode"))

	if telegram_id != str(message.from_user.id):
		return
	if is_test and message.from_user.id != ADMIN_CHAT_ID:
		return
	if payment.currency != "XTR" or payment.total_amount != offer["stars"]:
		await bot.send_message(
			ADMIN_CHAT_ID,
			f"⚠️ Отклонена активация тарифа: неверная сумма/валюта\n"
			f"User: {message.from_user.id}\nPayload: {payment.invoice_payload}",
		)
		return

	seller, _ = get_canonical_seller(message.from_user.id)
	if not seller:
		return

	charge_id = str(payment.telegram_payment_charge_id or "").strip()
	provider_charge_id = str(payment.provider_payment_charge_id or "").strip()
	is_recurring = (
		(billing_period == "monthly" and not is_test)
		or bool(payment_field(payment, "is_recurring", False))
	)
	is_first_recurring = bool(payment_field(payment, "is_first_recurring", False))
	expiration_unix = payment_field(payment, "subscription_expiration_date", None)
	subscription_expiry_dt = None
	if expiration_unix:
		try:
			subscription_expiry_dt = datetime.fromtimestamp(int(expiration_unix), tz=timezone.utc)
		except (TypeError, ValueError, OSError):
			subscription_expiry_dt = None

	if not charge_id:
		print("Successful payment without Telegram charge id", flush=True)
		return

	payment_marker = (
		str(expiration_unix)
		if is_recurring and expiration_unix
		else f"message-{message.message_id}"
		if is_recurring
		else "one-time"
	)
	payment_key = f"{charge_id}:{payment_marker}"
	now = datetime.now(timezone.utc)

	try:
		response = supabase.rpc(
			"nevo_apply_subscription_payment",
			{
				"p_payment_key": payment_key,
				"p_seller_id": seller["id"],
				"p_telegram_id": telegram_id,
				"p_plan": plan,
				"p_billing_period": billing_period,
				"p_stars": offer["stars"],
				"p_currency": payment.currency,
				"p_invoice_payload": payment.invoice_payload,
				"p_terms_version": (
					f"{SUBSCRIPTION_TERMS_VERSION}-test"
					if is_test
					else SUBSCRIPTION_TERMS_VERSION
				),
				"p_telegram_payment_charge_id": charge_id,
				"p_provider_payment_charge_id": provider_charge_id or None,
				"p_is_recurring": is_recurring,
				"p_is_first_recurring": is_first_recurring,
				"p_subscription_expiration_date": (
					subscription_expiry_dt.isoformat() if subscription_expiry_dt else None
				),
				"p_paid_at": now.isoformat(),
				"p_is_test": is_test,
			},
		).execute()
		result = _rpc_json_payload(response)
		if not result.get("ok"):
			raise RuntimeError("atomic subscription RPC returned no success marker")
		applied_expiry = parse_utc_datetime(result.get("applied_expires_at")) or now
		record_bot_audit_event(
			actor_telegram_id=telegram_id,
			actor_role="seller",
			seller_id=seller.get("id"),
			action="subscription.payment_applied",
			entity_type="subscription",
			entity_id=seller.get("id"),
			metadata={
				"plan": plan,
				"billing_period": billing_period,
				"stars": offer["stars"],
				"recurring": is_recurring,
				"test_mode": is_test,
				"reused": bool(result.get("reused")),
			},
		)
	except Exception as error:
		print(f"Atomic subscription activation error: {error}", flush=True)
		await message.answer(
			"Платёж получен Telegram, но тариф не обновился автоматически. "
			"Поддержка уже может проверить платёж по идентификатору."
		)
		await bot.send_message(
			ADMIN_CHAT_ID,
			f"⚠️ Не применился Stars-платёж\n"
			f"Seller: {seller['id']}\nUser: {telegram_id}\n"
			f"Charge: {charge_id}\nError: {str(error)[:300]}",
		)
		return

	if result.get("reused"):
		return
	if is_test:
		await message.answer(
			"🧪 Тестовый платёж DZ прошёл успешно!\n\n"
			"✅ Telegram подтвердил оплату 1 ⭐\n"
			"✅ Платёж записан атомарно\n"
			"ℹ️ Текущий тариф магазина не изменён."
		)
	else:
		period_text = "30 дней · автопродление включено" if is_recurring else "365 дней · разовая оплата"
		await message.answer(
			f"🎉 Оплата прошла успешно!\n\n"
			f"✅ Тариф {offer['name']} активирован\n"
			f"📅 {period_text}\n"
			f"Действует до: {applied_expiry.strftime('%d.%m.%Y')}\n\n"
			f"Спасибо за доверие! 🙏"
		)


@dp.message(Command("app"))
async def open_fresh_marketplace(message: Message):
	await message.answer(
		"🛍 Откройте актуальную версию DZ:",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
			nevo_button(
				text="Открыть DZ",
				web_app=WebAppInfo(url=build_marketplace_url(source="app_command")),
			)
		]])
	)


@dp.message(F.text.in_({"🛠 Супер Админ", "Суперадмин"}))
async def super_admin(message: Message):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	await message.answer(
		"👑 Супер Админ панель",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(text="Открыть Суперадмин", web_app=WebAppInfo(url=SUPERADMIN_WEBAPP_URL))]
		])
	)

@dp.message(F.text.in_({"⚙️ Моя админка", "Управление магазином"}))
async def my_admin(message: Message):
	seller, seller_rows = get_canonical_seller(message.from_user.id)
	if not seller or seller.get("status") != "active":
		await message.answer("У вас нет доступа к админке.")
		return
	admin_url = (
		"https://sella-chi.vercel.app/admin.html"
		f"?seller_id={seller['id']}"
	)
	await message.answer(
		f"🏪 {seller['shop_name']}\n\nОткройте панель управления:",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(text="Открыть управление", web_app=WebAppInfo(url=admin_url))]
		])
	)
# ===== ДРУГИЕ =====
@dp.message(F.text.in_({"🔗 Моя ссылка", "Ссылка на магазин"}))
async def my_link(message: Message):
	seller, seller_rows = get_canonical_seller(message.from_user.id)
	if not seller:
		await message.answer("Вы не зарегистрированы как продавец.")
		return
	slug = seller.get("slug")
	if not slug:
		await message.answer("Ссылка пока не создана. Обратитесь в поддержку.")
		return
	tg_url = f"https://t.me/nevo_app_bot/nevo?startapp=shop_{slug}"
	await message.answer(
		f"🔗 Ссылка на ваш магазин:\n\n"
		f"{tg_url}\n\n"
		f"Покупатель нажимает ссылку → открывается ваш магазин прямо в Telegram! 😊",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(text="Открыть мой магазин", web_app=WebAppInfo(url=build_marketplace_url()))],
		])
	)
@dp.callback_query(lambda c: c.data.startswith("msg_seller_"))
async def msg_seller_start(callback: CallbackQuery, state: FSMContext):
	seller_id = callback.data.split("msg_seller_", 1)[1].strip()
	if not re.fullmatch(r"[1-9][0-9]{4,19}", seller_id):
		await callback.answer("Продавец недоступен", show_alert=True)
		return
	seller, _seller_rows = get_canonical_seller(
		seller_id,
		fields="telegram_id,status,active,created_at",
	)
	if (
		not seller
		or seller.get("active") is not True
		or str(seller.get("status") or "").strip().lower() != "active"
	):
		await callback.answer("Продавец недоступен", show_alert=True)
		return
	await state.update_data(msg_seller_id=seller_id)
	await callback.message.answer(
		"✍️ Напишите ваше сообщение продавцу:"
	)
	await state.set_state(ContactSeller.waiting_message)
	await callback.answer()

@dp.message(ContactSeller.waiting_message)
async def forward_to_seller(message: Message, state: FSMContext):
	data = await state.get_data()
	seller_id = data.get("msg_seller_id")

	if not seller_id:
		await message.answer("❌ Продавец не найден.")
		await state.clear()
		return
	if not re.fullmatch(r"[1-9][0-9]{4,19}", str(seller_id)):
		await message.answer("❌ Продавец не найден.")
		await state.clear()
		return

	seller, _seller_rows = get_canonical_seller(
		seller_id,
		fields="telegram_id,status,active,created_at",
	)
	if (
		not seller
		or seller.get("active") is not True
		or str(seller.get("status") or "").strip().lower() != "active"
	):
		await message.answer("❌ Продавец больше недоступен.")
		await state.clear()
		return

	if not message.text:
		await message.answer("Отправьте текстовое сообщение.")
		return

	if len(message.text) > 1000:
		await message.answer("Сообщение слишком длинное. Максимум 1000 символов.")
		return

	if _contact_relay_rate_limited(message.from_user.id):
		await message.answer("Слишком много сообщений. Попробуйте через несколько минут.")
		await state.clear()
		return

	buyer_username = f"@{message.from_user.username}" if message.from_user.username else f"id:{message.from_user.id}"

	await bot.send_message(
		int(seller_id),
		f"💬 Новое сообщение от покупателя!\n\n"
		f"👤 {message.from_user.full_name}\n"
		f"🆔 {buyer_username}\n\n"
		f"📝 {message.text}",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(
				text="Ответить покупателю",
				callback_data=f"reply_buyer_{message.from_user.id}"
			)]
		])
	)

	await message.answer("✅ Сообщение отправлено продавцу!")
	await state.clear()

@dp.callback_query(lambda c: c.data.startswith("reply_buyer_"))
async def reply_buyer_start(callback: CallbackQuery, state: FSMContext):
	seller_result = supabase.table("sellers").select("*").eq("telegram_id", str(callback.from_user.id)).execute()
	if not seller_result.data or seller_result.data[0]["status"] != "active":
		await callback.answer("⛔ Только продавец может отвечать покупателю", show_alert=True)
		return

	buyer_id = callback.data.split("reply_buyer_")[1]
	await state.update_data(reply_buyer_id=buyer_id)

	await callback.message.answer("✍️ Напишите ответ покупателю:")
	await state.set_state(ContactSeller.waiting_reply_message)
	await callback.answer()

@dp.message(ContactSeller.waiting_reply_message)
async def forward_to_buyer(message: Message, state: FSMContext):
	data = await state.get_data()
	buyer_id = data.get("reply_buyer_id")

	if not buyer_id:
		await message.answer("❌ Покупатель не найден.")
		await state.clear()
		return

	if not message.text:
		await message.answer("Отправьте текстовое сообщение.")
		return

	if len(message.text) > 1000:
		await message.answer("Сообщение слишком длинное. Максимум 1000 символов.")
		return

	seller_result = supabase.table("sellers").select("*").eq("telegram_id", str(message.from_user.id)).execute()
	seller = seller_result.data[0] if seller_result.data else None
	shop_name = seller["shop_name"] if seller else "Продавец"

	await bot.send_message(
		int(buyer_id),
		f"💬 Ответ от продавца {shop_name}\n\n"
		f"📝 {message.text}",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(
				text="Ответить продавцу",
				callback_data=f"msg_seller_{message.from_user.id}"
			)]
		])
	)

	await message.answer("✅ Ответ отправлен покупателю!")
	await state.clear()

@dp.callback_query(lambda c: c.data.startswith("order_status_"))
async def update_order_status(callback: CallbackQuery):
	parts = callback.data.split("_")
	order_id = parts[2]
	status = parts[3]

	seller_check = supabase.table("sellers").select("id").eq("telegram_id", str(callback.from_user.id)).execute()
	if not seller_check.data:
		await callback.answer("⛔ Доступ запрещён")
		return

	seller_id = seller_check.data[0]["id"]
	order_check = supabase.table("orders").select("id,status").eq("id", order_id).eq("seller_id", seller_id).execute()
	if not order_check.data:
		await callback.answer("⛔ Это не ваш заказ")
		return

	status_map = {
		"accepted": "✅ Принят",
		"assembly": "📦 В сборке",
		"shipped": "🚚 Отправлен",
		"ready": "🏪 Готов к выдаче",
		"done": "✔️ Выполнен",
		"cancelled": "❌ Отменён",
	}
	status_text = status_map.get(status, status)

	try:
		transition_response = supabase.rpc(
			"nevo_transition_order_status",
			{
				"p_order_id": str(order_id),
				"p_seller_id": str(seller_id),
				"p_new_status": status_text,
			},
		).execute()
		transition_result = _rpc_json_payload(transition_response)
		if not transition_result.get("ok"):
			raise RuntimeError("atomic transition returned no success marker")
		if transition_result.get("unchanged"):
			await callback.answer("Статус уже установлен", show_alert=False)
			return
		record_bot_audit_event(
			actor_telegram_id=callback.from_user.id,
			actor_role="seller",
			seller_id=seller_id,
			action="order.status_change",
			entity_type="order",
			entity_id=order_id,
			metadata={
				"to_status": status_text,
				"inventory_state": transition_result.get("inventory_state"),
			},
		)
	except Exception as error:
		error_code = _order_transition_error_code(error)
		conflict_codes = {
			"ORDER_STATUS_TERMINAL",
			"INVALID_ORDER_STATUS_TRANSITION",
			"UNKNOWN_ORDER_STATUS",
		}
		current_order = None
		if error_code in conflict_codes:
			try:
				current_response = (
					supabase.table("orders")
					.select("status,delivery_method")
					.eq("id", order_id)
					.eq("seller_id", seller_id)
					.limit(1)
					.execute()
				)
				current_order = (
					current_response.data[0]
					if current_response.data
					else None
				)
			except Exception as refresh_error:
				print(
					f"[order_status_callback] refresh failed order={order_id} "
					f"error_type={type(refresh_error).__name__}",
					flush=True,
				)

			current_status = (
				current_order.get("status") if current_order else order_check.data[0].get("status")
			)
			print(
				"[order_status_callback] rejected safely: "
				f"order={order_id} current_status={current_status} "
				f"requested_status={status_text} code=ORDER_STATUS_CONFLICT",
				flush=True,
			)
			if callback.message and current_order:
				try:
					await callback.message.edit_reply_markup(
						reply_markup=_order_status_reply_markup(
							order_id,
							seller_id,
							current_order.get("delivery_method") or "",
							current_status,
						)
					)
				except Exception as edit_error:
					print(
						f"[order_status_callback] keyboard refresh failed "
						f"order={order_id} error_type={type(edit_error).__name__}",
						flush=True,
					)
			record_bot_audit_event(
				actor_telegram_id=callback.from_user.id,
				actor_role="seller",
				seller_id=seller_id,
				action="order.status_change",
				entity_type="order",
				entity_id=order_id,
				outcome="failure",
				metadata={
					"to_status": status_text,
					"current_status": current_status,
					"error_code": "ORDER_STATUS_CONFLICT",
				},
			)
			await callback.answer(
				"Заказ уже изменён на другом устройстве. Статус обновлён.",
				show_alert=True,
			)
			return

		print(
			f"❌ atomic order transition failed: error_type={type(error).__name__}",
			flush=True,
		)
		record_bot_audit_event(
			actor_telegram_id=callback.from_user.id,
			actor_role="seller",
			seller_id=seller_id,
			action="order.status_change",
			entity_type="order",
			entity_id=order_id,
			outcome="failure",
			metadata={"to_status": status_text, "error_code": "ORDER_STATUS_FAILED"},
		)
		await callback.answer("Не удалось изменить статус. Повторите позже.", show_alert=True)
		return

	# Получаем заказ и shop_name
	order_res = supabase.table("orders").select("*").eq("id", order_id).execute()
	if order_res.data:
		order_data = order_res.data[0]
		buyer_id = order_data.get("buyer_telegram_id")
		shop_name = "Магазин"
		seller_res = supabase.table("sellers").select("shop_name").eq("id", order_data.get("seller_id")).execute()
		if seller_res.data:
			shop_name = seller_res.data[0].get("shop_name") or "Магазин"
		short_id = order_id[-7:]

		# Метки способа доставки и оплаты
		DELIVERY_LABELS = {
			"pickup": "🏪 Самовывоз",
			"ozon":   "📦 Доставка Озон",
			"cdek":   "📦 Доставка СДЭК (легаси)",
		}
		PAYMENT_LABELS = {
			"online":      "💳 Оплата онлайн",
			"on_delivery": "💵 Оплата при получении",
			"ask_seller":  "❓ Оплата — уточнить у продавца",
		}
		delivery_method = order_data.get("delivery_method") or ""
		payment_method  = order_data.get("payment_method") or ""
		buyer_address   = order_data.get("buyer_address") or ""
		delivery_label  = DELIVERY_LABELS.get(delivery_method, "")
		payment_label   = PAYMENT_LABELS.get(payment_method, "")

		# Контекст добавляется в «принят» — напоминаем что выбрал покупатель
		context_block = ""
		if delivery_label:
			context_block += f"{delivery_label}\n"
		if payment_label:
			context_block += f"{payment_label}\n"

		buyer_messages = {
			"accepted": (
				f"✅ Заказ принят!\n\n"
				f"🏪 {shop_name}\n"
				f"🆔 #{short_id}\n\n"
				f"{context_block}\n"
				f"Продавец скоро свяжется с вами для уточнения деталей."
			),
			"assembly": (
				f"📦 Заказ собирается\n\n"
				f"🏪 {shop_name}\n"
				f"🆔 #{short_id}\n\n"
				f"Продавец готовит товары к отправке."
			),
			"ready": (
				f"🏪 Заказ готов к выдаче!\n\n"
				f"🏪 {shop_name}\n"
				f"🆔 #{short_id}\n\n"
				f"📍 Адрес: {buyer_address}\n\n"
				f"Свяжитесь с продавцом перед поездкой."
			),
			"shipped": (
				(
					f"🏪 Заказ готов к выдаче!\n\n"
					f"🏪 {shop_name}\n"
					f"🆔 #{short_id}\n\n"
					f"📍 Адрес: {buyer_address}\n\n"
					f"Свяжитесь с продавцом и заберите заказ."
				) if delivery_method == "pickup" else (
					f"🚚 Заказ отправлен Озоном!\n\n"
					f"🏪 {shop_name}\n"
					f"🆔 #{short_id}\n\n"
					f"📦 Город получения: {buyer_address}\n\n"
					f"Откройте приложение Озон — там появится штрих-код для получения. "
					f"ПВЗ выберете сами."
				) if delivery_method == "ozon" else (
					f"🚚 Заказ отправлен!\n\n"
					f"🏪 {shop_name}\n"
					f"🆔 #{short_id}\n\n"
					f"📦 СДЭК — {buyer_address}\n\n"
					f"Ждите доставку в ближайшее время."
				)
			),
			"done": (
				f"✔️ Заказ выполнен\n\n"
				f"🏪 {shop_name}\n"
				f"🆔 #{short_id}\n\n"
				f"Спасибо что выбрали DZ! 🙏\n\n"
				f"Будем рады отзыву в карточке товара."
			),
			"cancelled": (
				f"❌ Заказ отменён\n\n"
				f"🏪 {shop_name}\n"
				f"🆔 #{short_id}\n\n"
				f"К сожалению, продавец отменил ваш заказ. "
				f"Свяжитесь с продавцом для уточнения причины."
			),
		}

		buyer_text = buyer_messages.get(status, f"🛍 Заказ #{short_id} — {status_text}")

		if buyer_id and status != "assembly" and buyer_notifications_enabled(buyer_id):
			try:
				await bot.send_message(
					int(buyer_id),
					buyer_text,
					reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
						nevo_button(text="Мои покупки", web_app=WebAppInfo(url=build_marketplace_url(page="orders")))
					]])
				)
			except Exception as e:
				print(f"❌ Не удалось отправить уведомление покупателю {buyer_id}: {e}")

	# Меняем клавиатуру по типу получения.
	delivery_method = (order_data.get("delivery_method") or "") if order_res.data else ""
	admin_url = build_marketplace_url(page="seller", seller_view="orders")
	open_admin_row = [nevo_button(text="Открыть заказы", web_app=WebAppInfo(url=admin_url))]
	cancel_row = [nevo_button(text="Отменить", callback_data=f"order_status_{order_id}_cancelled")]

	if status == "assembly":
		next_status_button = (
			nevo_button(text="Готов к выдаче", callback_data=f"order_status_{order_id}_ready")
			if delivery_method == "pickup"
			else nevo_button(text="Отправлен", callback_data=f"order_status_{order_id}_shipped")
		)
		next_rows = [[next_status_button], cancel_row, open_admin_row]
	elif status in {"ready", "shipped"}:
		next_rows = [[nevo_button(text="Выполнен", callback_data=f"order_status_{order_id}_done")], cancel_row, open_admin_row]
	elif status in {"done", "cancelled"}:
		next_rows = [open_admin_row]
	else:
		next_rows = [open_admin_row]

	try:
		await callback.message.edit_reply_markup(
			reply_markup=InlineKeyboardMarkup(inline_keyboard=next_rows)
		)
	except Exception as e:
		print(f"❌ edit_reply_markup failed: {e}")

	await callback.answer(f"Статус: {status_text}", show_alert=True)

@dp.message(F.text.in_({"💬 Поддержка", "Поддержка"}))
async def support(message: Message, state: FSMContext):
	await state.clear()
	await state.update_data(support_kind="general")
	await message.answer(
		"Поддержка DZ\n\n"
		"Опишите вашу проблему или вопрос — мы ответим в ближайшее время 👇",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(text="Отменить", callback_data="support_cancel")]
		])
	)
	await state.set_state(SupportState.waiting_message)

@dp.callback_query(lambda c: c.data == "support_cancel")
async def support_cancel(callback: CallbackQuery, state: FSMContext):
	await state.clear()
	await callback.message.edit_reply_markup(reply_markup=None)
	await callback.answer("Отменено")

@dp.message(SupportState.waiting_message)
async def support_message_received(message: Message, state: FSMContext):
	if not message.text:
		await message.answer("Пожалуйста, отправьте текстовое сообщение.")
		return
	if len(message.text) > 2000:
		await message.answer("Сообщение слишком длинное. Максимум 2000 символов.")
		return

	data = await state.get_data()
	support_kind = data.get("support_kind") or "general"
	user = message.from_user
	username = f"@{user.username}" if user.username else f"id:{user.id}"

	# Определяем — продавец или покупатель
	seller_result = supabase.table("sellers").select("shop_name, plan").eq("telegram_id", str(user.id)).execute()
	if seller_result.data:
		seller = seller_result.data[0]
		role = f"🏪 Продавец — {seller['shop_name']} ({seller.get('plan', 'free')})"
	else:
		role = "🛒 Покупатель"

	support_heading = (
		"💳 Платёжная поддержка"
		if support_kind == "payment"
		else "🆘 Обращение в поддержку"
	)

	await bot.send_message(
		ADMIN_CHAT_ID,
		f"{support_heading}\n\n"
		f"👤 {user.full_name}\n"
		f"🔗 {username}\n"
		f"🆔 {user.id}\n"
		f"{role}\n\n"
		f"📝 {message.text}",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[nevo_button(
				text="Ответить",
				callback_data=f"support_reply_{user.id}"
			)]
		])
	)

	await message.answer(
		"✅ Сообщение отправлено!\n\n"
		"Мы ответим вам в ближайшее время. Обычно — в течение нескольких часов."
	)
	await state.clear()

@dp.callback_query(lambda c: c.data.startswith("support_reply_"))
async def support_reply_start(callback: CallbackQuery, state: FSMContext):
	if callback.from_user.id != ADMIN_CHAT_ID:
		await callback.answer("⛔ Нет доступа", show_alert=True)
		return
	user_id = callback.data.split("support_reply_")[1]
	await state.update_data(support_user_id=user_id)
	await callback.message.answer(
		f"✍️ Напишите ответ пользователю {user_id}:"
	)
	await state.set_state(SupportState.waiting_reply)
	await callback.answer()

@dp.message(SupportState.waiting_reply)
async def support_reply_send(message: Message, state: FSMContext):
	if message.from_user.id != ADMIN_CHAT_ID:
		await state.clear()
		return
	if not message.text:
		await message.answer("Отправьте текстовое сообщение.")
		return

	data = await state.get_data()
	user_id = data.get("support_user_id")
	if not user_id:
		await message.answer("❌ Пользователь не найден.")
		await state.clear()
		return

	try:
		await bot.send_message(
			int(user_id),
			f"Ответ поддержки DZ\n\n"
			f"{message.text}\n\n"
			f"Если остались вопросы — нажмите 💬 Поддержка"
		)
		await message.answer(f"✅ Ответ отправлен пользователю {user_id}!")
	except Exception as e:
		await message.answer(f"❌ Не удалось отправить: {e}")

	await state.clear()

@dp.message(F.text.in_({"📦 Мои заказы", "Мои заказы"}))
async def my_orders(message: Message):
	seller_result = supabase.table("sellers").select("*").eq("telegram_id", str(message.from_user.id)).execute()

	if seller_result.data and seller_result.data[0]["status"] == "active":
		# ПРОДАВЕЦ — показываем входящие заказы
		seller = seller_result.data[0]
		orders = supabase.table("orders").select("*").eq("seller_id", seller["id"]).order("created_at", desc=False).limit(20).execute()

		if not orders.data:
			await message.answer("У вас пока нет заказов 📦\n\nКак только покупатель оформит заказ — он появится здесь.")
			return

		for order in orders.data:
			items = order.get("items", [])
			items_text = ", ".join([f"{i['name']} x{i['qty']}" for i in items])
			raw_status = order.get("status") or ""
			# Легаси статусы → новые
			legacy_to_new = {
				"pending":  "Новый",
				"Принят":   "📦 В сборке",
				"✅ Принят": "📦 В сборке",
				"accepted": "📦 В сборке",
				"ready":    "🏪 Готов к выдаче",
				"Готов к выдаче": "🏪 Готов к выдаче",
				"🏪 Готов к выдаче": "🏪 Готов к выдаче",
				"shipped":  "🚚 Отправлен",
				"Отправлен": "🚚 Отправлен",
				"done":     "✔️ Выполнен",
				"Выполнен": "✔️ Выполнен",
			}
			status = legacy_to_new.get(raw_status, raw_status) or "📦 В сборке"
			date = order["created_at"][:10] if order.get("created_at") else ""

			delivery_method = order.get("delivery_method") or ""
			payment_method  = order.get("payment_method") or ""
			delivery_label = {
				"pickup": "🏪 Самовывоз",
				"ozon":   "📦 Доставка Озон",
				"cdek":   "📦 Доставка СДЭК (легаси)",
			}.get(delivery_method, "—")
			payment_label  = {
				"online":      "💳 Онлайн",
				"on_delivery": "💵 При получении",
				"ask_seller":  "❓ Уточнить у продавца",
			}.get(payment_method, "—")
			admin_url = build_marketplace_url(page="seller", seller_view="orders")
			open_admin_row = [nevo_button(text="Открыть заказы", web_app=WebAppInfo(url=admin_url))]
			cancel_row = [nevo_button(text="Отменить", callback_data=f"order_status_{order['id']}_cancelled")]

			if status == "Новый":
				kb_rows = [[nevo_button(text="В сборку", callback_data=f"order_status_{order['id']}_assembly")], cancel_row, open_admin_row]
			elif status == "📦 В сборке":
				next_button = (
					nevo_button(text="Готов к выдаче", callback_data=f"order_status_{order['id']}_ready")
					if delivery_method == "pickup"
					else nevo_button(text="Отправлен", callback_data=f"order_status_{order['id']}_shipped")
				)
				kb_rows = [[next_button], cancel_row, open_admin_row]
			elif status in {"🚚 Отправлен", "🏪 Готов к выдаче"}:
				kb_rows = [[nevo_button(text="Выполнен", callback_data=f"order_status_{order['id']}_done")], cancel_row, open_admin_row]
			else:
				kb_rows = [open_admin_row]

			await message.answer(
				f"🆔 #{order['id']}\n"
				f"👤 {order['buyer_name']}\n"
				f"📞 {order['buyer_phone']}\n"
				f"📍 {order['buyer_address']}\n"
				f"{delivery_label}\n"
				f"{payment_label}\n"
				f"🛍 {items_text}\n"
				f"💰 {order['total']:,} ₽\n"
				f"📅 {date}\n"
				f"Статус: {status}",
				reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows) if kb_rows else None
			)
	else:
		# ПОКУПАТЕЛЬ — отправляем в приложение
		await message.answer(
			"🛍 Ваши заказы и их статусы доступны в приложении DZ 👇",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[nevo_button(text="Мои заказы", web_app=WebAppInfo(url=build_marketplace_url()))]
			])
		)
async def check_new_products():
	while True:
		try:
			# Берём товары добавленные за последние 24 часа
			from datetime import datetime, timedelta, timezone
			since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
			new_products = await asyncio.to_thread(lambda: supabase.table("products").select("id, name, price, seller_id, photo").gte("created_at", since).execute())

			for product in new_products.data or []:
				seller_id = product.get("seller_id")
				if not seller_id:
					continue
				# Ищем подписчиков магазина
				subs = await asyncio.to_thread(lambda: supabase.table("shop_subscriptions").select("telegram_id").eq("seller_id", seller_id).execute())
				if not subs.data:
					continue
				# Берём название магазина
				seller = await asyncio.to_thread(lambda: supabase.table("sellers").select("shop_name").eq("id", seller_id).execute())
				shop_name = seller.data[0]["shop_name"] if seller.data else "Магазин"

				for sub in subs.data or []:
					if not buyer_notifications_enabled(sub.get("telegram_id")):
						continue
					try:
						await bot.send_message(
							int(sub["telegram_id"]),
							f"🆕 Новый товар в магазине {shop_name}!\n\n"
							f"{product['name']}\n"
							f"{int(float(product['price'])):,} ₽\n\n"
							f"Откройте магазин чтобы посмотреть 👇",
							reply_markup=InlineKeyboardMarkup(inline_keyboard=[
								[nevo_button(
									text="Открыть магазин",
									web_app=WebAppInfo(url=build_marketplace_url())
								)]
							])
						)
					except Exception as e:
						print(f"Не удалось отправить уведомление {sub['telegram_id']}: {e}")
		except Exception as e:
			print(f"New products check error: {e}")
		await asyncio.sleep(86400)  # Проверяем раз в сутки

async def check_price_drops():
	while True:
		try:
			products = await asyncio.to_thread(lambda: supabase.table("products").select("id, name, price, previous_price, seller_id, photo, price_drop_sent").execute())
			for product in products.data or []:
				price = product.get("price")
				prev = product.get("previous_price")
				if not price or not prev:
					continue
				if float(price) >= float(prev):
					continue
				# Уже уведомили об этом снижении — пропускаем
				if product.get("price_drop_sent"):
					continue
				# Цена снизилась и уведомление ещё не отправлялось
				favs = await asyncio.to_thread(lambda: supabase.table("favorites").select("telegram_id").eq("product_id", product["id"]).execute())
				recipients = favs.data or []
				sent_count = 0
				product_url = build_marketplace_url(
					product=product["id"],
					source="price_drop_fallback",
				)

				for fav in recipients:
					if not buyer_notifications_enabled(fav.get("telegram_id")):
						continue
					try:
						await bot.send_message(
							int(fav["telegram_id"]),
							f"🔥 Цена снижена на товар из избранного!\n\n"
							f"{product['name']}\n\n"
							f"Было: {int(float(prev)):,} ₽\n"
							f"Стало: {int(float(price)):,} ₽\n\n"
							f"Откройте карточку товара 👇",
							reply_markup=InlineKeyboardMarkup(inline_keyboard=[
								[nevo_button(
									text="Открыть карточку",
									web_app=WebAppInfo(url=product_url)
								)]
							])
						)
						sent_count += 1
					except Exception as e:
						print(f"Не удалось отправить уведомление {fav['telegram_id']}: {e}")

				# Если получателей нет или хотя бы одно сообщение доставлено,
				# считаем снижение обработанным. При полном сбое повторим через час.
				if not recipients or sent_count > 0:
					await asyncio.to_thread(lambda: supabase.table("products").update(
						{"price_drop_sent": True}
					).eq("id", product["id"]).execute())
		except Exception as e:
			print(f"Price drop check error: {e}")
		await asyncio.sleep(3600)

async def check_subscriptions():
	while True:
		try:
			now = datetime.now(timezone.utc)
			soon = (now + timedelta(days=3)).isoformat()
			today = now.date().isoformat()

			# Warn only when Telegram auto-renewal is not active.
			expiring = (
				await asyncio.to_thread(lambda: supabase.table("sellers")
				.select("*")
				.neq("plan", "free")
				.lte("plan_expires_at", soon)
				.gte("plan_expires_at", now.isoformat())
				.execute())
			)
			for seller in expiring.data or []:
				if recurring_is_enabled(seller["id"]):
					continue
				last = seller.get("subscription_expiring_notified_at", "")
				if last and last[:10] == today:
					continue

				expires = str(seller.get("plan_expires_at") or "")[:10]
				plan_name = "Бизнес" if seller["plan"] == "basic" else "Pro"
				try:
					await bot.send_message(
						int(seller["telegram_id"]),
						f"⚠️ Подписка {plan_name} истекает {expires}.\n\n"
						"После окончания магазин останется активным на тарифе Старт. "
						"Товары сверх лимита 5 будут скрыты.",
						reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
							nevo_button(
								text="Продлить подписку",
								callback_data=(
									"subscribe_basic_monthly"
									if seller["plan"] == "basic"
									else "subscribe_pro_monthly"
								),
							)
						]]),
					)
					(
						await asyncio.to_thread(lambda: supabase.table("sellers")
						.update({
							"subscription_expiring_notified_at": now.isoformat()
						})
						.eq("id", seller["id"])
						.execute())
					)
				except Exception as error:
					print(f"Subscription warning error: {error}", flush=True)

			# Expiry downgrades to Start instead of disabling the shop.
			expired = (
				await asyncio.to_thread(lambda: supabase.table("sellers")
				.select("*")
				.neq("plan", "free")
				.lt("plan_expires_at", now.isoformat())
				.execute())
			)
			for seller in expired.data or []:
				hidden_count = hide_products_over_limit(
					seller["id"],
					PRODUCT_LIMITS["free"],
				)
				(
					await asyncio.to_thread(lambda: supabase.table("sellers")
					.update({
						"plan": "free",
						"plan_expires_at": None,
						"active": True,
						"subscription_expired_notified_at": now.isoformat(),
					})
					.eq("id", seller["id"])
					.execute())
				)
				try:
					await bot.send_message(
						int(seller["telegram_id"]),
						"ℹ️ Платный тариф завершён.\n\n"
						"Магазин продолжает работать на тарифе Старт.\n"
						f"Скрыто товаров сверх лимита: {hidden_count}.\n\n"
						"После продления их можно снова опубликовать.",
						reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
							nevo_button(
								text="Выбрать тариф",
								callback_data="subscribe_basic_monthly",
							)
						]]),
					)
				except Exception as error:
					print(f"Subscription expiry notice error: {error}", flush=True)

		except Exception as error:
			print(f"Subscription check error: {error}", flush=True)

		await asyncio.sleep(3600)


async def clear_webhook_safely():
	"""Best-effort webhook cleanup that never kills the whole app on a transient Telegram timeout."""
	max_attempts = 3
	for attempt in range(1, max_attempts + 1):
		try:
			await bot.delete_webhook(
				drop_pending_updates=True,
				request_timeout=10,
			)
			print(
				f"[bot_startup] webhook cleanup complete attempt={attempt}",
				flush=True,
			)
			return True
		except TelegramNetworkError as error:
			print(
				f"[bot_startup] webhook cleanup network error "
				f"attempt={attempt}/{max_attempts}: {error}",
				flush=True,
			)
			if attempt < max_attempts:
				await asyncio.sleep(attempt)

	print(
		"[bot_startup] webhook cleanup skipped after transient network timeouts; "
		"starting polling with built-in retry",
		flush=True,
	)
	return False

class BotRuntimeLeaseLost(RuntimeError):
    """Polling must stop because singleton ownership is no longer safe."""


def _lease_rpc_payload(response):
    data = getattr(response, "data", None)
    if isinstance(data, list):
        if not data:
            return {}
        data = data[0]
    return data if isinstance(data, dict) else {}


def _claim_bot_runtime_lease_sync():
    response = lease_supabase.rpc(
        "nevo_claim_runtime_lease",
        {
            "p_lease_name": BOT_RUNTIME_LEASE_NAME,
            "p_owner_id": BOT_RUNTIME_OWNER_ID,
            "p_ttl_seconds": BOT_RUNTIME_LEASE_TTL_SECONDS,
        },
    ).execute()
    return _lease_rpc_payload(response)


def _renew_bot_runtime_lease_sync():
    response = lease_supabase.rpc(
        "nevo_renew_runtime_lease",
        {
            "p_lease_name": BOT_RUNTIME_LEASE_NAME,
            "p_owner_id": BOT_RUNTIME_OWNER_ID,
            "p_ttl_seconds": BOT_RUNTIME_LEASE_TTL_SECONDS,
        },
    ).execute()
    return _lease_rpc_payload(response)


def _release_bot_runtime_lease_sync():
    response = lease_supabase.rpc(
        "nevo_release_runtime_lease",
        {
            "p_lease_name": BOT_RUNTIME_LEASE_NAME,
            "p_owner_id": BOT_RUNTIME_OWNER_ID,
        },
    ).execute()
    return _lease_rpc_payload(response)


async def wait_for_bot_runtime_lease():
    attempt = 0
    while True:
        attempt += 1
        try:
            result = await asyncio.to_thread(_claim_bot_runtime_lease_sync)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            print(
                "[bot_lease] claim network/database error "
                f"attempt={attempt}: {error}",
                flush=True,
            )
            await asyncio.sleep(BOT_RUNTIME_LEASE_RETRY_SECONDS)
            continue

        if result.get("acquired") is True:
            print(
                "[bot_lease] ACQUIRED "
                f"name={BOT_RUNTIME_LEASE_NAME} "
                f"owner={BOT_RUNTIME_OWNER_ID}",
                flush=True,
            )
            return

        current_owner = str(result.get("owner_id") or "")
        lease_until = str(result.get("lease_until") or "")
        print(
            "[bot_lease] STANDBY "
            f"name={BOT_RUNTIME_LEASE_NAME} "
            f"current_owner={current_owner[:8]} "
            f"lease_until={lease_until}",
            flush=True,
        )
        await asyncio.sleep(BOT_RUNTIME_LEASE_RETRY_SECONDS)


async def bot_runtime_lease_heartbeat(lost_event: asyncio.Event):
    safe_deadline = time.monotonic() + BOT_RUNTIME_LEASE_SAFE_WINDOW_SECONDS

    while not lost_event.is_set():
        await asyncio.sleep(BOT_RUNTIME_LEASE_HEARTBEAT_SECONDS)

        try:
            result = await asyncio.to_thread(_renew_bot_runtime_lease_sync)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            seconds_left = max(0.0, safe_deadline - time.monotonic())
            print(
                "[bot_lease] heartbeat error "
                f"safe_seconds_left={seconds_left:.1f}: {error}",
                flush=True,
            )
            if seconds_left <= 0:
                print(
                    "[bot_lease] SAFE_WINDOW_EXPIRED; polling must stop",
                    flush=True,
                )
                lost_event.set()
                return
            continue

        if result.get("renewed") is not True:
            print("[bot_lease] LOST; database owner changed", flush=True)
            lost_event.set()
            return

        safe_deadline = time.monotonic() + BOT_RUNTIME_LEASE_SAFE_WINDOW_SECONDS
        print("[bot_lease] RENEWED", flush=True)


async def release_bot_runtime_lease():
    try:
        result = await asyncio.to_thread(_release_bot_runtime_lease_sync)
        print(
            "[bot_lease] RELEASED="
            f"{bool(result.get('released'))}",
            flush=True,
        )
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(f"[bot_lease] release error: {error}", flush=True)


async def run_lease_owned_bot():
    lease_lost = asyncio.Event()
    heartbeat_task = asyncio.create_task(
        bot_runtime_lease_heartbeat(lease_lost)
    )
    worker_tasks = []
    polling_task = None
    lease_watch_task = None

    try:
        await clear_webhook_safely()

        worker_tasks = [
            asyncio.create_task(check_subscriptions()),
            asyncio.create_task(check_price_drops()),
            asyncio.create_task(check_new_products()),
        ]
        print("[bot_startup] BACKGROUND_TASKS_STARTED", flush=True)
        print("[bot_startup] TELEGRAM_POLLING_START", flush=True)

        polling_task = asyncio.create_task(
            dp.start_polling(
                bot,
                allowed_updates=dp.resolve_used_update_types(),
            )
        )
        lease_watch_task = asyncio.create_task(lease_lost.wait())

        done, _pending = await asyncio.wait(
            {polling_task, lease_watch_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        if lease_watch_task in done and lease_lost.is_set():
            print(
                "[bot_lease] STOPPING_POLLING_BEFORE_LEASE_EXPIRY",
                flush=True,
            )
            polling_task.cancel()
            await asyncio.gather(polling_task, return_exceptions=True)
            raise BotRuntimeLeaseLost("Telegram polling lease was lost")

        lease_watch_task.cancel()
        await asyncio.gather(lease_watch_task, return_exceptions=True)
        return await polling_task

    finally:
        if lease_watch_task is not None:
            lease_watch_task.cancel()

        heartbeat_task.cancel()

        for task in worker_tasks:
            task.cancel()

        cleanup_tasks = [heartbeat_task, *worker_tasks]
        if lease_watch_task is not None:
            cleanup_tasks.append(lease_watch_task)

        if cleanup_tasks:
            await asyncio.gather(*cleanup_tasks, return_exceptions=True)


async def main():
    # Defense in depth: every execution path, including a direct legacy
    # `python bot.py`, must install the payment kill switch before polling.
    from dz_payment_readiness import install as install_payment_readiness

    install_payment_readiness(sys.modules[__name__])
    print(
        f"[bot_startup] ROLE=bot build={BOT_BUILD} "
        f"lease_owner={BOT_RUNTIME_OWNER_ID}",
        flush=True,
    )

    while True:
        await wait_for_bot_runtime_lease()

        try:
            await run_lease_owned_bot()
            break
        except asyncio.CancelledError:
            raise
        except BotRuntimeLeaseLost as error:
            print(
                f"[bot_lease] runtime lease lost: {error}; "
                "returning to standby",
                flush=True,
            )
            await asyncio.sleep(1)
        except TelegramNetworkError as error:
            print(
                f"[bot_startup] Telegram network error: {error}; retry in 5s",
                flush=True,
            )
            await asyncio.sleep(5)
        except TelegramConflictError as error:
            print(
                "[bot_startup] UNEXPECTED Telegram polling conflict: "
                f"{error}; releasing lease and retrying in 10s",
                flush=True,
            )
            await asyncio.sleep(10)
        finally:
            await release_bot_runtime_lease()

if __name__ == "__main__":
	try:
		asyncio.run(main())
	except Exception as error:
		log_event(
			"marketplace_bot.fatal",
			level="critical",
			error_type=type(error).__name__,
		)
		capture_exception(error, event="marketplace_bot.fatal")
		raise
	finally:
		flush_observability()
