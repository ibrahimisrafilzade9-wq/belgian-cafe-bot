"""Supabase ilə bütün əlaqə burdan keçir.
supabase-py sinxrondur, ona görə hər funksiya ayrı thread-də işləyir (@threaded),
beləliklə botlar bir-birini gözləmir."""
import asyncio
import functools
from datetime import datetime, time
from zoneinfo import ZoneInfo

from supabase import Client, create_client

from .config import settings

_client: Client | None = None


def sb() -> Client:
    global _client
    if _client is None:
        _client = create_client(settings.supabase_url, settings.supabase_key)
    return _client


def threaded(fn):
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        return await asyncio.to_thread(fn, *args, **kwargs)
    return wrapper


def _bid() -> str:
    return settings.business_id


# ---------------- Biznes ----------------
@threaded
def get_business() -> dict | None:
    r = sb().table("businesses").select("*").eq("id", _bid()).limit(1).execute()
    return r.data[0] if r.data else None


@threaded
def update_business(updates: dict) -> list[dict]:
    r = sb().table("businesses").update(updates).eq("id", _bid()).execute()
    return r.data or []


# ---------------- Menyu ----------------
@threaded
def get_menu() -> list[dict]:
    r = sb().table("menu_items").select("*").eq("business_id", _bid()).execute()
    return r.data or []


@threaded
def search_menu(query: str, limit: int = 8) -> list[dict]:
    r = (sb().table("menu_items").select("*").eq("business_id", _bid())
         .ilike("item_name", f"%{query}%").order("item_name").limit(limit).execute())
    return r.data or []


@threaded
def get_menu_item(item_id: str) -> dict | None:
    r = sb().table("menu_items").select("*").eq("id", item_id).eq("business_id", _bid()).limit(1).execute()
    return r.data[0] if r.data else None


@threaded
def create_menu_item(data: dict) -> list[dict]:
    data = {**data, "business_id": _bid()}
    return sb().table("menu_items").insert(data).execute().data or []


@threaded
def update_menu_item(item_id: str, updates: dict) -> list[dict]:
    r = sb().table("menu_items").update(updates).eq("id", item_id).eq("business_id", _bid()).execute()
    return r.data or []


@threaded
def delete_menu_item(item_id: str) -> None:
    sb().table("menu_items").delete().eq("id", item_id).eq("business_id", _bid()).execute()


# ---------------- Sifarişlər ----------------
@threaded
def insert_order(chat_id: str, items_summary: str, pickup_time: str, total_price: float) -> dict | None:
    r = sb().table("takeaway_orders").insert({
        "business_id": _bid(),
        "customer_telegram_id": chat_id,
        "items_summary": items_summary,
        "pickup_time": pickup_time,
        "total_price": total_price,
        "status": "new",
    }).execute()
    return r.data[0] if r.data else None


@threaded
def recent_orders(limit: int = 100) -> list[dict]:
    r = (sb().table("takeaway_orders").select("*").eq("business_id", _bid())
         .order("created_at", desc=True).limit(limit).execute())
    return r.data or []


@threaded
def open_orders(limit: int = 10) -> list[dict]:
    r = (sb().table("takeaway_orders").select("*").eq("business_id", _bid())
         .in_("status", ["new", "pending"]).order("created_at", desc=True).limit(limit).execute())
    return r.data or []


@threaded
def update_order_status(order_id: str, status: str) -> dict | None:
    r = sb().table("takeaway_orders").update({"status": status}).eq("id", order_id).eq("business_id", _bid()).execute()
    return r.data[0] if r.data else None


# ---------------- Rezervasiyalar ----------------
@threaded
def insert_reservation(chat_id: str, name: str, phone: str, date: str, time_: str, guests: int) -> dict | None:
    r = sb().table("reservations").insert({
        "business_id": _bid(),
        "customer_telegram_id": chat_id,
        "customer_name": name,
        "customer_phone": phone,
        "reservation_date": date,
        "reservation_time": time_,
        "guest_count": guests,
        "status": "confirmed",
    }).execute()
    return r.data[0] if r.data else None


@threaded
def recent_reservations(limit: int = 100) -> list[dict]:
    r = (sb().table("reservations").select("*").eq("business_id", _bid())
         .order("created_at", desc=True).limit(limit).execute())
    return r.data or []


@threaded
def active_reservations(limit: int = 10) -> list[dict]:
    r = (sb().table("reservations").select("*").eq("business_id", _bid())
         .neq("status", "cancelled").order("created_at", desc=True).limit(limit).execute())
    return r.data or []


@threaded
def update_reservation_status(res_id: str, status: str) -> dict | None:
    r = sb().table("reservations").update({"status": status}).eq("id", res_id).eq("business_id", _bid()).execute()
    return r.data[0] if r.data else None


# ---------------- Söhbətlər ----------------
@threaded
def get_or_create_conversation(chat_id: str) -> dict:
    r = (sb().table("conversations").select("*").eq("business_id", _bid())
         .eq("customer_telegram_id", chat_id).limit(1).execute())
    if r.data:
        return r.data[0]
    ins = sb().table("conversations").insert({
        "business_id": _bid(), "customer_telegram_id": chat_id, "messages": [], "is_human_takeover": False,
    }).execute()
    return ins.data[0] if ins.data else {"messages": [], "is_human_takeover": False}


@threaded
def save_messages(chat_id: str, messages: list[dict]) -> None:
    (sb().table("conversations").update({"messages": messages})
     .eq("business_id", _bid()).eq("customer_telegram_id", chat_id).execute())


@threaded
def set_takeover_by_chat(chat_id: str, value: bool) -> None:
    (sb().table("conversations").update({"is_human_takeover": value})
     .eq("business_id", _bid()).eq("customer_telegram_id", chat_id).execute())


@threaded
def set_takeover_by_id(conversation_id: str, value: bool) -> list[dict]:
    r = (sb().table("conversations").update({"is_human_takeover": value})
         .eq("id", conversation_id).eq("business_id", _bid()).execute())
    return r.data or []


@threaded
def list_conversations(limit: int = 100) -> list[dict]:
    r = sb().table("conversations").select("*").eq("business_id", _bid()).limit(limit).execute()
    return r.data or []


# ---------------- Analitika ----------------
@threaded
def log_products(names: list[str]) -> None:
    if names:
        sb().table("question_logs").insert([{"business_id": _bid(), "topic": n} for n in names]).execute()


@threaded
def list_question_logs(limit: int = 1000, since_iso: str | None = None) -> list[dict]:
    q = sb().table("question_logs").select("*").eq("business_id", _bid())
    if since_iso:
        q = q.gte("created_at", since_iso)
    return q.order("created_at", desc=True).limit(limit).execute().data or []


def start_of_today_utc_iso() -> str:
    tz = ZoneInfo(settings.timezone)
    start = datetime.combine(datetime.now(tz).date(), time.min, tzinfo=tz)
    return start.astimezone(ZoneInfo("UTC")).isoformat()


@threaded
def orders_since(since_iso: str) -> list[dict]:
    r = (sb().table("takeaway_orders").select("*").eq("business_id", _bid())
         .gte("created_at", since_iso).limit(1000).execute())
    return r.data or []


@threaded
def reservations_since(since_iso: str) -> list[dict]:
    r = (sb().table("reservations").select("*").eq("business_id", _bid())
         .gte("created_at", since_iso).limit(1000).execute())
    return r.data or []
