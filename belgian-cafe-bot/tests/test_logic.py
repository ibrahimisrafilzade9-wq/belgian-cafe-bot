from app.logic import check_order, find_item, sanitize_history, strip_stock_replies

MENU = [
    {"item_name": "Americano", "price": 5.5, "is_available": True},
    {"item_name": "Aeropress", "price": 8.4, "is_available": False},
    {"item_name": "Matcha Tea Latte", "price": 8.0, "is_available": True},
    {"item_name": "Iced Matcha Tea Latte", "price": 9.5, "is_available": True},
]


def test_find_exact_and_case_insensitive():
    assert find_item("  americano ", MENU)["item_name"] == "Americano"


def test_find_inside_text_prefers_longest():
    assert find_item("2x iced matcha tea latte", MENU)["item_name"] == "Iced Matcha Tea Latte"


def test_find_unknown_returns_none():
    assert find_item("pizza", MENU) is None


def test_order_total_uses_db_prices():
    r = check_order([{"name": "Americano", "quantity": 2}, {"name": "Matcha Tea Latte", "quantity": 1}], MENU)
    assert r.ok
    assert r.total == 19.0
    assert r.summary == "2 x Americano, 1 x Matcha Tea Latte"


def test_order_blocks_out_of_stock():
    r = check_order([{"name": "aeropress", "quantity": 1}], MENU)
    assert not r.ok
    assert r.unavailable == ["Aeropress"]


def test_order_reports_unknown_and_bad_quantity():
    r = check_order([{"name": "Americano", "quantity": "abc"}, {"name": "pizza", "quantity": 1}], MENU)
    assert r.unknown == ["pizza"]
    assert r.lines[0]["quantity"] == 1


def test_strip_stock_replies_removes_old_assistant_stock_answers():
    history = [
        {"role": "user", "content": "aeropress var?"},
        {"role": "assistant", "content": "Aeropress hazırda stokda yoxdur"},
        {"role": "assistant", "content": "Salam!"},
    ]
    cleaned = strip_stock_replies(history)
    assert len(cleaned) == 2
    assert all("stokda" not in m["content"] for m in cleaned if m["role"] == "assistant")


def test_sanitize_history_limits_and_filters():
    raw = [{"role": "user", "content": "a"}, {"role": "system", "content": "x"}, "junk",
           {"role": "assistant", "content": "b"}]
    assert sanitize_history(raw, 12) == [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
    assert sanitize_history("bad", 12) == []
