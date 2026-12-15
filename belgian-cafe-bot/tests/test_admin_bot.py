import asyncio
from unittest.mock import AsyncMock, patch

from app import admin_bot


def run(coro):
    return asyncio.run(coro)


def message(user_id, text, reply_text=None):
    msg = {"from": {"id": user_id}, "chat": {"id": user_id}, "text": text}
    if reply_text:
        msg["reply_to_message"] = {"text": reply_text}
    return {"message": msg}


def callback(user_id, data, text="Yeni sifariş"):
    return {"callback_query": {"id": "cb1", "from": {"id": user_id}, "data": data,
                               "message": {"chat": {"id": user_id}, "message_id": 7, "text": text}}}


def test_unauthorized_user_gets_no_reply():
    send = AsyncMock()
    with patch.object(admin_bot.tg, "send_message", send):
        run(admin_bot.handle_update(message(999, "/start")))
        run(admin_bot.handle_update(message(999, "📋 Sifarişlər")))
    send.assert_not_called()


def test_unauthorized_callback_is_ignored():
    order = AsyncMock()
    with patch.object(admin_bot.actions, "change_order_status", order):
        run(admin_bot.handle_update(callback(999, "oc:abc")))
    order.assert_not_called()


def test_admin_start_shows_keyboard():
    send = AsyncMock()
    with patch.object(admin_bot.tg, "send_message", send):
        run(admin_bot.handle_update(message(111, "/start")))
    assert send.call_args.args[3]["keyboard"]


def test_complete_order_button_updates_status_and_edits_message():
    change = AsyncMock(return_value={"id": "abc"})
    edit, answer = AsyncMock(), AsyncMock()
    with patch.object(admin_bot.actions, "change_order_status", change), \
         patch.object(admin_bot.tg, "edit_message", edit), \
         patch.object(admin_bot.tg, "answer_callback", answer):
        run(admin_bot.handle_update(callback(111, "oc:abc")))
    change.assert_awaited_once_with("abc", "completed")
    assert "Tamamlandı" in edit.call_args.args[3]


def test_stock_toggle_flips_availability():
    item = {"id": "i1", "item_name": "Aeropress", "price": 8.4, "is_available": False}
    update = AsyncMock()
    with patch.object(admin_bot.db, "get_menu_item", AsyncMock(return_value=dict(item))), \
         patch.object(admin_bot.db, "update_menu_item", update), \
         patch.object(admin_bot.tg, "edit_message", AsyncMock()), \
         patch.object(admin_bot.tg, "answer_callback", AsyncMock()):
        run(admin_bot.handle_update(callback(111, "st:i1")))
    update.assert_awaited_once_with("i1", {"is_available": True})


def test_reply_to_forwarded_message_goes_to_customer():
    send = AsyncMock(return_value={"message_id": 1})
    with patch.object(admin_bot.db, "get_business", AsyncMock(return_value={"telegram_bot_token": "cust-token"})), \
         patch.object(admin_bot.db, "get_or_create_conversation", AsyncMock(return_value={"messages": []})), \
         patch.object(admin_bot.db, "save_messages", AsyncMock()) as save, \
         patch.object(admin_bot.tg, "send_message", send):
        run(admin_bot.handle_update(message(111, "Sifarişiniz yoldadır", reply_text="Müştəri yazır\n\n#555")))
    assert send.call_args_list[0].args[:3] == ("cust-token", "555", "Sifarişiniz yoldadır")
    save.assert_awaited_once()
