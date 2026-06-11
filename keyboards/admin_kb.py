from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from config import Status


def admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text="📊 Dashboard")],
        [KeyboardButton(text="📦 Yangi buyurtmalar"),
         KeyboardButton(text="💳 To'lov kutmoqda")],
        [KeyboardButton(text="🔍 To'lov tekshiruvi"),
         KeyboardButton(text="⏳ Jarayonda")],
        [KeyboardButton(text="✅ Bajarilganlar"),
         KeyboardButton(text="❌ Bekor qilinganlar")],
        [KeyboardButton(text="🔎 Qidirish"),
         KeyboardButton(text="📢 E'lon yuborish")],
        [KeyboardButton(text="⚙️ Sozlamalar")],
    ])


def order_detail_kb(order_id: int, status: str) -> InlineKeyboardMarkup:
    rows = []

    if status == Status.WAITING_PAYMENT:
        rows.append([
            InlineKeyboardButton(text="✅ To'lovni tasdiqlash",
                                 callback_data=f"adm_confirm_pay:{order_id}"),
            InlineKeyboardButton(text="❌ To'lovni rad etish",
                                 callback_data=f"adm_reject_pay:{order_id}"),
        ])

    if status in (Status.NEW, Status.PAYMENT_REVIEW):
        rows.append([
            InlineKeyboardButton(text="▶️ Jarayonga olish",
                                 callback_data=f"adm_progress:{order_id}"),
        ])

    if status == Status.IN_PROGRESS:
        rows.append([
            InlineKeyboardButton(text="📎 Tayyor fayl yuklash",
                                 callback_data=f"adm_upload:{order_id}"),
        ])

    rows.append([
        InlineKeyboardButton(text="💬 Xabar yuborish",
                             callback_data=f"adm_msg:{order_id}"),
        InlineKeyboardButton(text="💰 Narx belgilash",
                             callback_data=f"adm_price:{order_id}"),
    ])
    rows.append([
        InlineKeyboardButton(text="📝 Admin izoh",
                             callback_data=f"adm_note:{order_id}"),
        InlineKeyboardButton(text="❌ Bekor qilish",
                             callback_data=f"adm_cancel:{order_id}"),
    ])
    rows.append([
        InlineKeyboardButton(text="📜 Xabarlar tarixi",
                             callback_data=f"adm_history:{order_id}"),
        InlineKeyboardButton(text="📂 Fayllar",
                             callback_data=f"adm_files:{order_id}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_list_kb(services: list) -> InlineKeyboardMarkup:
    rows = []
    for s in services:
        status_icon = "✅" if s["is_active"] else "🔴"
        rows.append([InlineKeyboardButton(
            text=f"{status_icon} {s['service_name']} — {s['price']:,} so'm",
            callback_data=f"svc_edit:{s['service_key']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_edit_kb(service_key: str, is_active: int) -> InlineKeyboardMarkup:
    toggle_text = "🔴 O'chirish" if is_active else "✅ Yoqish"
    toggle_val  = 0 if is_active else 1
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Narxni o'zgartirish",
                              callback_data=f"svc_price:{service_key}")],
        [InlineKeyboardButton(text=toggle_text,
                              callback_data=f"svc_toggle:{service_key}:{toggle_val}")],
        [InlineKeyboardButton(text="🔙 Orqaga",
                              callback_data="svc_back")],
    ])


def confirm_kb(yes_data: str, no_data: str = "noop") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Ha", callback_data=yes_data),
        InlineKeyboardButton(text="❌ Yo'q", callback_data=no_data),
    ]])
