"""
All database access goes through this module.
Handlers must never write raw SQL — use these functions.
"""
from __future__ import annotations
from .db import db


# ── Users ──────────────────────────────────────────────────────────────────────

async def get_user(telegram_id: int):
    return await db.fetchone("SELECT * FROM users WHERE telegram_id=?", (telegram_id,))

async def create_user(telegram_id: int, username: str | None, full_name: str | None,
                      referral_code: str, referred_by: int | None = None):
    await db.execute(
        """INSERT OR IGNORE INTO users
           (telegram_id, username, full_name, referral_code, referred_by)
           VALUES (?,?,?,?,?)""",
        (telegram_id, username, full_name, referral_code, referred_by),
    )

async def increment_referrals(referral_code: str):
    await db.execute(
        "UPDATE users SET total_referrals = total_referrals + 1 WHERE referral_code=?",
        (referral_code,),
    )

async def get_all_users():
    return await db.fetchall(
        "SELECT * FROM users ORDER BY registered_at DESC"
    )

async def count_users() -> int:
    row = await db.fetchone("SELECT COUNT(*) as c FROM users")
    return row["c"] if row else 0


# ── Services ───────────────────────────────────────────────────────────────────

async def get_all_services():
    return await db.fetchall("SELECT * FROM services ORDER BY id")

async def get_active_services():
    return await db.fetchall("SELECT * FROM services WHERE is_active=1 ORDER BY id")

async def get_service(service_key: str):
    return await db.fetchone("SELECT * FROM services WHERE service_key=?", (service_key,))

async def update_service_price(service_key: str, price: int):
    await db.execute(
        "UPDATE services SET price=?, updated_at=CURRENT_TIMESTAMP WHERE service_key=?",
        (price, service_key),
    )

async def toggle_service(service_key: str, is_active: int):
    await db.execute(
        "UPDATE services SET is_active=? WHERE service_key=?",
        (is_active, service_key),
    )


# ── Orders ─────────────────────────────────────────────────────────────────────

async def create_order(
    user_id: int, telegram_id: int, username: str | None, full_name: str | None,
    service_key: str, service_name: str, order_price: int,
    description: str, status: str = "new",
) -> int:
    cur = await db.execute(
        """INSERT INTO orders
           (user_id, telegram_id, username, full_name, service_key, service_name,
            order_price, description, status)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (user_id, telegram_id, username, full_name, service_key, service_name,
         order_price, description, status),
    )
    return cur.lastrowid

async def get_order(order_id: int):
    return await db.fetchone("SELECT * FROM orders WHERE id=?", (order_id,))

async def get_orders_by_status(status: str):
    return await db.fetchall(
        "SELECT * FROM orders WHERE status=? ORDER BY created_at DESC",
        (status,),
    )

async def get_user_orders(telegram_id: int):
    return await db.fetchall(
        "SELECT * FROM orders WHERE telegram_id=? ORDER BY created_at DESC",
        (telegram_id,),
    )

async def update_order_status(order_id: int, status: str):
    extra = ", completed_at=CURRENT_TIMESTAMP" if status == "completed" else ""
    await db.execute(
        f"UPDATE orders SET status=?{extra} WHERE id=?",
        (status, order_id),
    )

async def update_order_payment_status(order_id: int, payment_status: str):
    await db.execute(
        "UPDATE orders SET payment_status=? WHERE id=?",
        (payment_status, order_id),
    )

async def set_admin_note(order_id: int, note: str):
    await db.execute("UPDATE orders SET admin_note=? WHERE id=?", (note, order_id))

async def set_order_price(order_id: int, price: int):
    await db.execute("UPDATE orders SET order_price=? WHERE id=?", (price, order_id))

async def search_orders(query: str):
    """Search by order_id, telegram_id, or username."""
    if query.isdigit():
        n = int(query)
        return await db.fetchall(
            "SELECT * FROM orders WHERE id=? OR telegram_id=? ORDER BY id DESC",
            (n, n),
        )
    return await db.fetchall(
        "SELECT * FROM orders WHERE username LIKE ? ORDER BY id DESC",
        (f"%{query}%",),
    )

async def count_orders_by_status(status: str) -> int:
    row = await db.fetchone("SELECT COUNT(*) as c FROM orders WHERE status=?", (status,))
    return row["c"] if row else 0

async def get_revenue() -> int:
    row = await db.fetchone(
        "SELECT COALESCE(SUM(order_price),0) as total FROM orders WHERE status='completed'"
    )
    return row["total"] if row else 0


# ── Order Files ────────────────────────────────────────────────────────────────

async def save_order_file(order_id: int, file_id: str, file_name: str | None):
    await db.execute(
        "INSERT INTO order_files (order_id, file_id, file_name) VALUES (?,?,?)",
        (order_id, file_id, file_name),
    )

async def get_order_files(order_id: int):
    return await db.fetchall(
        "SELECT * FROM order_files WHERE order_id=? ORDER BY uploaded_at",
        (order_id,),
    )


# ── Order Messages ─────────────────────────────────────────────────────────────

async def add_order_message(order_id: int, sender_role: str, sender_id: int, message: str):
    await db.execute(
        "INSERT INTO order_messages (order_id, sender_role, sender_id, message) VALUES (?,?,?,?)",
        (order_id, sender_role, sender_id, message),
    )

async def get_order_messages(order_id: int):
    return await db.fetchall(
        "SELECT * FROM order_messages WHERE order_id=? ORDER BY sent_at",
        (order_id,),
    )


# ── Payments ───────────────────────────────────────────────────────────────────

async def save_payment(order_id: int, screenshot_file_id: str):
    await db.execute(
        "INSERT INTO payments (order_id, screenshot_file_id) VALUES (?,?)",
        (order_id, screenshot_file_id),
    )

async def confirm_payment(order_id: int, admin_id: int):
    await db.execute(
        "UPDATE payments SET confirmed=1, confirmed_by=? WHERE order_id=?",
        (admin_id, order_id),
    )

async def get_payment(order_id: int):
    return await db.fetchone(
        "SELECT * FROM payments WHERE order_id=? ORDER BY created_at DESC LIMIT 1",
        (order_id,),
    )


async def get_user_by_code(referral_code: str):
    return await db.fetchone("SELECT * FROM users WHERE referral_code=?", (referral_code,))


async def save_order_file_with_path(order_id: int, file_id: str, file_name: str | None, local_path: str):
    """Save file record with both Telegram file_id and local disk path."""
    await db.execute(
        "INSERT INTO order_files (order_id, file_id, file_name, local_path) VALUES (?,?,?,?)",
        (order_id, file_id, file_name, local_path),
    )

async def get_order_files_with_path(order_id: int):
    return await db.fetchall(
        "SELECT * FROM order_files WHERE order_id=? ORDER BY uploaded_at",
        (order_id,),
    )
