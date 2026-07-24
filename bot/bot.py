from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import asyncio
import os
import re
import hmac
import aiohttp
from datetime import datetime, timedelta, timezone
from supabase import create_client

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
	raise RuntimeError("BOT_TOKEN environment variable is not set")
SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
ADMIN_CHAT_ID = 8730894327
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "")
YOOMONEY_WALLET = os.getenv("YOOMONEY_WALLET", "")
YOOMONEY_SECRET = os.getenv("YOOMONEY_SECRET", "")

BOT_BUILD = "3C.6.10"
SUBSCRIPTION_OFFERS = {
    ("basic", "monthly"): {
        "stars": 1290,
        "days": 30,
        "name": "Бизнес",
    },
    ("basic", "yearly"): {
        "stars": 12900,
        "days": 365,
        "name": "Бизнес",
    },
    ("pro", "monthly"): {
        "stars": 2490,
        "days": 30,
        "name": "Pro",
    },
    ("pro", "yearly"): {
        "stars": 24900,
        "days": 365,
        "name": "Pro",
    },
}

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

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

# ===== МЕНЮ =====
def get_main_menu():
	return ReplyKeyboardMarkup(
		keyboard=[
			[KeyboardButton(text="🛍 Открыть Nevo", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
			[KeyboardButton(text="🏪 Стать продавцом")],
			[KeyboardButton(text="📦 Мои заказы"), KeyboardButton(text="💬 Поддержка")]
		],
		resize_keyboard=True
	)

def get_owner_menu(seller_id=None):
	return ReplyKeyboardMarkup(
		keyboard=[
			[KeyboardButton(text="🛍 Открыть Nevo", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
			[KeyboardButton(text="⚙️ Моя админка")],
			[KeyboardButton(text="🛠 Супер Админ")]
		],
		resize_keyboard=True
	)

def get_seller_menu(seller_id=None, is_admin=False):
	if is_admin:
		return get_owner_menu(seller_id=seller_id)
	return ReplyKeyboardMarkup(
		keyboard=[
			[KeyboardButton(text="🛍 Открыть Nevo", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
			[KeyboardButton(text="⚙️ Моя админка")],
			[KeyboardButton(text="🔗 Моя ссылка"), KeyboardButton(text="📦 Мои заказы")],
			[KeyboardButton(text="💬 Поддержка")]
		], resize_keyboard=True)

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
			"• Реферальная ссылка\n"
			"• Приоритетный показ\n"
			"• Всё из Старт"
		)
	elif plan == "pro":
		status_text = "🚀 Pro"
		limits_text = (
			"• Безлимит товаров\n"
			"• ИИ-витрина\n"
			"• Выделение товаров\n"
			"• Всё из Бизнес"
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
			[InlineKeyboardButton(
				text="📦 Бизнес — 1290 ⭐ / месяц",
				callback_data="subscribe_basic_monthly"
			)],
			[InlineKeyboardButton(
				text="📦 Бизнес — 12900 ⭐ / год",
				callback_data="subscribe_basic_yearly"
			)],
			[InlineKeyboardButton(
				text="🚀 Pro — 2490 ⭐ / месяц",
				callback_data="subscribe_pro_monthly"
			)],
			[InlineKeyboardButton(
				text="🚀 Pro — 24900 ⭐ / год",
				callback_data="subscribe_pro_yearly"
			)],
		])
	)

# ===== СТАРТ =====

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
	await state.clear()

	if message.text and 'subscription' in message.text:
		await send_subscription_menu(message)
		return

	if message.text and 'contact_' in message.text:
		seller_telegram_id = message.text.split("contact_")[1]
		result = supabase.table("sellers").select("*").eq("telegram_id", seller_telegram_id).execute()
		seller = result.data[0] if result.data else None
		shop_name = seller['shop_name'] if seller else "Продавец"
		await message.answer(
			f"💬 Написать продавцу {shop_name}\n\n"
			f"Напишите ваше сообщение — мы передадим его продавцу:",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[InlineKeyboardButton(
					text=f"✍️ Написать {shop_name}",
					callback_data=f"msg_seller_{seller_telegram_id}"
				)],
			])
		)
		return

	if message.text and 'shop_' in message.text:
		slug = message.text.split("shop_")[1]
		shop_url = f"https://sella-chi.vercel.app?shop={slug}"
		result = supabase.table("sellers").select("*").eq("slug", slug).execute()
		seller = result.data[0] if result.data else None
		shop_name = seller['shop_name'] if seller else "Магазин"
		shop_desc = seller['description'] if seller else ""
		await message.answer(
			f"🛍 {shop_name}\n\n"
			f"{shop_desc}\n\n"
			f"Нажмите кнопку чтобы открыть магазин 👇",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[InlineKeyboardButton(text=f"Открыть {shop_name}", web_app=WebAppInfo(url=shop_url))],
			])
		)
		return

	if message.text and 'product_' in message.text:
		try:
			product_id = message.text.split("product_")[1].strip()
			result = supabase.table("products").select("*").eq("id", product_id).execute()
			product = result.data[0] if result.data else None
			if product:
				product_url = f"https://sella-chi.vercel.app?product={product_id}"
				name = product.get('name', 'Товар')
				price = product.get('price', 0)
				brand = product.get('brand', '')
				title = f"{brand} {name}".strip() if brand else name
				await message.answer(
					f"🛍 {title}\n\n"
					f"💰 {int(price):,} ₽\n\n"
					f"Нажмите кнопку чтобы открыть товар 👇",
					reply_markup=InlineKeyboardMarkup(inline_keyboard=[
						[InlineKeyboardButton(text=f"Открыть в NEVO", web_app=WebAppInfo(url=product_url))],
					])
				)
			else:
				await message.answer(
					"Товар не найден.",
					reply_markup=get_main_menu()
				)
		except Exception as e:
			await message.answer("Ошибка открытия товара.", reply_markup=get_main_menu())
		return

	seller, seller_rows = get_canonical_seller(message.from_user.id)
	if seller:
		if seller["status"] == "active":
			await message.answer(
				f"👋 С возвращением, {seller['name']}!\n\n"
				f"🏪 Ваш магазин: {seller['shop_name']}\n"
				f"✅ Статус: Активен",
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
			f"👋 Привет, {message.from_user.first_name}!\n\n"
			"Добро пожаловать в Nevo 🛍\n"
			"Маркетплейс одежды и косметики в Telegram\n\n"
			"Нажмите кнопку ниже чтобы открыть магазин 👇",
			reply_markup=get_main_menu()
		)
# ===== РЕГИСТРАЦИЯ ПРОДАВЦА =====

@dp.message(F.text == "🏪 Стать продавцом")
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
		"🏪 Регистрация магазина в Nevo\n\n"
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

	# Проверка уникальности slug. Свою переиспользуемую запись не считаем конфликтом.
	existing_seller_id = str(data.get("existing_seller_id") or "").strip()
	slug_query = supabase.table("sellers").select("id").eq("slug", slug)
	if existing_seller_id:
		slug_query = slug_query.neq("id", existing_seller_id)
	slug_check = slug_query.execute()
	if slug_check.data:
		slug = f"{slug}-{message.from_user.id}"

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
	supabase.table("sellers").update({
		"plan": plan,
		"plan_expires_at": expires_at,
		"active": True
	}).eq("telegram_id", telegram_id).execute()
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
	supabase.table("sellers").delete().eq("telegram_id", telegram_id).execute()
	await bot.send_message(
		int(telegram_id),
		"❌ К сожалению, ваша заявка отклонена.\n"
		"Свяжитесь с поддержкой для уточнения причин."
	)
	await message.answer(f"❌ Продавец {telegram_id} отклонён!")

# ===== ПОДПИСКА =====
@dp.message(F.text == "📄 Моя подписка")
async def my_subscription(message: Message):
	await send_subscription_menu(message)

@dp.callback_query(lambda c: c.data.startswith("ym_check_"))
async def yoomoney_check(callback: CallbackQuery):
	parts = callback.data.split("_")
	plan = parts[2]
	if plan not in ('basic', 'pro'):
		await callback.answer()
		return
	user_id = str(callback.from_user.id)
	label = f"{plan}_{user_id}"
	async with aiohttp.ClientSession() as session:
		async with session.get(
			"https://yoomoney.ru/api/operation-history",
			headers={"Authorization": f"Bearer {YOOMONEY_SECRET}"},
			params={"label": label, "records": 5}
		) as resp:
			data = await resp.json()
	operations = data.get("operations", [])
	paid = any(op.get("status") == "success" for op in operations)
	if paid:
		expires_at = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
		supabase.table("sellers").update({
			"plan": plan,
			"plan_expires_at": expires_at,
			"active": True
		}).eq("telegram_id", user_id).execute()
		await callback.message.answer(
			f"🎉 Оплата подтверждена!\n\n"
			f"✅ Тариф {'Базовый' if plan == 'basic' else 'Pro'} активирован\n"
			f"📅 Действует 30 дней\n\n"
			f"Спасибо! 🙏"
		)
	else:
		await callback.message.answer(
			"⏳ Оплата ещё не поступила.\n\n"
			"Подождите пару минут и нажмите проверить снова."
		)
	await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("ym_"))
async def yoomoney_payment(callback: CallbackQuery):
	plan = callback.data.split("_")[1]
	if plan == "basic":
		amount = 150
		plan_name = "Базовый"
	else:
		amount = 390
		plan_name = "Pro"
	label = f"{plan}_{callback.from_user.id}"
	pay_url = (
		f"https://yoomoney.ru/quickpay/confirm.xml"
		f"?receiver={YOOMONEY_WALLET}"
		f"&quickpay-form=shop"
		f"&targets=Nevo+{plan_name}"
		f"&sum={amount}"
		f"&label={label}"
		f"&paymentType=AC"
	)
	await callback.message.answer(
		f"💳 Оплата через ЮMoney\n\n"
		f"Тариф: {plan_name}\n"
		f"Сумма: {amount}₽\n\n"
		f"Нажмите кнопку ниже для оплаты 👇\n"
		f"После оплаты нажмите ✅ Проверить оплату",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(text="💳 Оплатить", url=pay_url)],
			[InlineKeyboardButton(text="✅ Проверить оплату", callback_data=f"ym_check_{plan}_{callback.from_user.id}")],
		])
	)
	await callback.answer()

@dp.callback_query(lambda c: c.data == "subscribe_sbp")
async def subscribe_sbp(callback: CallbackQuery):
	result = supabase.table("sellers").select("*").eq("telegram_id", str(callback.from_user.id)).execute()
	seller = result.data[0] if result.data else None
	shop_name = seller['shop_name'] if seller else "Магазин"
	await callback.message.answer(
		f"📱 Оплата через СБП\n\n"
		f"Переведите нужную сумму по СБП:\n"
		f"📞 Номер: +7XXXXXXXXXX\n"
		f"🏦 Банк: Сбербанк\n\n"
		f"Тарифы:\n"
		f"• Базовый — 150 ₽/мес\n"
		f"• Pro — 390 ₽/мес\n\n"
		f"В комментарии к переводу укажите:\n"
		f"{shop_name} {callback.from_user.id}\n\n"
		f"После оплаты нажмите кнопку ниже 👇",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(text="✅ Я оплатил — Базовый", callback_data=f"sbp_paid_basic_{callback.from_user.id}")],
			[InlineKeyboardButton(text="✅ Я оплатил — Pro", callback_data=f"sbp_paid_pro_{callback.from_user.id}")],
		])
	)
	await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("sbp_paid_"))
async def sbp_paid(callback: CallbackQuery):
	parts = callback.data.split("_")
	plan = parts[2]
	user_id = str(callback.from_user.id)
	if plan not in ('basic', 'pro'):
		await callback.answer()
		return
	result = supabase.table("sellers").select("*").eq("telegram_id", user_id).execute()
	seller = result.data[0] if result.data else None
	shop_name = seller['shop_name'] if seller else "Неизвестный"
	await bot.send_message(
		ADMIN_CHAT_ID,
		f"💰 Запрос оплаты СБП!\n\n"
		f"👤 {callback.from_user.full_name}\n"
		f"🏪 Магазин: {shop_name}\n"
		f"📋 Тариф: {'Базовый 150₽' if plan == 'basic' else 'Pro 390₽'}\n"
		f"🆔 ID: {user_id}\n\n"
		f"Для активации после проверки оплаты:\n"
		f"/activate_{plan}_{user_id}"
	)
	await callback.message.answer(
		"✅ Заявка отправлена!\n\n"
		"Мы проверим оплату и активируем тариф в течение 1 часа."
	)
	await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("subscribe_"))
async def process_subscription(callback: CallbackQuery):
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

	period_name = "месяц" if billing_period == "monthly" else "год"
	await callback.message.answer_invoice(
		title=f"NEVO {offer['name']} — {period_name}",
		description=(
			f"Подписка NEVO {offer['name']} "
			f"на {offer['days']} дней"
		),
		payload=(
			f"sub_{plan}_{billing_period}_"
			f"{callback.from_user.id}"
		),
		currency="XTR",
		prices=[{
			"label": f"NEVO {offer['name']} / {period_name}",
			"amount": offer["stars"],
		}]
	)
	await callback.answer()

@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_query):
	await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@dp.message(F.successful_payment)
async def successful_payment(message: Message):
	payload = message.successful_payment.invoice_payload or ""
	parts = payload.split("_")
	if len(parts) >= 4:
		_, plan, billing_period, telegram_id = parts[:4]
	elif len(parts) >= 3:
		# Обратная совместимость со старыми счетами sub_basic_123
		_, plan, telegram_id = parts[:3]
		billing_period = "monthly"
	else:
		return

	if str(telegram_id) != str(message.from_user.id):
		return

	offer = SUBSCRIPTION_OFFERS.get((plan, billing_period))
	if not offer:
		return

	stars_paid = message.successful_payment.total_amount
	seller, _ = get_canonical_seller(message.from_user.id)
	if not seller:
		return

	now = datetime.now(timezone.utc)
	base_date = now
	current_expiry = seller.get("plan_expires_at")
	if current_expiry:
		try:
			parsed_expiry = datetime.fromisoformat(
				str(current_expiry).replace("Z", "+00:00")
			)
			if parsed_expiry.tzinfo is None:
				parsed_expiry = parsed_expiry.replace(tzinfo=timezone.utc)
			if parsed_expiry > now:
				base_date = parsed_expiry
		except (TypeError, ValueError):
			pass

	expires_at = (
		base_date + timedelta(days=offer["days"])
	).isoformat()

	supabase.table("sellers").update({
		"plan": plan,
		"plan_expires_at": expires_at,
		"stars_paid": stars_paid,
		"active": True,
	}).eq("id", seller["id"]).execute()

	period_text = "30 дней" if billing_period == "monthly" else "365 дней"
	await message.answer(
		f"🎉 Оплата прошла успешно!\n\n"
		f"✅ Тариф {offer['name']} активирован\n"
		f"📅 Добавлено: {period_text}\n\n"
		f"Спасибо за доверие! 🙏"
	)

@dp.message(F.text == "🛠 Супер Админ")
async def super_admin(message: Message):
	if message.from_user.id != ADMIN_CHAT_ID:
		return
	await message.answer(
		"👑 Супер Админ панель",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(text="🛠 Открыть Супер Админ", web_app=WebAppInfo(url="https://sella-chi.vercel.app/superadmin.html"))]
		])
	)

@dp.message(F.text == "⚙️ Моя админка")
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
			[InlineKeyboardButton(text="⚙️ Открыть управление", web_app=WebAppInfo(url=admin_url))]
		])
	)
# ===== ДРУГИЕ =====
@dp.message(F.text == "🔗 Моя ссылка")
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
			[InlineKeyboardButton(text="🛍 Открыть мой магазин", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
		])
	)
@dp.callback_query(lambda c: c.data.startswith("msg_seller_"))
async def msg_seller_start(callback: CallbackQuery, state: FSMContext):
	seller_id = callback.data.split("msg_seller_")[1]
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

	if not message.text:
		await message.answer("Отправьте текстовое сообщение.")
		return

	if len(message.text) > 1000:
		await message.answer("Сообщение слишком длинное. Максимум 1000 символов.")
		return

	buyer_username = f"@{message.from_user.username}" if message.from_user.username else f"id:{message.from_user.id}"

	await bot.send_message(
		int(seller_id),
		f"💬 Новое сообщение от покупателя!\n\n"
		f"👤 {message.from_user.full_name}\n"
		f"🆔 {buyer_username}\n\n"
		f"📝 {message.text}",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(
				text="↩️ Ответить покупателю",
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
			[InlineKeyboardButton(
				text="✍️ Ответить продавцу",
				callback_data=f"msg_seller_{message.from_user.id}"
			)]
		])
	)

	await message.answer("✅ Ответ отправлен покупателю!")
	await state.clear()

def _bot_order_is_cancelled(status):
	value = str(status or "").lower()
	return "отмен" in value or "cancel" in value


def _bot_restore_order_stock(order):
	items = order.get("items") or []
	product_ids = list({item.get("id") for item in items if item.get("id")})
	if not product_ids:
		return

	try:
		products = supabase.table("products").select("id, stock, size_stock").in_("id", product_ids).execute()
	except Exception as error:
		print(f"❌ restore stock fetch failed: {error}")
		return

	by_id = {str(product.get("id")): product for product in (products.data or [])}
	for item in items:
		product = by_id.get(str(item.get("id")))
		if not product:
			continue
		try:
			qty = max(0, int(item.get("qty") or 0))
		except (TypeError, ValueError):
			qty = 0
		if qty <= 0:
			continue

		size = str(item.get("size") or "").strip()
		size_stock = product.get("size_stock") if isinstance(product.get("size_stock"), dict) else None
		try:
			if size_stock and size and size in size_stock:
				updated = dict(size_stock)
				updated[size] = int(updated.get(size) or 0) + qty
				supabase.table("products").update({"size_stock": updated}).eq("id", item.get("id")).execute()
			else:
				stock = int(product.get("stock") or 0) + qty
				supabase.table("products").update({"stock": stock}).eq("id", item.get("id")).execute()
		except Exception as error:
			print(f"❌ restore stock failed for {item.get('id')}: {error}")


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
	order_check = supabase.table("orders").select("*").eq("id", order_id).eq("seller_id", seller_id).execute()
	if not order_check.data:
		await callback.answer("⛔ Это не ваш заказ")
		return
	order_snapshot = order_check.data[0]

	status_map = {
		"accepted": "✅ Принят",
		"assembly": "📦 В сборке",
		"shipped": "🚚 Отправлен",
		"ready": "🏪 Готов к выдаче",
		"done": "✔️ Выполнен",
		"cancelled": "❌ Отменён",
	}
	status_text = status_map.get(status, status)

	if status == "cancelled" and not _bot_order_is_cancelled(order_snapshot.get("status")):
		_bot_restore_order_stock(order_snapshot)

	supabase.table("orders").update({"status": status_text}).eq("id", order_id).execute()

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
				f"Спасибо что выбрали Nevo! 🙏\n\n"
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

		if buyer_id and status != "assembly":
			try:
				await bot.send_message(
					int(buyer_id),
					buyer_text,
					reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
						InlineKeyboardButton(text="📦 Мои покупки", web_app=WebAppInfo(url="https://sella-chi.vercel.app?page=orders"))
					]])
				)
			except Exception as e:
				print(f"❌ Не удалось отправить уведомление покупателю {buyer_id}: {e}")

	# Меняем клавиатуру по типу получения.
	delivery_method = (order_data.get("delivery_method") or "") if order_res.data else ""
	admin_url = f"https://sella-chi.vercel.app/admin.html?seller_id={seller_id}&tab=orders"
	open_admin_row = [InlineKeyboardButton(text="📋 Открыть заказы", web_app=WebAppInfo(url=admin_url))]
	cancel_row = [InlineKeyboardButton(text="❌ Отменить", callback_data=f"order_status_{order_id}_cancelled")]

	if status == "assembly":
		next_status_button = (
			InlineKeyboardButton(text="🏪 Готов к выдаче", callback_data=f"order_status_{order_id}_ready")
			if delivery_method == "pickup"
			else InlineKeyboardButton(text="🚚 Отправлен", callback_data=f"order_status_{order_id}_shipped")
		)
		next_rows = [[next_status_button], cancel_row, open_admin_row]
	elif status in {"ready", "shipped"}:
		next_rows = [[InlineKeyboardButton(text="✔️ Выполнен", callback_data=f"order_status_{order_id}_done")], cancel_row, open_admin_row]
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

@dp.message(F.text == "💬 Поддержка")
async def support(message: Message, state: FSMContext):
	await state.clear()
	await message.answer(
		"💬 Поддержка Nevo\n\n"
		"Опишите вашу проблему или вопрос — мы ответим в ближайшее время 👇",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(text="❌ Отмена", callback_data="support_cancel")]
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

	user = message.from_user
	username = f"@{user.username}" if user.username else f"id:{user.id}"

	# Определяем — продавец или покупатель
	seller_result = supabase.table("sellers").select("shop_name, plan").eq("telegram_id", str(user.id)).execute()
	if seller_result.data:
		seller = seller_result.data[0]
		role = f"🏪 Продавец — {seller['shop_name']} ({seller.get('plan', 'free')})"
	else:
		role = "🛒 Покупатель"

	await bot.send_message(
		ADMIN_CHAT_ID,
		f"🆘 Обращение в поддержку\n\n"
		f"👤 {user.full_name}\n"
		f"🔗 {username}\n"
		f"🆔 {user.id}\n"
		f"{role}\n\n"
		f"📝 {message.text}",
		reply_markup=InlineKeyboardMarkup(inline_keyboard=[
			[InlineKeyboardButton(
				text="↩️ Ответить",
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
			f"💬 Ответ от поддержки Nevo\n\n"
			f"{message.text}\n\n"
			f"Если остались вопросы — нажмите 💬 Поддержка"
		)
		await message.answer(f"✅ Ответ отправлен пользователю {user_id}!")
	except Exception as e:
		await message.answer(f"❌ Не удалось отправить: {e}")

	await state.clear()

@dp.message(F.text == "📦 Мои заказы")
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
			admin_url = f"https://sella-chi.vercel.app/admin.html?seller_id={seller['id']}&tab=orders"
			open_admin_row = [InlineKeyboardButton(text="📋 Открыть заказы", web_app=WebAppInfo(url=admin_url))]
			cancel_row = [InlineKeyboardButton(text="❌ Отменить", callback_data=f"order_status_{order['id']}_cancelled")]

			if status == "Новый":
				kb_rows = [[InlineKeyboardButton(text="📦 В сборку", callback_data=f"order_status_{order['id']}_assembly")], cancel_row, open_admin_row]
			elif status == "📦 В сборке":
				next_button = (
					InlineKeyboardButton(text="🏪 Готов к выдаче", callback_data=f"order_status_{order['id']}_ready")
					if delivery_method == "pickup"
					else InlineKeyboardButton(text="🚚 Отправлен", callback_data=f"order_status_{order['id']}_shipped")
				)
				kb_rows = [[next_button], cancel_row, open_admin_row]
			elif status in {"🚚 Отправлен", "🏪 Готов к выдаче"}:
				kb_rows = [[InlineKeyboardButton(text="✔️ Выполнен", callback_data=f"order_status_{order['id']}_done")], cancel_row, open_admin_row]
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
			"🛍 Ваши заказы и их статусы доступны в приложении Nevo 👇",
			reply_markup=InlineKeyboardMarkup(inline_keyboard=[
				[InlineKeyboardButton(text="📦 Мои заказы", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))]
			])
		)
async def check_new_products():
	while True:
		try:
			# Берём товары добавленные за последние 24 часа
			from datetime import datetime, timedelta, timezone
			since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
			new_products = supabase.table("products").select("id, name, price, seller_id, photo").gte("created_at", since).execute()
			
			for product in new_products.data or []:
				seller_id = product.get("seller_id")
				if not seller_id:
					continue
				# Ищем подписчиков магазина
				subs = supabase.table("shop_subscriptions").select("telegram_id").eq("seller_id", seller_id).execute()
				if not subs.data:
					continue
				# Берём название магазина
				seller = supabase.table("sellers").select("shop_name").eq("id", seller_id).execute()
				shop_name = seller.data[0]["shop_name"] if seller.data else "Магазин"
				
				for sub in subs.data or []:
					try:
						await bot.send_message(
							int(sub["telegram_id"]),
							f"🆕 Новый товар в магазине {shop_name}!\n\n"
							f"{product['name']}\n"
							f"{int(float(product['price'])):,} ₽\n\n"
							f"Откройте магазин чтобы посмотреть 👇",
							reply_markup=InlineKeyboardMarkup(inline_keyboard=[
								[InlineKeyboardButton(
									text="🛍 Открыть магазин",
									web_app=WebAppInfo(url="https://sella-chi.vercel.app")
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
			products = supabase.table("products").select("id, name, price, previous_price, seller_id, photo, price_drop_sent").execute()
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
				favs = supabase.table("favorites").select("telegram_id").eq("product_id", product["id"]).execute()
				recipients = favs.data or []
				sent_count = 0
				product_url = (
					f"https://sella-chi.vercel.app"
					f"?product={product['id']}&source=price_drop_fallback"
					f"#product_{product['id']}"
				)

				for fav in recipients:
					try:
						await bot.send_message(
							int(fav["telegram_id"]),
							f"🔥 Цена снижена на товар из избранного!\n\n"
							f"{product['name']}\n\n"
							f"Было: {int(float(prev)):,} ₽\n"
							f"Стало: {int(float(price)):,} ₽\n\n"
							f"Откройте карточку товара 👇",
							reply_markup=InlineKeyboardMarkup(inline_keyboard=[
								[InlineKeyboardButton(
									text="🛍 Открыть карточку",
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
					supabase.table("products").update(
						{"price_drop_sent": True}
					).eq("id", product["id"]).execute()
		except Exception as e:
			print(f"Price drop check error: {e}")
		await asyncio.sleep(3600)

async def check_subscriptions():
	while True:
		try:
			now = datetime.now(timezone.utc)
			soon = (now + timedelta(days=3)).isoformat()
			today = now.date().isoformat()

			# Истекают в ближайшие 3 дня — предупреждаем (не чаще 1 раза в день)
			expiring = supabase.table("sellers").select("*").neq("plan", "free").lte("plan_expires_at", soon).gte("plan_expires_at", now.isoformat()).execute()
			for seller in expiring.data or []:
				last = seller.get("subscription_expiring_notified_at", "")
				if last and last[:10] == today:
					continue
				expires = seller.get("plan_expires_at", "")[:10]
				plan_name = "Бизнес" if seller["plan"] == "basic" else "Pro"
				try:
					await bot.send_message(
						int(seller["telegram_id"]),
						f"⚠️ Ваша подписка {plan_name} истекает {expires}!\n\n"
						f"Продлите подписку чтобы не потерять доступ к товарам 👇",
						reply_markup=InlineKeyboardMarkup(inline_keyboard=[
							[InlineKeyboardButton(text="💎 Продлить подписку", callback_data="subscribe_basic_monthly" if seller["plan"] == "basic" else "subscribe_pro_monthly")],
						])
					)
					supabase.table("sellers").update({
						"subscription_expiring_notified_at": now.isoformat()
					}).eq("id", seller["id"]).execute()
				except:
					pass

			# Уже истекли — деактивируем и уведомляем (только один раз)
			expired = supabase.table("sellers").select("*").neq("plan", "free").eq("active", True).lt("plan_expires_at", now.isoformat()).execute()
			for seller in expired.data or []:
				supabase.table("sellers").update({
					"active": False,
					"subscription_expired_notified_at": now.isoformat()
				}).eq("id", seller["id"]).execute()
				try:
					await bot.send_message(
						int(seller["telegram_id"]),
						f"❌ Ваша подписка истекла!\n\n"
						f"Товары магазина скрыты от покупателей.\n"
						f"Продлите подписку чтобы восстановить доступ 👇",
						reply_markup=InlineKeyboardMarkup(inline_keyboard=[
							[InlineKeyboardButton(text="💎 Продлить подписку", callback_data="subscribe_basic_monthly" if seller["plan"] == "basic" else "subscribe_pro_monthly")],
						])
					)
				except:
					pass

		except Exception as e:
			print(f"Subscription check error: {e}")
		await asyncio.sleep(86400)

async def main():
	import sys
	import os
	import importlib.util
	sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
	from aiohttp import web
	_api_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api.py")
	_spec = importlib.util.spec_from_file_location("nevo_api", _api_path)
	api_module = importlib.util.module_from_spec(_spec)
	_spec.loader.exec_module(api_module)

	runner = web.AppRunner(api_module.app)
	await runner.setup()
	site = web.TCPSite(runner, '0.0.0.0', int(os.getenv("PORT", 80)))
	await site.start()
	print(f"API запущен на порту {os.getenv('PORT', 8080)} · build {BOT_BUILD}", flush=True)

	asyncio.create_task(check_subscriptions())
	asyncio.create_task(check_price_drops())
	asyncio.create_task(check_new_products())

	await bot.delete_webhook(drop_pending_updates=True)
	await dp.start_polling(
		bot,
		allowed_updates=dp.resolve_used_update_types()
	)

if __name__ == "__main__":
	import traceback
	try:
		asyncio.run(main())
	except Exception as e:
		print(f"FATAL ERROR: {e}", flush=True)
		traceback.print_exc()
		raise
