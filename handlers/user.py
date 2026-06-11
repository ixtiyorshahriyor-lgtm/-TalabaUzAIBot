import logging
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from config import CARD_NUMBER, ADMIN_IDS, Status
from database import queries as q
from keyboards.user_kb import main_menu, services_kb, back_kb, payment_kb, my_order_kb
from states.order_states import UserOrder, UserMsg
from utils.helpers import status_label, order_card, short_order
from utils.referral import generate_code, referral_link, is_unlocked

logger = logging.getLogger(__name__)
router = Router()


# ── /start ─────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    args = message.text.split(maxsplit=1)
    ref_arg = args[1].strip() if len(args) > 1 else None

    user = await q.get_user(message.from_user.id)
    if not user:
        code = generate_code(message.from_user.id)
        referred_by = None
        if ref_arg and ref_arg.startswith("REF"):
            referrer = await q.get_user_by_code(ref_arg)
            if referrer and referrer["telegram_id"] != message.from_user.id:
                referred_by = referrer["id"]
                await q.increment_referrals(ref_arg)
        await q.create_user(
            message.from_user.id, message.from_user.username,
            message.from_user.full_name, code, referred_by,
        )
        welcome = (
            f"👋 Assalomu alaykum, <b>{message.from_user.full_name}</b>!\n\n"
            "🎓 <b>TalabaAI</b> botiga xush kelibsiz!\n\n"
            "📚 Mening xizmatlarim:\n"
            "• CV / Rezyume\n• PPT Taqdimot\n• Referat\n"
            "• Mustaqil ish\n• Word / PDF\n• 3×4 Rasm\n• Excel\n\n"
            "🚀 Boshlash uchun <b>Buyurtma berish</b> tugmasini bosing!"
        )
    else:
        welcome = "🏠 <b>Bosh menyu</b>"

    await message.answer(welcome, reply_markup=main_menu(), parse_mode="HTML")


# ── New order flow ─────────────────────────────────────────────────────────────

@router.message(F.text == "🚀 Buyurtma berish")
async def start_order(message: Message, state: FSMContext):
    services = await q.get_active_services()
    if not services:
        await message.answer("⚠️ Hozirda faol xizmatlar yo'q. Keyinroq urinib ko'ring.")
        return
    await state.set_state(UserOrder.choose_service)
    await message.answer(
        "📋 Xizmat turini tanlang:",
        reply_markup=services_kb(services),
    )


@router.message(UserOrder.choose_service)
async def choose_service(message: Message, state: FSMContext):
    if message.text == "🔙 Orqaga":
        await state.clear()
        await message.answer("🏠 Bosh menyu", reply_markup=main_menu())
        return

    services = await q.get_active_services()
    svc = next((s for s in services if s["service_name"] == message.text), None)
    if not svc:
        await message.answer("❌ Iltimos, ro'yxatdan xizmat tanlang.")
        return

    await state.update_data(service_key=svc["service_key"],
                            service_name=svc["service_name"],
                            service_price=svc["price"])
    await state.set_state(UserOrder.enter_description)
    await message.answer(
        f"<b>{svc['service_name']}</b> tanlandi.\n\n"
        "📝 Buyurtma tafsilotlarini kiriting:\n"
        "<i>(mavzu, hajm, muddati va boshqa muhim ma'lumotlar)</i>",
        reply_markup=back_kb(),
        parse_mode="HTML",
    )


@router.message(UserOrder.enter_description)
async def enter_description(message: Message, state: FSMContext):
    if message.text == "🔙 Orqaga":
        services = await q.get_active_services()
        await state.set_state(UserOrder.choose_service)
        await message.answer("📋 Xizmat turini tanlang:", reply_markup=services_kb(services))
        return

    if not message.text or len(message.text.strip()) < 5:
        await message.answer("❌ Iltimos, to'liqroq tavsif kiriting (kamida 5 belgi).")
        return

    data = await state.update_data(description=message.text.strip())
    user = await q.get_user(message.from_user.id)

    # Check referral unlock (free service)
    free = await is_unlocked(None, user["id"], data["service_key"])
    price = 0 if free else data["service_price"]

    order_id = await q.create_order(
        user_id=user["id"],
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        service_key=data["service_key"],
        service_name=data["service_name"],
        order_price=price,
        description=data["description"],
        status=Status.IN_PROGRESS if free else Status.WAITING_PAYMENT,
    )
    await state.clear()

    if free:
        await message.answer(
            f"✅ Buyurtma <b>#{order_id}</b> qabul qilindi!\n"
            f"🎁 Referral bonusi — <b>bepul!</b>\n\n"
            "⏳ Tez orada ishlanadi. Xabar beramiz.",
            reply_markup=main_menu(), parse_mode="HTML",
        )
    else:
        await message.answer(
            f"✅ Buyurtma <b>#{order_id}</b> yaratildi!\n\n"
            f"💰 Narxi: <b>{price:,} so'm</b>\n"
            f"💳 Karta raqami:\n<code>{CARD_NUMBER}</code>\n\n"
            "📸 To'lovni amalga oshirib, quyidagi tugmani bosing:",
            reply_markup=payment_kb(order_id),
            parse_mode="HTML",
        )

    # Notify admins
    order = await q.get_order(order_id)
    notif = (
        f"🆕 <b>Yangi buyurtma #{order_id}</b>\n"
        f"👤 {message.from_user.full_name} (@{message.from_user.username})\n"
        f"📱 ID: <code>{message.from_user.id}</code>\n"
        f"📄 {data['service_name']}\n"
        f"💰 {price:,} so'm\n"
        f"📝 {data['description'][:200]}"
    )
    for aid in ADMIN_IDS:
        try:
            await message.bot.send_message(aid, notif, parse_mode="HTML")
        except Exception:
            pass


# ── Payment receipt ────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("send_receipt:"))
async def prompt_receipt(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order or order["telegram_id"] != callback.from_user.id:
        await callback.answer("❌ Buyurtma topilmadi!", show_alert=True)
        return
    await state.update_data(order_id=order_id)
    await state.set_state(UserOrder.upload_payment)
    await callback.message.answer(
        "📸 To'lov chekini (screenshot) yuboring:",
        reply_markup=back_kb(),
    )
    await callback.answer()


@router.message(UserOrder.upload_payment)
async def receive_receipt(message: Message, state: FSMContext):
    if message.text == "🔙 Orqaga":
        await state.clear()
        await message.answer("🏠 Bosh menyu", reply_markup=main_menu())
        return

    if not message.photo:
        await message.answer("❌ Iltimos, rasm (screenshot) yuboring!")
        return

    data = await state.get_data()
    order_id = data["order_id"]
    file_id = message.photo[-1].file_id

    # Save screenshot to disk archive
    try:
        from utils.file_manager import save_user_file
        await save_user_file(message.bot, order_id, file_id, f"payment_{order_id}.jpg")
    except Exception as e:
        logger.warning("Could not save receipt to disk for order #%s: %s", order_id, e)

    await q.save_payment(order_id, file_id)
    await q.update_order_status(order_id, Status.PAYMENT_REVIEW)
    await state.clear()

    await message.answer(
        "✅ Chek qabul qilindi! Admin tekshirgandan so'ng ishga tushiladi.\n"
        "📢 Natija haqida xabar beramiz.",
        reply_markup=main_menu(),
    )

    # Forward receipt to admins
    order = await q.get_order(order_id)
    caption = (
        f"💳 <b>To'lov cheki — #{order_id}</b>\n"
        f"👤 {order['full_name']} (@{order['username']})\n"
        f"📱 <code>{order['telegram_id']}</code>\n"
        f"📄 {order['service_name']}\n"
        f"💰 {order['order_price']:,} so'm"
    )
    from keyboards.admin_kb import order_detail_kb
    for aid in ADMIN_IDS:
        try:
            await message.bot.send_photo(aid, file_id, caption=caption, parse_mode="HTML")
            await message.bot.send_message(
                aid,
                f"👆 Yuqoridagi to'lov — buyurtma #{order_id}",
                reply_markup=order_detail_kb(order_id, Status.PAYMENT_REVIEW),
            )
        except Exception:
            pass


# ── User cancel ────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("user_cancel:"))
async def user_cancel_order(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order or order["telegram_id"] != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    if order["status"] not in (Status.NEW, Status.WAITING_PAYMENT):
        await callback.answer("⚠️ Bu bosqichda bekor qilib bo'lmaydi!", show_alert=True)
        return
    await q.update_order_status(order_id, Status.CANCELLED)
    await callback.message.edit_text(f"❌ Buyurtma #{order_id} bekor qilindi.")
    await callback.answer()


# ── My orders ──────────────────────────────────────────────────────────────────

@router.message(F.text == "📋 Mening buyurtmalarim")
async def my_orders(message: Message):
    orders = await q.get_user_orders(message.from_user.id)
    if not orders:
        await message.answer("📭 Sizda hali buyurtmalar yo'q.", reply_markup=main_menu())
        return
    await message.answer("📋 <b>Sizning buyurtmalaringiz:</b>", parse_mode="HTML")
    for order in orders[:10]:
        files = await q.get_order_files(order["id"])
        await message.answer(
            order_card(order),
            reply_markup=my_order_kb(order["id"], has_file=bool(files)),
            parse_mode="HTML",
        )


# ── User → order message ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("user_msg:"))
async def user_msg_start(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order or order["telegram_id"] != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    await state.update_data(order_id=order_id)
    await state.set_state(UserMsg.enter_message)
    await callback.message.answer(
        f"💬 <b>#{order_id}</b> buyurtma bo'yicha xabar yozing:",
        reply_markup=back_kb(), parse_mode="HTML",
    )
    await callback.answer()


@router.message(UserMsg.enter_message)
async def user_msg_send(message: Message, state: FSMContext):
    if message.text == "🔙 Orqaga":
        await state.clear()
        await message.answer("🏠 Bosh menyu", reply_markup=main_menu())
        return

    data = await state.get_data()
    order_id = data["order_id"]
    await q.add_order_message(order_id, "user", message.from_user.id, message.text)
    await state.clear()
    await message.answer("✅ Xabar yuborildi.", reply_markup=main_menu())

    # Forward to admins
    order = await q.get_order(order_id)
    notif = (
        f"💬 <b>Foydalanuvchi xabari — #{order_id}</b>\n"
        f"👤 @{order['username']} | {order['full_name']}\n\n"
        f"{message.text}"
    )
    for aid in ADMIN_IDS:
        try:
            await message.bot.send_message(aid, notif, parse_mode="HTML")
        except Exception:
            pass


# ── User files ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("user_files:"))
async def user_view_files(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    order = await q.get_order(order_id)
    if not order or order["telegram_id"] != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    files = await q.get_order_files(order_id)
    if not files:
        await callback.answer("📭 Hali fayl yuklanmagan.", show_alert=True)
        return
    for f in files:
        await callback.message.answer_document(
            f["file_id"],
            caption=f"📎 Buyurtma #{order_id} — {f['file_name'] or 'fayl'}",
        )
    await callback.answer()


# ── Referral info ──────────────────────────────────────────────────────────────

@router.message(F.text == "👥 Do'stlarni taklif qilish")
async def referral_info(message: Message):
    user = await q.get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Avval /start ni bosing.")
        return
    me = await message.bot.get_me()
    link = referral_link(me.username, user["referral_code"])
    await message.answer(
        "👥 <b>Referral tizimi</b>\n\n"
        f"🔗 Sizning havolangiz:\n<code>{link}</code>\n\n"
        f"📊 Jalb qilingan do'stlar: <b>{user['total_referrals']}</b>\n\n"
        "🎁 Bepul xizmatlar:\n"
        "• 📄 CV / Rezyume — 5 ta do'st\n"
        "• 🔄 PDF ↔ Word — 4 ta do'st\n"
        "• 🖼️ 3×4 Rasm — 5 ta do'st",
        parse_mode="HTML", reply_markup=main_menu(),
    )


# ── Help ───────────────────────────────────────────────────────────────────────

@router.message(F.text == "ℹ️ Yordam")
async def help_msg(message: Message):
    await message.answer(
        "ℹ️ <b>Yordam</b>\n\n"
        "Buyurtma berish uchun <b>Buyurtma berish</b> tugmasini bosing.\n"
        "To'lovni amalga oshirib, chekni yuboring.\n"
        "Admin tekshirgandan so'ng ish boshlanadi.\n\n"
        "Savollar bo'lsa, admin bilan bog'laning.",
        parse_mode="HTML", reply_markup=main_menu(),
    )
