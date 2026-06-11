from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text="🚀 Buyurtma berish")],
        [KeyboardButton(text="📋 Mening buyurtmalarim")],
        [KeyboardButton(text="👥 Do'stlarni taklif qilish")],
        [KeyboardButton(text="ℹ️ Yordam")],
    ])


def services_kb(services: list) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=s["service_name"])] for s in services]
    rows.append([KeyboardButton(text="🔙 Orqaga")])
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=rows)


def back_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text="🔙 Orqaga")]
    ])


def payment_kb(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ To'lov qildim — chek yuborish",
                              callback_data=f"send_receipt:{order_id}")],
        [InlineKeyboardButton(text="❌ Buyurtmani bekor qilish",
                              callback_data=f"user_cancel:{order_id}")],
    ])


def my_order_kb(order_id: int, has_file: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="💬 Xabar yuborish",
                              callback_data=f"user_msg:{order_id}")],
    ]
    if has_file:
        rows.append([InlineKeyboardButton(text="📥 Faylni ko'rish",
                                          callback_data=f"user_files:{order_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
