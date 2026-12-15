"""Admin Telegram botu: düymə menyusu ilə sifariş/rezervasiya/stok idarəsi.
YALNIZ ADMIN_TELEGRAM_IDS siyahısındakı istifadəçilərə cavab verir, qalanlarını sakitcə yox sayır."""
import logging
import re

from . import actions, db, notifier, views
from . import telegram_api as tg
from .config import settings

log = logging.getLogger("admin_bot")

BTN_ORDERS = "📋 Sifarişlər"
BTN_RES = "🪑 Rezervasiyalar"
BTN_STOCK = "☕ Stok"
BTN_REPORT = "📊 Hesabat"
BTN_BOT = "🤖 Bot"

REPLY_TAG = re.compile(r"#(-?\d+)\s*$")


def is_admin(user_id) -> bool:
    return user_id in settings.admin_ids


def main_keyboard() -> dict:
    return tg.reply_keyboard([[BTN_ORDERS, BTN_RES], [BTN_STOCK, BTN_REPORT], [BTN_BOT]])


async def _send(chat_id, text: str, markup: dict | None = None):
    return await tg.send_message(settings.admin_bot_token, chat_id, text, markup)


async def show_orders(chat_id) -> None:
    orders = await db.open_orders(10)
    if not orders:
        await _send(chat_id, "Gözləyən sifariş yoxdur ✅")
        return
    for o in reversed(orders):
        await _send(chat_id, views.order_text(o), views.order_keyboard(o["id"]))


async def show_reservations(chat_id) -> None:
    items = await db.active_reservations(10)
    if not items:
        await _send(chat_id, "Aktiv rezervasiya yoxdur.")
        return
    for r in reversed(items):
        await _send(chat_id, views.reservation_text(r), views.reservation_keyboard(r["id"]))


async def show_stock(chat_id) -> None:
    menu = await db.get_menu()
    out = [m for m in menu if not m.get("is_available", True)]
    if out:
        await _send(chat_id, f"⛔ Hazırda stokda olmayanlar ({len(out)}):")
        for item in out[:10]:
            await _send(chat_id, views.stock_text(item), views.stock_keyboard(item))
    else:
        await _send(chat_id, "Hamısı stokdadır ✅")
    await _send(chat_id, "Stoku dəyişmək üçün məhsulun adını (və ya bir hissəsini) yaz. Məs: aeropress")


async def show_bot_status(chat_id) -> None:
    business = await db.get_business() or {}
    active = business.get("is_bot_active", True)
    label = "⏸ Botu dayandır" if active else "▶️ Botu aktivləşdir"
    await _send(chat_id, f"🤖 Müştəri botu: {'aktiv ✅' if active else 'dayandırılıb ⛔'}",
                tg.inline_keyboard([[(label, "bt:x")]]))


async def search_menu(chat_id, query: str) -> None:
    items = await db.search_menu(query)
    if not items:
        await _send(chat_id, f"'{query}' menyuda tapılmadı.")
        return
    for item in items:
        await _send(chat_id, views.stock_text(item), views.stock_keyboard(item))


async def reply_to_customer(admin_chat_id, customer_chat_id: str, text: str) -> None:
    business = await db.get_business() or {}
    token = business.get("telegram_bot_token")
    if not token:
        await _send(admin_chat_id, "Müştəri botunun tokeni tapılmadı.")
        return
    sent = await tg.send_message(token, customer_chat_id, text)
    if sent is None:
        await _send(admin_chat_id, "⚠️ Mesaj göndərilmədi.")
        return
    conv = await db.get_or_create_conversation(customer_chat_id)
    messages = list(conv.get("messages") or []) + [{"role": "assistant", "content": text}]
    await db.save_messages(customer_chat_id, messages[-40:])
    await _send(admin_chat_id, "✅ Müştəriyə göndərildi.")


async def on_message(msg: dict) -> None:
    user_id = (msg.get("from") or {}).get("id")
    if not is_admin(user_id):
        log.warning("İcazəsiz istifadəçi cəhdi: %s", user_id)
        return
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        return

    replied = msg.get("reply_to_message")
    if replied:
        match = REPLY_TAG.search(replied.get("text") or "")
        if match:
            await reply_to_customer(chat_id, match.group(1), text)
            return

    if text in ("/start", "/menu"):
        await _send(chat_id, "Salam! Admin panelinə xoş gəldin ☕\nAşağıdakı düymələrdən istifadə et.", main_keyboard())
    elif text == BTN_ORDERS:
        await show_orders(chat_id)
    elif text == BTN_RES:
        await show_reservations(chat_id)
    elif text == BTN_STOCK:
        await show_stock(chat_id)
    elif text == BTN_REPORT:
        await _send(chat_id, await notifier.build_summary())
    elif text == BTN_BOT:
        await show_bot_status(chat_id)
    else:
        await search_menu(chat_id, text)


async def on_callback(cb: dict) -> None:
    user_id = (cb.get("from") or {}).get("id")
    if not is_admin(user_id):
        log.warning("İcazəsiz callback cəhdi: %s", user_id)
        return

    token = settings.admin_bot_token
    message = cb.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    message_id = message.get("message_id")
    old_text = message.get("text") or ""
    action, _, arg = (cb.get("data") or "").partition(":")

    async def finish(note: str, new_text: str | None = None, markup: dict | None = None):
        await tg.answer_callback(token, cb["id"], note)
        if chat_id and message_id:
            await tg.edit_message(token, chat_id, message_id, new_text or f"{old_text}\n\n{note}", markup)

    if action in ("oc", "ox"):
        status, note = ("completed", "✅ Tamamlandı (müştəriyə xəbər verildi)") if action == "oc" \
            else ("cancelled", "❌ Ləğv edildi (müştəriyə xəbər verildi)")
        order = await actions.change_order_status(arg, status)
        await finish(note if order else "Sifariş tapılmadı")
    elif action == "rx":
        res = await actions.change_reservation_status(arg, "cancelled")
        await finish("❌ Ləğv edildi (müştəriyə xəbər verildi)" if res else "Rezervasiya tapılmadı")
    elif action == "st":
        item = await db.get_menu_item(arg)
        if not item:
            await finish("Məhsul tapılmadı")
            return
        new_state = not item.get("is_available", True)
        await db.update_menu_item(arg, {"is_available": new_state})
        item["is_available"] = new_state
        await finish("Yeniləndi", views.stock_text(item), views.stock_keyboard(item))
    elif action == "bt":
        business = await db.get_business() or {}
        new_state = not business.get("is_bot_active", True)
        await db.update_business({"is_bot_active": new_state})
        label = "⏸ Botu dayandır" if new_state else "▶️ Botu aktivləşdir"
        await finish("Yeniləndi", f"🤖 Müştəri botu: {'aktiv ✅' if new_state else 'dayandırılıb ⛔'}",
                     tg.inline_keyboard([[(label, "bt:x")]]))
    elif action == "ret":
        await db.set_takeover_by_chat(arg, False)
        await finish("🤖 Bota qaytarıldı")
    else:
        await tg.answer_callback(token, cb["id"], "")


async def handle_update(update: dict) -> None:
    if "callback_query" in update:
        await on_callback(update["callback_query"])
    elif "message" in update:
        await on_message(update["message"])
