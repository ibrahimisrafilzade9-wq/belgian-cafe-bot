"""Giriş nöqtəsi: FastAPI + arxa planda işləyən botlar (müştəri botu, admin botu, bildirişlər)."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import admin_bot, customer_bot, db, notifier
from . import telegram_api as tg
from .config import settings
from .dashboard_api import router as dashboard_router

log = logging.getLogger("main")


async def supervise(name: str, factory) -> None:
    """Task xəta ilə dayansa, 5 saniyə sonra yenidən başladır (bot 'down' olmur)."""
    while True:
        try:
            await factory()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s dayandı, 5 saniyədən sonra yenidən başlayır", name)
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    missing = settings.missing_required()
    if missing:
        raise RuntimeError("Çatışmayan mühit dəyişənləri: " + ", ".join(missing))

    business = await db.get_business()
    if not business:
        raise RuntimeError("BUSINESS_ID ilə biznes bazada tapılmadı")

    jobs: list[tuple[str, object]] = []

    customer_token = business.get("telegram_bot_token")
    if customer_token:
        handler = customer_bot.make_handler(customer_token)
        jobs.append(("müştəri botu", lambda: tg.poll_forever(customer_token, handler, "müştəri botu")))
    else:
        log.warning("businesses.telegram_bot_token boşdur: müştəri botu işə düşmədi")

    if settings.admin_bot_enabled:
        jobs.append(("admin botu", lambda: tg.poll_forever(settings.admin_bot_token, admin_bot.handle_update, "admin botu")))
        jobs.append(("bildirişlər", notifier.watch_new_items))
        jobs.append(("gündəlik hesabat", notifier.daily_summary_loop))
    else:
        log.warning("ADMIN_BOT_TOKEN / ADMIN_TELEGRAM_IDS təyin edilməyib: admin botu söndürülüb")

    if not settings.api_key:
        log.warning("ADMIN_API_KEY təyin edilməyib: masaüstü panel API-si 503 qaytaracaq")

    tasks = [asyncio.create_task(supervise(name, factory)) for name, factory in jobs]
    log.info("Başladı: %s", ", ".join(name for name, _ in jobs) or "heç bir bot")
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await tg.close()


# /docs və /openapi.json söndürülüb: API-nin sxemi kənara açıq olmasın
app = FastAPI(title="Belgian Cafe Bot", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(dashboard_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
