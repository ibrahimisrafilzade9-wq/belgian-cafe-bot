"""Həm admin bot, həm masaüstü panel eyni əməliyyatları buradan edir.
Status dəyişəndə müştəriyə avtomatik Telegram mesajı gedir."""
import logging

from . import db
from . import telegram_api as tg

log = logging.getLogger("actions")

ORDER_MESSAGES = {
    "completed": "✅ Sifarişiniz hazırdır! Götürə bilərsiniz. ☕",
    "cancelled": "Bağışlayın, sifarişiniz ləğv edildi. Ətraflı məlumat üçün bizimlə əlaqə saxlaya bilərsiniz.",
}
RESERVATION_MESSAGES = {
    "cancelled": "Rezervasiyanız ləğv edildi. Yeni rezervasiya üçün bizə yaza bilərsiniz.",
}


async def notify_customer(chat_id, text: str) -> None:
    try:
        business = await db.get_business()
        token = (business or {}).get("telegram_bot_token")
        if token and chat_id:
            await tg.send_message(token, chat_id, text)
    except Exception:
        log.exception("Müştəriyə bildiriş göndərilmədi")


async def change_order_status(order_id: str, status: str) -> dict | None:
    order = await db.update_order_status(order_id, status)
    if order and status in ORDER_MESSAGES:
        await notify_customer(order.get("customer_telegram_id"), ORDER_MESSAGES[status])
    return order


async def change_reservation_status(res_id: str, status: str) -> dict | None:
    res = await db.update_reservation_status(res_id, status)
    if res and status in RESERVATION_MESSAGES:
        await notify_customer(res.get("customer_telegram_id"), RESERVATION_MESSAGES[status])
    return res
