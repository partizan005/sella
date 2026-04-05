from aiogram import Bot, Dispatcher
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
from aiogram.filters import Command
import asyncio

TOKEN = "8684273841:AAE-KmMYyiv7VqVlQfiSEwZaBco_HmssHtg"

bot = Bot(token=TOKEN)
dp = Dispatcher()

# Кнопки главного меню
menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🛍 Открыть Nevo", web_app=WebAppInfo(url="https://sella-chi.vercel.app"))],
        [KeyboardButton(text="⚙️ Админка", web_app=WebAppInfo(url="https://sella-chi.vercel.app/admin.html"))],
        [KeyboardButton(text="📦 Мои заказы"), KeyboardButton(text="💬 Поддержка")]
    ],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n\n"
        "Добро пожаловать в Nevo 🛍\n"
        "Магазин одежды и косметики прямо в Telegram\n\n"
        "Нажмите кнопку ниже чтобы открыть магазин 👇",
        reply_markup=menu
    )

@dp.message()
async def handle_message(message: Message):
    if message.text == "💬 Поддержка":
        await message.answer("Для связи с поддержкой напишите @partizan77705")
    elif message.text == "📦 Мои заказы":
        await message.answer("История заказов будет доступна в следующем обновлении 🔜")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())