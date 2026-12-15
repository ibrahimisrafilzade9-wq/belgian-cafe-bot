"""Masaüstü (C#) admin panelinin istifadə etdiyi REST API. Hər sorğu X-API-Key tələb edir."""
import asyncio
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from . import actions, db
from .config import settings


async def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not settings.api_key:
        raise HTTPException(status_code=503, detail="ADMIN_API_KEY təyin edilməyib")
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Yanlış API açarı")


router = APIRouter(prefix="/api", dependencies=[Depends(require_api_key)])

Status = Literal["new", "pending", "confirmed", "completed", "cancelled"]


class StatusUpdate(BaseModel):
    status: Status


class MenuCreate(BaseModel):
    business_id: str | None = None
    item_name: str
    price: float
    ingredients_and_tags: str = ""
    is_available: bool = True


class MenuUpdate(BaseModel):
    item_name: str | None = None
    price: float | None = None
    ingredients_and_tags: str | None = None
    is_available: bool | None = None


class TakeoverUpdate(BaseModel):
    is_human_takeover: bool


class BusinessUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    working_hours: str | None = None
    is_bot_active: bool | None = None
    menu_url: str | None = None
    location_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    custom_style_prompt: str | None = None


def _only_set(model: BaseModel) -> dict:
    return {k: v for k, v in model.model_dump().items() if v is not None}


@router.get("/dashboard/{business_id}")
async def dashboard(business_id: str):
    if business_id != settings.business_id:
        raise HTTPException(status_code=404, detail="Biznes tapılmadı")
    business, orders, reservations, menu, conversations, logs = await asyncio.gather(
        db.get_business(), db.recent_orders(200), db.recent_reservations(200),
        db.get_menu(), db.list_conversations(100), db.list_question_logs(1000))
    if not business:
        raise HTTPException(status_code=404, detail="Biznes tapılmadı")
    business.pop("telegram_bot_token", None)  # token heç vaxt kənara çıxmır
    return {"business": business, "orders": orders, "reservations": reservations,
            "menu_items": menu, "conversations": conversations, "question_logs": logs}


@router.patch("/orders/{order_id}/status")
async def update_order_status(order_id: str, payload: StatusUpdate):
    order = await actions.change_order_status(order_id, payload.status)
    if not order:
        raise HTTPException(status_code=404, detail="Sifariş tapılmadı")
    return {"ok": True, "data": order}


@router.patch("/reservations/{reservation_id}/status")
async def update_reservation_status(reservation_id: str, payload: StatusUpdate):
    res = await actions.change_reservation_status(reservation_id, payload.status)
    if not res:
        raise HTTPException(status_code=404, detail="Rezervasiya tapılmadı")
    return {"ok": True, "data": res}


@router.post("/menu")
async def create_menu_item(payload: MenuCreate):
    data = payload.model_dump(exclude={"business_id"})
    return {"ok": True, "data": await db.create_menu_item(data)}


@router.patch("/menu/{item_id}")
async def update_menu_item(item_id: str, payload: MenuUpdate):
    updates = _only_set(payload)
    if not updates:
        raise HTTPException(status_code=400, detail="Dəyişiklik göndərilməyib")
    return {"ok": True, "data": await db.update_menu_item(item_id, updates)}


@router.delete("/menu/{item_id}")
async def delete_menu_item(item_id: str):
    await db.delete_menu_item(item_id)
    return {"ok": True}


@router.patch("/conversations/{conversation_id}/takeover")
async def update_takeover(conversation_id: str, payload: TakeoverUpdate):
    return {"ok": True, "data": await db.set_takeover_by_id(conversation_id, payload.is_human_takeover)}


@router.patch("/business/{business_id}")
async def update_business(business_id: str, payload: BusinessUpdate):
    if business_id != settings.business_id:
        raise HTTPException(status_code=404, detail="Biznes tapılmadı")
    updates = _only_set(payload)
    if not updates:
        raise HTTPException(status_code=400, detail="Dəyişiklik göndərilməyib")
    return {"ok": True, "data": await db.update_business(updates)}
