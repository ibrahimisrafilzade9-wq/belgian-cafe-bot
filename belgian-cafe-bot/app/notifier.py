"""Avtomatlaşdırmanın əsası: yeni sifariş/rezervasiya gələndə adminə Telegram mesajı,
hər gün müəyyən saatda gündəlik hesabat."""
import asyncio
import logging
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import db, views
from . import telegram_api as tg
from .config import settings

log = logging.getLogger("notifier")


async def notify_admins(text: str, reply_markup: dict | None = None) -> None:
    if not settings.admin_bot_enabled:
        return
    for admin_id in settings.admin_ids:
        await tg.send_message(settings.admin_bot_token, admin_id, text, reply_markup)


async def watch_new_items() -> None:
    """Hər N saniyədən bir bazanı yoxlayır; yeni sətir varsa adminə düymələrlə göndərir."""
    seen_orders: set[str] | None = None
    seen_res: set[str] | None = None
    while True:
        try:
            orders = await db.recent_orders(50)
            reservations = await db.recent_reservations(50)
            if seen_orders is None or seen_res is None:
                # ilk dövrədə köhnə qeydləri "görülmüş" say, yoxsa başlayanda hamısını göndərər
                seen_orders = {o["id"] for o in orders}
                seen_res = {r["id"] for r in reservations}
            else:
                for o in reversed(orders):
                    if o["id"] not in seen_orders:
                        seen_orders.add(o["id"])
                        await notify_admins("🔔 Yeni sifariş!\n\n" + views.order_text(o), views.order_keyboard(o["id"]))
                for r in reversed(reservations):
                    if r["id"] not in seen_res:
                        seen_res.add(r["id"])
                        await notify_admins("🔔 Yeni rezervasiya!\n\n" + views.reservation_text(r),
                                            views.reservation_keyboard(r["id"]))
        except Exception:
            log.exception("Yeni qeydlərin yoxlanması xətası")
        await asyncio.sleep(max(3, settings.notify_interval))


async def build_summary() -> str:
    since = db.start_of_today_utc_iso()
    orders = await db.orders_since(since)
    reservations = await db.reservations_since(since)
    logs = await db.list_question_logs(1000, since)

    by_status = Counter((o.get("status") or "new") for o in orders)
    revenue = sum(float(o.get("total_price") or 0) for o in orders if o.get("status") == "completed")
    active_res = [r for r in reservations if r.get("status") != "cancelled"]
    top = Counter(l.get("topic") for l in logs if l.get("topic")).most_common(5)

    today = datetime.now(ZoneInfo(settings.timezone)).strftime("%d.%m.%Y")
    lines = [
        f"📊 Gündəlik hesabat — {today}",
        "",
        f"🛍 Sifarişlər: {len(orders)} (tamamlanan: {by_status.get('completed', 0)}, "
        f"gözləyən: {by_status.get('new', 0) + by_status.get('pending', 0)}, "
        f"ləğv: {by_status.get('cancelled', 0)})",
        f"💰 Tamamlanan sifarişlərdən gəlir: {views.money(revenue)} AZN",
        f"🪑 Rezervasiyalar: {len(active_res)} aktiv",
    ]
    if top:
        lines += ["", "🔥 Ən çox maraqlanılan məhsullar:"]
        lines += [f"{i}. {name} — {count}" for i, (name, count) in enumerate(top, 1)]
    else:
        lines += ["", "Bu gün məhsul sorğusu qeydə alınmayıb."]
    return "\n".join(lines)


def _next_run(now: datetime, hhmm: str) -> datetime:
    try:
        hour, minute = (int(x) for x in hhmm.split(":"))
    except ValueError:
        hour, minute = 22, 0
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


async def daily_summary_loop() -> None:
    tz = ZoneInfo(settings.timezone)
    while True:
        now = datetime.now(tz)
        target = _next_run(now, settings.daily_summary_time)
        await asyncio.sleep((target - now).total_seconds())
        try:
            await notify_admins(await build_summary())
        except Exception:
            log.exception("Gündəlik hesabat göndərilmədi")
