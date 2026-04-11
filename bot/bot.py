from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import asyncio
import os
from supabase import create_client

TOKEN = os.getenv("BOT_TOKEN", "...")
SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
ADMIN_CHAT_ID = 1459174454

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ===== СОСТОЯНИЯ =====
class SellerRegistration(StatesGroup):
    waiting_shop_name = State()
    waiting_description = State()
    waiting_phone = State()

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

def get_seller_menu(seller_id=None):
    admin_url = f"https://sella-chi.vercel.app/admin.html#seller_id={seller_id}" if seller_id else "https://sella-chi.vercel.app/admin.html"
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🛍 Открыть Nevo", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
            [KeyboardButton(text="⚙️ Моя админка", web_app=WebAppInfo(url=admin_url))],
            [KeyboardButton(text="📦 Мои заказы"), KeyboardButton(text="💬 Поддержка")]
        ],
        resize_keyboard=True
    )

# ===== СТАРТ =====
@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    
    # Проверяем есть ли продавец
    result = supabase.table("sellers").select("*").eq("telegram_id", str(message.from_user.id)).execute()
    
    if result.data:
        seller = result.data[0]
        if seller["status"] == "active":
            await message.answer(
                f"👋 С возвращением, {seller['name']}!\n\n"
                f"🏪 Ваш магазин: {seller['shop_name']}\n"
                f"✅ Статус: Активен",
                reply_markup=get_seller_menu(seller_id=result.data[0]['id'])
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
    # Проверяем не зарегистрирован ли уже
    result = supabase.table("sellers").select("*").eq("telegram_id", str(message.from_user.id)).execute()
    if result.data:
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
    await state.update_data(shop_name=message.text)
    await message.answer(
        f"Отлично! Название: {message.text}\n\n"
        "Теперь напишите короткое описание вашего магазина\n"
        "(что продаёте, для кого, чем отличаетесь):"
    )
    await state.set_state(SellerRegistration.waiting_description)

@dp.message(SellerRegistration.waiting_description)
async def process_description(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer(
        "Хорошо! Последний шаг.\n\n"
        "Введите ваш номер телефона для связи:\n"
        "(формат: +79991234567)"
    )
    await state.set_state(SellerRegistration.waiting_phone)

@dp.message(SellerRegistration.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    data = await state.get_data()
    
    # Сохраняем в Supabase
    seller_data = {
        "name": message.from_user.full_name,
        "shop_name": data["shop_name"],
        "description": data["description"],
        "telegram_id": str(message.from_user.id),
        "plan": "free",
        "status": "pending"
    }
    
    supabase.table("sellers").insert(seller_data).execute()
    
    # Уведомляем админа
    await bot.send_message(
        ADMIN_CHAT_ID,
        f"🆕 Новая заявка продавца!\n\n"
        f"👤 Имя: {message.from_user.full_name}\n"
        f"🏪 Магазин: {data['shop_name']}\n"
        f"📝 Описание: {data['description']}\n"
        f"📞 Телефон: {message.text}\n"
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
@dp.message(lambda m: m.text and m.text.startswith("/approve_"))
async def approve_seller(message: Message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    
    telegram_id = message.text.split("_")[1]
    supabase.table("sellers").update({"status": "active"}).eq("telegram_id", telegram_id).execute()
    
    await bot.send_message(
        int(telegram_id),
        "🎉 Ваш магазин одобрен!\n\n"
        "Теперь вы можете добавлять товары через админку.\n"
        "Нажмите /start чтобы начать."
    )
    await message.answer(f"✅ Продавец {telegram_id} одобрен!")

@dp.message(lambda m: m.text and m.text.startswith("/reject_"))
async def reject_seller(message: Message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    
    telegram_id = message.text.split("_")[1]
    supabase.table("sellers").update({"status": "rejected"}).eq("telegram_id", telegram_id).execute()
    
    await bot.send_message(
        int(telegram_id),
        "❌ К сожалению, ваша заявка отклонена.\n"
        "Свяжитесь с поддержкой для уточнения причин."
    )
    await message.answer(f"❌ Продавец {telegram_id} отклонён!")

# ===== ДРУГИЕ СООБЩЕНИЯ =====
@dp.message(F.text == "💬 Поддержка")
async def support(message: Message):
    await message.answer("Для связи с поддержкой: @nevo_support")

@dp.message(F.text == "📦 Мои заказы")
async def my_orders(message: Message):
    await message.answer("История заказов будет доступна в следующем обновлении 🔜")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())