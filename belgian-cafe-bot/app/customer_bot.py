"""Müştəri botu: Telegram-dan gələn mesajı OpenAI ilə cavablandırır, sifariş/rezervasiya yazır."""
import asyncio
import json
import logging
import time
from collections import defaultdict, deque
from datetime import date, datetime
from zoneinfo import ZoneInfo

from openai import AsyncOpenAI

from . import db, notifier
from . import telegram_api as tg
from .config import settings
from .logic import check_order, sanitize_history, strip_stock_replies

log = logging.getLogger("customer_bot")

_openai = AsyncOpenAI(api_key=settings.openai_api_key or "missing")
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
_hits: dict[str, deque] = defaultdict(deque)
_background: set[asyncio.Task] = set()

WEEKDAYS = ["bazar ertəsi", "çərşənbə axşamı", "çərşənbə", "cümə axşamı", "cümə", "şənbə", "bazar"]

TOOLS = [
    {"type": "function", "function": {
        "name": "get_menu_link",
        "description": "Müştəri menyuda nə olduğunu soruşanda və ya menyu linkini istəyəndə çağır.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_location_info",
        "description": "Müştəri məkanın harada yerləşdiyini, ünvanı və ya lokasiyanı soruşanda çağır.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "create_reservation",
        "description": "Müştəri ad, tarix, saat və adam sayını verib təsdiqləyəndən sonra masa rezervasiyası yaz.",
        "parameters": {"type": "object", "properties": {
            "customer_name": {"type": "string", "description": "Müştərinin adı"},
            "customer_phone": {"type": "string", "description": "Əlaqə nömrəsi (məcburi deyil)"},
            "date": {"type": "string", "description": "YYYY-MM-DD formatında tarix"},
            "time": {"type": "string", "description": "HH:MM formatında saat"},
            "guest_count": {"type": "integer", "description": "Adam sayı"}},
            "required": ["customer_name", "date", "time", "guest_count"]}}},
    {"type": "function", "function": {
        "name": "create_takeaway_order",
        "description": "Müştəri özünlə apar sifarişini və götürmə vaxtını təsdiqləyəndən sonra sifarişi yaz.",
        "parameters": {"type": "object", "properties": {
            "items": {"type": "array", "description": "Sifariş edilən məhsullar",
                      "items": {"type": "object", "properties": {
                          "name": {"type": "string", "description": "Menyudakı məhsulun adı"},
                          "quantity": {"type": "integer", "description": "Say"}},
                          "required": ["name", "quantity"]}},
            "pickup_time": {"type": "string", "description": "Müştərinin götürmə vaxtı"}},
            "required": ["items", "pickup_time"]}}},
    {"type": "function", "function": {
        "name": "request_human_agent",
        "description": "Müştəri canlı admin/işçi ilə danışmaq istəyəndə və ya bot kömək edə bilmədikdə çağır.",
        "parameters": {"type": "object", "properties": {
            "reason": {"type": "string", "description": "Ötürülmə səbəbi"}}, "required": ["reason"]}}},
]


def rate_limited(chat_id: str) -> bool:
    """Eyni müştəri dəqiqədə limitdən çox yazsa, OpenAI xərci artmasın deyə cavab verilmir."""
    now = time.monotonic()
    q = _hits[chat_id]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= settings.rate_limit_per_minute:
        return True
    q.append(now)
    return False


def build_system_prompt(business: dict, menu: list[dict]) -> str:
    available = [m for m in menu if m.get("is_available", True)]
    out_of_stock = [m["item_name"] for m in menu if not m.get("is_available", True) and m.get("item_name")]
    menu_text = "\n".join(
        f"- {m['item_name']}: {m.get('price')} AZN ({m.get('ingredients_and_tags') or ''})" for m in available
    )
    now = datetime.now(ZoneInfo(settings.timezone))
    return f"""Sən '{business.get('name')}' məkanının mehriban, qısa və dəqiq AI köməkçisisən.
Bu gün: {now.strftime('%Y-%m-%d')} ({WEEKDAYS[now.weekday()]}), saat {now.strftime('%H:%M')}.
Ünvan: {business.get('address') or 'Ünvan qeyd edilməyib'}
İş saatları: {business.get('working_hours') or 'İş saatları qeyd edilməyib'}
Menyu linki: {business.get('menu_url') or 'Menyu linki hələ əlavə edilməyib.'}
Lokasiya linki: {business.get('location_url') or 'Lokasiya linki qeyd edilməyib'}

Stokda olan menyu:
{menu_text or 'Hazırda aktiv məhsul siyahısı boşdur.'}

Hazırda stokda OLMAYAN məhsullar: {', '.join(out_of_stock) or 'yoxdur'}

Admin təlimatları (mütləq riayət et):
{business.get('custom_style_prompt') or 'Əlavə təlimat yoxdur.'}

Qaydalar:
- Məhsulun stok vəziyyətini YALNIZ yuxarıdakı cari siyahılardan götür. Söhbət tarixçəsində əvvəl "stokda yoxdur" deyilibsə belə, məhsul indi "Stokda olan menyu"dadırsa, mövcuddur. Köhnə cavabı təkrar etmə.
- Müştəri ilə Azərbaycan dilində, səmimi və konkret danış. Söhbət tarixçəsini nəzərə al.
- Sifarişlərdə "gəl-al" yox, həmişə "özünlə apar" de. Çatdırılma yoxdur.
- Menyuda nə olduğunu soruşanda get_menu_link, ünvanı soruşanda get_location_info alətini çağır.
- Allergen və pəhriz sualında menyudakı teqlərə bax; əmin deyilsənsə, admin ilə əlaqəni təklif et.
- Menyuda olmayan məhsulu uydurma.
- Sifariş üçün məhsulları, sayı və götürmə vaxtını dəqiqləşdir, müştəri təsdiqləyəndən sonra create_takeaway_order çağır. Qiyməti özün hesablama, alətin qaytardığı cəmi de.
- Rezervasiya üçün ad, tarix, saat və adam sayını dəqiqləşdir, təsdiqdən sonra create_reservation çağır. "Sabah", "cümə" kimi sözləri yuxarıdakı bugünkü tarixə görə çevir.
- Müştəri admin/işçi ilə danışmaq istəsə, request_human_agent çağır.
"""


async def _log_products(menu_names: list[str], user_text: str) -> None:
    """Müştərinin mesajında menyudan hansı məhsulların adı çəkildiyini tapıb analitika üçün yazır."""
    if not menu_names:
        return
    try:
        r = await _openai.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": (
                    "Aşağıda menyu siyahısı verilir. Müştəri mesajında hansı məhsullar adı çəkilərək, "
                    "sifariş verilərək və ya soruşularaq xatırlanıb? YALNIZ siyahıdakı adları, olduğu kimi, "
                    "JSON massivi şəklində qaytar. Məhsul yoxdursa [] qaytar. Başqa heç nə yazma.\n\nMenyu:\n"
                    + "\n".join(menu_names))},
                {"role": "user", "content": user_text},
            ],
            max_tokens=100, temperature=0)
        raw = (r.choices[0].message.content or "[]").replace("```json", "").replace("```", "").strip()
        found = json.loads(raw)
        valid = {n.lower(): n for n in menu_names}
        names = {valid[str(x).strip().lower()] for x in found if str(x).strip().lower() in valid} \
            if isinstance(found, list) else set()
        await db.log_products(sorted(names))
    except Exception:
        log.exception("Məhsul analitikası yazılmadı")


async def _run_tool(name: str, args: dict, ctx: dict) -> str:
    chat_id, business, menu = ctx["chat_id"], ctx["business"], ctx["menu"]

    if name == "get_menu_link":
        return f"Menyu linki: {business.get('menu_url') or 'hələ əlavə edilməyib'}"

    if name == "get_location_info":
        ctx["send_pin"] = True
        return (f"Ünvan: {business.get('address') or 'qeyd edilməyib'}. "
                f"Lokasiya linki: {business.get('location_url') or 'əlavə edilməyib'}.")

    if name == "create_reservation":
        try:
            day = date.fromisoformat(str(args["date"]))
            hh, mm = str(args["time"]).split(":")[:2]
            time_value = f"{int(hh):02d}:{int(mm):02d}"
            guests = int(args["guest_count"])
        except (KeyError, ValueError):
            return "Rezervasiya yazılmadı: tarix (YYYY-MM-DD), saat (HH:MM) və adam sayı düzgün deyil. Müştəridən dəqiqləşdir."
        today = datetime.now(ZoneInfo(settings.timezone)).date()
        if day < today:
            return "Rezervasiya yazılmadı: tarix keçmişdədir. Müştəridən düzgün tarix soruş."
        if guests < 1:
            return "Rezervasiya yazılmadı: adam sayı düzgün deyil."
        await db.insert_reservation(chat_id, str(args.get("customer_name", "")).strip(),
                                    str(args.get("customer_phone", "")).strip(), day.isoformat(), time_value, guests)
        return "Rezervasiya bazaya uğurla yazıldı."

    if name == "create_takeaway_order":
        order = check_order(args.get("items", []), menu)
        if order.unavailable:
            return f"Sifariş qeydə alınmadı: hal-hazırda stokda yoxdur: {', '.join(order.unavailable)}."
        if order.unknown:
            return f"Sifariş qeydə alınmadı: menyuda tapılmadı: {', '.join(order.unknown)}."
        if not order.lines:
            return "Sifariş qeydə alınmadı: məhsul göstərilməyib."
        await db.insert_order(chat_id, order.summary, str(args.get("pickup_time", "")), order.total)
        return f"Özünlə apar sifarişi qəbul edildi və admina göndərildi. Sifariş: {order.summary}. Cəmi: {order.total:.2f} AZN."

    if name == "request_human_agent":
        await db.set_takeover_by_chat(chat_id, True)
        await notifier.notify_admins(
            f"🙋 Müştəri admin ilə danışmaq istəyir\nMüştəri ID: {chat_id}\nSəbəb: {args.get('reason', '-')}\n\n"
            f"Cavab vermək üçün bu mesaja REPLY et. Botu geri qaytarmaq üçün düyməni bas.\n#{chat_id}",
            tg.inline_keyboard([[("🤖 Bota qaytar", f"ret:{chat_id}")]]))
        return "Bot bu müştəri üçün dayandırıldı və canlı əməkdaşa ötürüldü."

    return "Naməlum alət."


async def _answer(token: str, business: dict, chat_id: str, text: str, conv: dict) -> None:
    menu = await db.get_menu()
    history = sanitize_history(conv.get("messages"), settings.max_history)

    messages = ([{"role": "system", "content": build_system_prompt(business, menu)}]
                + strip_stock_replies(history) + [{"role": "user", "content": text}])

    response = await _openai.chat.completions.create(
        model=settings.openai_model, messages=messages, tools=TOOLS, tool_choice="auto")
    msg = response.choices[0].message
    ctx = {"chat_id": chat_id, "business": business, "menu": menu, "send_pin": False}

    if msg.tool_calls:
        messages.append({
            "role": "assistant", "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                           for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
                result = await _run_tool(tc.function.name, args, ctx)
            except Exception:
                log.exception("Alət xətası: %s", tc.function.name)
                result = "Əməliyyat zamanı texniki xəta oldu."
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
        second = await _openai.chat.completions.create(model=settings.openai_model, messages=messages)
        reply = second.choices[0].message.content or "Əməliyyat tamamlandı."
    else:
        reply = msg.content or "Sizə necə kömək edə bilərəm?"

    stored = (history + [{"role": "user", "content": text}, {"role": "assistant", "content": reply}])[-40:]
    await db.save_messages(chat_id, stored)
    await tg.send_message(token, chat_id, reply)

    if ctx["send_pin"] and business.get("latitude") is not None and business.get("longitude") is not None:
        await tg.send_location(token, chat_id, float(business["latitude"]), float(business["longitude"]))

    task = asyncio.create_task(_log_products([m["item_name"] for m in menu if m.get("item_name")], text))
    _background.add(task)
    task.add_done_callback(_background.discard)


async def process_message(token: str, chat_id: str, text: str, sender: str) -> None:
    business = await db.get_business()
    if not business or not business.get("is_bot_active", True):
        return

    conv = await db.get_or_create_conversation(chat_id)
    if conv.get("is_human_takeover"):
        # Bot susur; müştərinin mesajı adminə ötürülür, admin Telegram-da REPLY ilə cavab verir
        stored = sanitize_history(conv.get("messages"), 40) + [{"role": "user", "content": text}]
        await db.save_messages(chat_id, stored[-40:])
        await notifier.notify_admins(f"💬 {sender} (ID {chat_id}):\n{text}\n\n#{chat_id}",
                                     tg.inline_keyboard([[("🤖 Bota qaytar", f"ret:{chat_id}")]]))
        return

    try:
        await _answer(token, business, chat_id, text, conv)
    except Exception:
        log.exception("Müştəriyə cavab verilərkən xəta")
        await tg.send_message(token, chat_id, "Bağışlayın, bir texniki problem yarandı. Bir az sonra yenidən yazın.")


def make_handler(token: str):
    async def handle(update: dict) -> None:
        msg = update.get("message")
        if not msg or not isinstance(msg.get("text"), str):
            return
        chat = msg.get("chat", {})
        if chat.get("type") != "private":
            return
        chat_id = str(chat.get("id"))
        text = msg["text"].strip()
        if not text:
            return
        if text.startswith("/start"):
            text = "Salam"
        if rate_limited(chat_id):
            await tg.send_message(token, chat_id, "Çox tez yazırsınız, bir az gözləyin 🙏")
            return
        sender = (msg.get("from") or {}).get("first_name", "Müştəri")
        async with _locks[chat_id]:
            await process_message(token, chat_id, text, sender)
    return handle
