"""Telegram Bot API ilə nazik əlaqə (httpx ilə). Token heç vaxt loga yazılmır."""
import asyncio
import logging
from typing import Awaitable, Callable

import httpx

log = logging.getLogger("telegram")

_client: httpx.AsyncClient | None = None


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(40.0, connect=10.0))
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def call(token: str, method: str, **payload):
    """Uğurlu olsa 'result' qaytarır, xəta olsa None (istisna atmır, bot düşməsin)."""
    try:
        r = await _http().post(f"https://api.telegram.org/bot{token}/{method}", json=payload)
        data = r.json()
        if not data.get("ok"):
            log.warning("Telegram %s rədd edildi: %s", method, data.get("description"))
            return None
        return data.get("result")
    except Exception as e:  # URL-də token olduğu üçün mesajı yox, yalnız tipi yazırıq
        log.warning("Telegram %s xətası: %s", method, type(e).__name__)
        return None


async def send_message(token: str, chat_id, text: str, reply_markup: dict | None = None):
    payload = {"chat_id": chat_id, "text": text[:4000]}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return await call(token, "sendMessage", **payload)


async def send_location(token: str, chat_id, latitude: float, longitude: float):
    return await call(token, "sendLocation", chat_id=chat_id, latitude=latitude, longitude=longitude)


async def answer_callback(token: str, callback_id: str, text: str = ""):
    return await call(token, "answerCallbackQuery", callback_query_id=callback_id, text=text)


async def edit_message(token: str, chat_id, message_id: int, text: str, reply_markup: dict | None = None):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text[:4000]}
    payload["reply_markup"] = reply_markup or {"inline_keyboard": []}
    return await call(token, "editMessageText", **payload)


async def delete_webhook(token: str):
    return await call(token, "deleteWebhook", drop_pending_updates=False)


def inline_keyboard(rows: list[list[tuple[str, str]]]) -> dict:
    """rows = [[(düymə mətni, callback_data), ...], ...]"""
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def reply_keyboard(rows: list[list[str]]) -> dict:
    return {"keyboard": [[{"text": t} for t in row] for row in rows], "resize_keyboard": True}


async def poll_forever(token: str, handler: Callable[[dict], Awaitable[None]], name: str) -> None:
    """Long polling. Hər yeniləmə ayrı task-da işlənir; bir xəta döngünü dayandırmır."""
    await delete_webhook(token)
    offset: int | None = None
    backoff = 1
    tasks: set[asyncio.Task] = set()

    async def safe(update: dict):
        try:
            await handler(update)
        except Exception:
            log.exception("%s: yeniləmə işlənərkən xəta", name)

    log.info("%s: polling başladı", name)
    while True:
        payload = {"timeout": 25, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        updates = await call(token, "getUpdates", **payload)
        if updates is None:
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)
            continue
        backoff = 1
        for update in updates:
            offset = update["update_id"] + 1
            task = asyncio.create_task(safe(update))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
