from config import STATUS_LABELS, Status


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def order_card(order) -> str:
    """Format a single order as a readable card."""
    lines = [
        f"🆔 Buyurtma <b>#{order['id']}</b>",
        f"👤 {order['full_name'] or '—'} (@{order['username'] or '—'})",
        f"📱 ID: <code>{order['telegram_id']}</code>",
        f"📄 Xizmat: {order['service_name']}",
        f"💰 Narx: <b>{order['order_price']:,} so'm</b>",
        f"📊 Holat: {status_label(order['status'])}",
        f"💳 To'lov: {'✅ Tasdiqlangan' if order['payment_status'] == 'paid' else '⏳ Kutilmoqda'}",
        f"🕐 Yaratilgan: {str(order['created_at'])[:16]}",
    ]
    if order['completed_at']:
        lines.append(f"✅ Bajarilgan: {str(order['completed_at'])[:16]}")
    if order['admin_note']:
        lines.append(f"📝 Izoh: {order['admin_note']}")
    if order['description']:
        lines.append(f"\n📋 Tavsif:\n{str(order['description'])[:300]}")
    return "\n".join(lines)


def short_order(order) -> str:
    return (
        f"#{order['id']} | {order['service_name']} | "
        f"{status_label(order['status'])} | @{order['username'] or '—'}"
    )
