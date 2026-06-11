# 🎓 TalabaAI Bot — v2

Telegram bot for student academic services. Full order management system.

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in BOT_TOKEN, ADMIN_IDS, CARD_NUMBER
python bot.py
```

## Architecture

```
talabaai_bot/
├── bot.py                  # Entry point
├── config.py               # Env config + Status constants
├── database/
│   ├── db.py               # Connection + migrations (auto-runs on start)
│   └── queries.py          # All SQL — handlers never write raw SQL
├── handlers/
│   ├── user.py             # User flows
│   └── admin.py            # Admin panel
├── keyboards/
│   ├── user_kb.py
│   └── admin_kb.py
├── states/order_states.py  # FSM states
├── utils/
│   ├── helpers.py          # Formatting
│   └── referral.py         # Referral logic
└── middlewares/logging.py
```

## Key Design Decisions

### Order Delivery (Zero Wrong Delivery)
Every order stores `telegram_id` at creation time.
When admin uploads a file, the bot reads `order.telegram_id` from DB
and sends directly — no manual ID entry ever needed.

### Centralized Pricing
Prices live in the `services` table.
Admin Panel → ⚙️ Sozlamalar → tap any service → change price.
Existing orders are never affected (price is copied into `order_price` at creation).

### Order Communication
Every message is stored with `order_id` in `order_messages`.
User replies link to an order. Admin sees full thread per order.
Messages from different orders never mix.
