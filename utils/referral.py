import random
import string
from config import REFERRAL_UNLOCK


def generate_code(telegram_id: int) -> str:
    tail = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    return f"REF{telegram_id}{tail}"


def referral_link(bot_username: str, code: str) -> str:
    return f"https://t.me/{bot_username}?start={code}"


async def is_unlocked(db_queries, user_db_id: int, service_key: str) -> bool:
    from database.db import db
    row = await db.fetchone("SELECT total_referrals FROM users WHERE id=?", (user_db_id,))
    if not row:
        return False
    needed = REFERRAL_UNLOCK.get(service_key, 99999)
    return row["total_referrals"] >= needed
