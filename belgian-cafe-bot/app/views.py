"""Admin botunda göstərilən mətnlər və düymələr (həm admin bot, həm notifier istifadə edir)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from . import telegram_api as tg
from .config import settings


def money(value) -> str:
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "0.00"


def local_time(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.astimezone(ZoneInfo(settings.timezone)).strftime("%d.%m %H:%M")
    except ValueError:
        return ""


def order_text(o: dict, status_note: str = "") -> str:
    text = (
        f"🛍 Özünlə apar sifarişi\n"
        f"👤 Müştəri ID: {o.get('customer_telegram_id', '')}\n"
        f"🧾 {o.get('items_summary', '')}\n"
        f"⏰ Götürmə vaxtı: {o.get('pickup_time', '')}\n"
        f"💰 {money(o.get('total_price'))} AZN"
    )
    return text + (f"\n\n{status_note}" if status_note else "")


def order_keyboard(order_id: str) -> dict:
    return tg.inline_keyboard([[("✅ Tamamlandı", f"oc:{order_id}"), ("❌ Ləğv et", f"ox:{order_id}")]])


def reservation_text(r: dict, status_note: str = "") -> str:
    time_value = str(r.get("reservation_time", ""))[:5]
    text = (
        f"🪑 Rezervasiya\n"
        f"👤 {r.get('customer_name', '')}  📞 {r.get('customer_phone') or '-'}\n"
        f"📅 {r.get('reservation_date', '')}  🕒 {time_value}\n"
        f"👥 {r.get('guest_count', '')} nəfər"
    )
    return text + (f"\n\n{status_note}" if status_note else "")


def reservation_keyboard(res_id: str) -> dict:
    return tg.inline_keyboard([[("❌ Rezervasiyanı ləğv et", f"rx:{res_id}")]])


def stock_text(item: dict) -> str:
    state = "✅ Stokda var" if item.get("is_available", True) else "⛔ Stokda yoxdur"
    return f"☕ {item.get('item_name', '')} — {money(item.get('price'))} AZN\n{state}"


def stock_keyboard(item: dict) -> dict:
    label = "⛔ Stokda yoxdur et" if item.get("is_available", True) else "✅ Stokda var et"
    return tg.inline_keyboard([[(label, f"st:{item['id']}")]])
