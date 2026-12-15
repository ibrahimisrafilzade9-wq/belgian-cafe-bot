from datetime import datetime
from zoneinfo import ZoneInfo

from app import customer_bot, notifier


def test_prompt_contains_stock_admin_rules_and_date():
    business = {"name": "BELGIAN", "address": "Bakı", "custom_style_prompt": "Emoji işlətmə."}
    menu = [
        {"item_name": "Americano", "price": 5.5, "is_available": True, "ingredients_and_tags": "qəhvə"},
        {"item_name": "Aeropress", "price": 8.4, "is_available": False, "ingredients_and_tags": ""},
    ]
    prompt = customer_bot.build_system_prompt(business, menu)
    assert "Americano: 5.5 AZN" in prompt
    assert "stokda OLMAYAN məhsullar: Aeropress" in prompt
    assert "Emoji işlətmə." in prompt
    assert "özünlə apar" in prompt
    assert datetime.now().strftime("%Y") in prompt


def test_next_run_rolls_to_tomorrow_when_time_passed():
    tz = ZoneInfo("Asia/Baku")
    now = datetime(2026, 12, 15, 23, 0, tzinfo=tz)
    assert notifier._next_run(now, "22:00") == datetime(2026, 12, 16, 22, 0, tzinfo=tz)
    assert notifier._next_run(now, "23:30") == datetime(2026, 12, 15, 23, 30, tzinfo=tz)
    assert notifier._next_run(now, "bad") == datetime(2026, 12, 16, 22, 0, tzinfo=tz)


def test_rate_limit_blocks_after_limit():
    chat = "rate-test-chat"
    results = [customer_bot.rate_limited(chat) for _ in range(12)]
    assert results[:10] == [False] * 10
    assert results[10] is True
