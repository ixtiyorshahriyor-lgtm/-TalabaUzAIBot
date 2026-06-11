import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
ADMIN_IDS: list[int] = [
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
]
CARD_NUMBER: str = os.getenv("CARD_NUMBER", "8600 0000 0000 0000")

# Referral unlock (number of referrals needed for free service)
REFERRAL_UNLOCK: dict[str, int] = {
    "cv": 5,
    "pdf_word": 4,
    "photo_3x4": 5,
}

# Order status constants
class Status:
    NEW             = "new"
    WAITING_PAYMENT = "waiting_payment"
    PAYMENT_REVIEW  = "payment_review"
    IN_PROGRESS     = "in_progress"
    COMPLETED       = "completed"
    CANCELLED       = "cancelled"

STATUS_LABELS: dict[str, str] = {
    Status.NEW:             "🆕 Yangi",
    Status.WAITING_PAYMENT: "💳 To'lov kutilmoqda",
    Status.PAYMENT_REVIEW:  "🔍 To'lov tekshirilmoqda",
    Status.IN_PROGRESS:     "⏳ Jarayonda",
    Status.COMPLETED:       "✅ Bajarildi",
    Status.CANCELLED:       "❌ Bekor qilindi",
}

DASHBOARD_TOKEN: str = os.getenv("DASHBOARD_TOKEN", "change-me-secret")
DASHBOARD_HOST:  str = os.getenv("DASHBOARD_HOST", "0.0.0.0")
DASHBOARD_PORT:  int = int(os.getenv("DASHBOARD_PORT", "8080"))
