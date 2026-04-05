from aiogram import Bot, Dispatcher
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import Command
import asyncio

TOKEN = "8684273841:AAE-KmMYyiv7VqVlQfiSEwZaBco_HmssHtg"

bot = Bot(token=TOKEN)
dp = Dispatcher()

# Кнопки главного меню
menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="👗 Одежда"), KeyboardButton(text="💄 Косметика")],
        [KeyboardButton(text="🛒 Корзина"), KeyboardButton(text="📦 Мои заказы")]
    ],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "Добро пожаловать в Sella! 🛍\n\n"
        "Здесь вы найдёте одежду и косметику\n\n"
        "Выберите категорию:",
        reply_markup=menu
    )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())