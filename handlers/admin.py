import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from config import ADMIN_IDS, Status, STATUS_LABELS
from database import queries as q
from keyboards.admin_kb import (
    admin_menu, order_detail_kb, service_list_kb, service_edit_kb, confirm_kb,
)
from states.order_states import AdminOrder, AdminBroadcast, AdminService, AdminSearch
from utils.helpers import order_card, short_order, status_label

logger = logging.getLogger(__name__)
router = Router()
router.message.filter(F.from_user.id.in_(set(ADMIN_IDS)))
router.callback_query.filter(F.from_user.id.in_(set(ADMIN_IDS)))


# ── Dashboard / entry ──────────────────────────────────────────────────────────

@router.message(Command("admin"))
@router.message(F.text == "📊 Dashboard")
async def dashboard(message: Message):
    total_users   = await q.count_users()
    total_orders  = await q.count_orders_by_status("all")  # special case below
    new_cnt       = await q.count_orders_by_status(Status.NEW)
    pay_cnt       = await q.count_orders_by_status(Status.WAITING_PAYMENT)
    review_cnt    = await q.count_orders_by_status(Status.PAYMENT_REVIEW)
    prog_cnt      = await q.count_orders_by_status(Status.IN_PROGRESS)
    done_cnt      = await q.count_orders_by_status(Status.COMPLETED)
    cancel_cnt    = await q.count_orders_by_status(Status.CANCELLED)
    revenue       = await q.get_revenue()

    # total_orders needs ALL
    from database.db import db
    row = await db.fetchone("SELECT COUNT(*) as c FROM orders")
    total_orders = row["c"] if row else 0

    text = (
        "📊 <b>Dashboard</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{total_users}</b>\n"
        f"📦 Jami buyurtmalar: <b>{total_orders}</b>\n\n"
        f"🆕 Yangi: <b>{new_cnt}</b>\n"
        f"💳 To'lov kutmoqda: <b>{pay_cnt}</b>\n"
        f"🔍 To'lov tekshiruvi: <b>{review_cnt}</b>\n"
        f"⏳ Jarayonda: <b>{prog_cnt}</b>\n"
        f"✅ Bajarildi: <b>{done_cnt}</b>\n"
        f"❌ Bekor: <b>{cancel_cnt}</b>\n\n"
        f"💵 Jami tushum: <b>{revenue:,} so'm</b>"
    )
    await message.answer(text, reply_markup=admin_menu(), parse_mode="HTML")


# ── Order list pages ───────────────────────────────────────────────────────────

async def _send_order_list(message: Message, status: str, title: str):
    orders = await q.get_orders_by_status(status)
    if not orders:
        await message.answer(f"📭 {title} yo'q.")
        return
    await message.answer(f"<b>{title} ({len(orders)})</b>", parse_mode="HTML")
    for order in orders[:15]:
        await message.answer(
            order_card(order),
            reply_markup=order_detail_kb(order["id"], order["status"]),
            parse_mode="HTML",
        )


@router.message(F.text == "📦 Yangi buyurtmalar")
async def show_new(message: Message):
    await _send_order_list(message, Status.NEW, "📦 Yangi buyurtmalar")


@router.message(F.text == "💳 To'lov kutmoqda")
async def show_waiting(message: Message):
    await _send_order_list(message, Status.WAITING_PAYMENT, "💳 To'lov kutmoqda")


@router.message(F.text == "🔍 To'lov tekshiruvi")
async def show_review(message: Message):
    await _send_order_list(message, Status.PAYMENT_REVIEW, "🔍 To'lov tekshiruvi")


@router.message(F.text == "⏳ Jarayonda")
async def show_progress(message: Message):
    await _send_order_list(message, Status.IN_PROGRESS, "⏳ Jarayonda")


@router.message(F.text == "✅ Bajarilganlar")
async def show_done(message: Message):
    await _send_order_list(message, Status.COMPLETED, "✅ Bajarilganlar")


@router.message(F.text == "❌ Bekor qilinganlar")
async def show_cancelled(message: Message):
    await _send_order_list(message, Status.CANCELLED, "❌ Bekor qilinganlar")


# ── Search ─────────────────────────────────────────────────────────────────────

@router.message(F.text == "🔎 Qidirish")
async def search_start(message: Message, state: FSMContext):
    await state.set_state(AdminSearch.enter_query)
    await message.answer("🔎 Buyurtma ID, Telegram ID yoki username kiriting:")


@router.message(AdminSearch.enter_query)
async def do_search(message: Message, state: FSMContext):
    await state.clear()
    orders = await q.search_orders(message.text.strip())
    if not orders:
        await message.answer("📭 Hech narsa topilmadi.", reply_markup=admin_menu())
        return
    await message.answer(f"🔎 Natijalar: {len(orders)}", parse_mode="HTML")
    for order in orders[:10]:
        await message.answer(
            order_card(order),
            reply_markup=order_detail_kb(order["id"], order["status"]),
            parse_mode="HTML",
        )


# ── Callback: confirm payment ──────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_confirm_pay:"))
async def confirm_pay(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order:
        await callback.answer("❌ Buyurtma topilmadi!", show_alert=True)
        return

    await q.update_order_status(order_id, Status.IN_PROGRESS)
    await q.update_order_payment_status(order_id, "paid")
    await q.confirm_payment(order_id, callback.from_user.id)
    await callback.message.edit_text(
        f"✅ To'lov tasdiqlandi — buyurtma #{order_id} jarayonga olindi.",
    )
    await callback.answer("✅ Tasdiqlandi")

    # Notify user
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"✅ <b>#{order_id}</b> buyurtmangiz to'lovi tasdiqlandi!\n"
            "⏳ Ish boshlandi. Tez orada tayyor bo'ladi.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning("Cannot notify user %s: %s", order["telegram_id"], e)


@router.callback_query(F.data.startswith("adm_reject_pay:"))
async def reject_pay(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order:
        await callback.answer("❌ Topilmadi!", show_alert=True)
        return
    await q.update_order_status(order_id, Status.WAITING_PAYMENT)
    await callback.message.edit_text(f"❌ #{order_id} to'lovi rad etildi.")
    await callback.answer("❌ Rad etildi")
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"❌ <b>#{order_id}</b> buyurtma to'lovi qabul qilinmadi.\n"
            "Iltimos, to'g'ri miqdorni o'tkazing va chekni qayta yuboring.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning("Cannot notify user: %s", e)


# ── Callback: move to in-progress ─────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_progress:"))
async def move_progress(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order:
        await callback.answer("❌ Topilmadi!", show_alert=True)
        return
    await q.update_order_status(order_id, Status.IN_PROGRESS)
    await callback.message.edit_text(
        order_card(await q.get_order(order_id)),
        reply_markup=order_detail_kb(order_id, Status.IN_PROGRESS),
        parse_mode="HTML",
    )
    await callback.answer("▶️ Jarayonga olindi")
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"⏳ <b>#{order_id}</b> buyurtmangiz ishlanmoqda!",
            parse_mode="HTML",
        )
    except Exception:
        pass


# ── Callback: upload completed file ───────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_upload:"))
async def upload_prompt(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    await state.update_data(order_id=order_id)
    await state.set_state(AdminOrder.upload_file)
    await callback.message.answer(
        f"📎 <b>#{order_id}</b> uchun tayyor faylni yuboring:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminOrder.upload_file)
async def receive_file(message: Message, state: FSMContext):
    if not message.document:
        await message.answer("❌ Iltimos, fayl (document) yuboring!")
        return

    data = await state.get_data()
    order_id = data["order_id"]
    order = await q.get_order(order_id)

    if not order:
        await message.answer("❌ Buyurtma topilmadi!")
        await state.clear()
        return

    file_id   = message.document.file_id
    file_name = message.document.file_name

    # 1. Save to disk (permanent archive)
    try:
        from utils.file_manager import save_admin_file
        local_path = await save_admin_file(message.bot, order_id, file_id, file_name)
    except Exception as e:
        logger.error("Disk save failed for order #%s: %s", order_id, e)
        local_path = None

    # 2. Save file_id + local_path to DB
    await q.save_order_file_with_path(order_id, file_id, file_name, local_path)
    await q.update_order_status(order_id, Status.COMPLETED)
    await state.clear()

    disk_note = f"\n💾 Disk: <code>{local_path}</code>" if local_path else "\n⚠️ Disk saqlashda xato!"
    await message.answer(
        f"✅ Fayl saqlandi. Buyurtma <b>#{order_id}</b> bajarildi.{disk_note}",
        reply_markup=admin_menu(),
        parse_mode="HTML",
    )

    # ★ CRITICAL: deliver file ONLY to the order owner using stored telegram_id
    owner_telegram_id = order["telegram_id"]
    logger.info(
        "Delivering file for order #%s to telegram_id=%s (@%s)",
        order_id, owner_telegram_id, order["username"],
    )
    try:
        await message.bot.send_document(
            owner_telegram_id,
            file_id,
            caption=(
                f"✅ <b>Buyurtma #{order_id} tayyor!</b>\n"
                f"📄 {order['service_name']}\n\n"
                "Agar savollaringiz bo'lsa, xabar yuboring."
            ),
            parse_mode="HTML",
        )
        logger.info("File delivered to user %s successfully.", owner_telegram_id)
    except Exception as e:
        logger.error(
            "DELIVERY FAILED for order #%s to user %s: %s",
            order_id, owner_telegram_id, e,
        )
        await message.answer(
            f"⚠️ Fayl foydalanuvchiga yetkazilmadi!\n"
            f"Telegram ID: <code>{owner_telegram_id}</code>\n"
            f"Xato: {e}",
            parse_mode="HTML",
        )


# ── Callback: send message to user ────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_msg:"))
async def admin_msg_prompt(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    await state.update_data(order_id=order_id)
    await state.set_state(AdminOrder.enter_message)
    await callback.message.answer(
        f"💬 <b>#{order_id}</b> buyurtma uchun xabar yozing:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminOrder.enter_message)
async def admin_msg_send(message: Message, state: FSMContext):
    data = await state.get_data()
    order_id = data["order_id"]
    order = await q.get_order(order_id)
    if not order:
        await message.answer("❌ Buyurtma topilmadi!")
        await state.clear()
        return

    await q.add_order_message(order_id, "admin", message.from_user.id, message.text)
    await state.clear()
    await message.answer("✅ Xabar saqlandi.", reply_markup=admin_menu())

    try:
        await message.bot.send_message(
            order["telegram_id"],
            f"💬 <b>Buyurtma #{order_id} bo'yicha xabar:</b>\n\n{message.text}",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning("Cannot send message to user %s: %s", order["telegram_id"], e)
        await message.answer(f"⚠️ Xabar foydalanuvchiga yetkazilmadi: {e}")


# ── Callback: set price ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_price:"))
async def set_price_prompt(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    await state.update_data(order_id=order_id)
    await state.set_state(AdminOrder.set_price)
    await callback.message.answer(
        f"💰 <b>#{order_id}</b> uchun yangi narxni kiriting (so'mda):",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminOrder.set_price)
async def set_price(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Faqat raqam kiriting!")
        return
    data = await state.get_data()
    order_id = data["order_id"]
    price = int(message.text)
    await q.set_order_price(order_id, price)
    await state.clear()
    order = await q.get_order(order_id)
    await message.answer(f"✅ #{order_id} narxi {price:,} so'm qilindi.", reply_markup=admin_menu())
    try:
        await message.bot.send_message(
            order["telegram_id"],
            f"💰 <b>Buyurtma #{order_id}</b> narxi yangilandi: <b>{price:,} so'm</b>",
            parse_mode="HTML",
        )
    except Exception:
        pass


# ── Callback: admin note ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_note:"))
async def set_note_prompt(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    await state.update_data(order_id=order_id)
    await state.set_state(AdminOrder.set_note)
    await callback.message.answer(f"📝 #{order_id} uchun izoh yozing:")
    await callback.answer()


@router.message(AdminOrder.set_note)
async def save_note(message: Message, state: FSMContext):
    data = await state.get_data()
    order_id = data["order_id"]
    await q.set_admin_note(order_id, message.text)
    await state.clear()
    await message.answer(f"✅ Izoh saqlandi.", reply_markup=admin_menu())


# ── Callback: cancel order ─────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_cancel:"))
async def admin_cancel_order(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order:
        await callback.answer("❌ Topilmadi!", show_alert=True)
        return
    await q.update_order_status(order_id, Status.CANCELLED)
    await callback.message.edit_text(f"❌ #{order_id} bekor qilindi.")
    await callback.answer("❌ Bekor qilindi")
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"❌ <b>Buyurtma #{order_id}</b> bekor qilindi.\nQo'shimcha ma'lumot uchun admin bilan bog'laning.",
            parse_mode="HTML",
        )
    except Exception:
        pass


# ── Callback: message history ──────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_history:"))
async def view_history(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    msgs = await q.get_order_messages(order_id)
    if not msgs:
        await callback.answer("📭 Xabarlar yo'q.", show_alert=True)
        return
    lines = [f"📜 <b>#{order_id} xabarlar tarixi</b>\n"]
    for m in msgs:
        role = "👤 User" if m["sender_role"] == "user" else "🔧 Admin"
        lines.append(f"<b>{role}</b> [{str(m['sent_at'])[:16]}]:\n{m['message']}\n")
    await callback.message.answer("\n".join(lines), parse_mode="HTML")
    await callback.answer()


# ── Callback: view files ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm_files:"))
async def view_files(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    files = await q.get_order_files(order_id)
    if not files:
        await callback.answer("📭 Fayllar yo'q.", show_alert=True)
        return
    for f in files:
        await callback.message.answer_document(
            f["file_id"],
            caption=f"📎 #{order_id} — {f['file_name'] or 'fayl'} ({str(f['uploaded_at'])[:10]})",
        )
    await callback.answer()


# ── Broadcast ──────────────────────────────────────────────────────────────────

@router.message(F.text == "📢 E'lon yuborish")
async def broadcast_start(message: Message, state: FSMContext):
    await state.set_state(AdminBroadcast.enter_text)
    await message.answer("📝 Barcha foydalanuvchilarga yuboriladigan xabarni kiriting:")


@router.message(AdminBroadcast.enter_text)
async def broadcast_send(message: Message, state: FSMContext):
    await state.clear()
    users = await q.get_all_users()
    sent, failed = 0, 0
    for user in users:
        try:
            await message.bot.send_message(user["telegram_id"], message.text)
            sent += 1
        except Exception:
            failed += 1
    await message.answer(
        f"📢 E'lon yuborildi!\n✅ Muvaffaqiyatli: {sent}\n❌ Xato: {failed}",
        reply_markup=admin_menu(),
    )


# ── Settings ───────────────────────────────────────────────────────────────────

@router.message(F.text == "⚙️ Sozlamalar")
async def settings_menu(message: Message):
    services = await q.get_all_services()
    await message.answer(
        "⚙️ <b>Xizmatlar va narxlar</b>\nO'zgartirmoqchi bo'lgan xizmatni tanlang:",
        reply_markup=service_list_kb(services),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("svc_edit:"))
async def svc_edit(callback: CallbackQuery):
    service_key = callback.data.split(":")[1]
    svc = await q.get_service(service_key)
    if not svc:
        await callback.answer("❌ Topilmadi!", show_alert=True)
        return
    await callback.message.edit_text(
        f"⚙️ <b>{svc['service_name']}</b>\n"
        f"💰 Joriy narx: <b>{svc['price']:,} so'm</b>\n"
        f"📊 Holat: {'✅ Faol' if svc['is_active'] else '🔴 Nofaol'}",
        reply_markup=service_edit_kb(service_key, svc["is_active"]),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("svc_price:"))
async def svc_price_prompt(callback: CallbackQuery, state: FSMContext):
    service_key = callback.data.split(":")[1]
    await state.update_data(service_key=service_key)
    await state.set_state(AdminService.set_price)
    svc = await q.get_service(service_key)
    await callback.message.answer(
        f"💰 <b>{svc['service_name']}</b> uchun yangi narxni kiriting (so'mda):\n"
        f"<i>Joriy: {svc['price']:,} so'm</i>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminService.set_price)
async def svc_price_save(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Faqat raqam kiriting!")
        return
    data = await state.get_data()
    service_key = data["service_key"]
    price = int(message.text)
    await q.update_service_price(service_key, price)
    await state.clear()
    svc = await q.get_service(service_key)
    await message.answer(
        f"✅ <b>{svc['service_name']}</b> narxi <b>{price:,} so'm</b> qilindi.\n"
        "⚠️ Bu narx faqat <b>yangi</b> buyurtmalarga ta'sir qiladi.",
        reply_markup=admin_menu(), parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("svc_toggle:"))
async def svc_toggle(callback: CallbackQuery):
    parts = callback.data.split(":")
    service_key = parts[1]
    new_val = int(parts[2])
    await q.toggle_service(service_key, new_val)
    svc = await q.get_service(service_key)
    state_text = "yoqildi ✅" if new_val == 1 else "o'chirildi 🔴"
    await callback.message.edit_text(
        f"<b>{svc['service_name']}</b> {state_text}.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "svc_back")
async def svc_back(callback: CallbackQuery):
    services = await q.get_all_services()
    await callback.message.edit_text(
        "⚙️ <b>Xizmatlar va narxlar</b>",
        reply_markup=service_list_kb(services),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()
