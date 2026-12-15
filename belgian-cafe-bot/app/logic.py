"""Təmiz (xarici asılılığı olmayan) məntiq: menyuda məhsul axtarışı və sifarişin yoxlanması.
Testlər bu faylı birbaşa yoxlayır."""
from dataclasses import dataclass, field


def norm(text: str | None) -> str:
    return " ".join((text or "").lower().split())


def find_item(name: str, menu: list[dict]) -> dict | None:
    """Müştərinin yazdığı adı menyudakı məhsulla uyğunlaşdırır.
    1) tam eyni ad, 2) mətn menyu adını ehtiva edir ('2x matcha latte'), 3) yeganə qismən uyğunluq."""
    wanted = norm(name)
    if not wanted:
        return None

    for item in menu:
        if norm(item.get("item_name")) == wanted:
            return item

    inside = [m for m in menu if norm(m.get("item_name")) and norm(m.get("item_name")) in wanted]
    if inside:
        return max(inside, key=lambda m: len(norm(m.get("item_name"))))

    partial = [m for m in menu if wanted in norm(m.get("item_name"))]
    if len(partial) == 1:
        return partial[0]
    return None


@dataclass
class OrderCheck:
    lines: list[dict] = field(default_factory=list)
    unavailable: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    total: float = 0.0

    @property
    def ok(self) -> bool:
        return bool(self.lines) and not self.unavailable and not self.unknown

    @property
    def summary(self) -> str:
        return ", ".join(f"{l['quantity']} x {l['name']}" for l in self.lines)


def check_order(items: list[dict], menu: list[dict]) -> OrderCheck:
    """Sifarişdəki məhsulları bazadakı menyu ilə yoxlayır. Qiyməti modelə yox, bazaya görə hesablayır."""
    result = OrderCheck()
    for entry in items or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name", "")).strip()
        try:
            qty = max(1, int(entry.get("quantity") or 1))
        except (TypeError, ValueError):
            qty = 1

        menu_item = find_item(name, menu)
        if menu_item is None:
            result.unknown.append(name or "?")
            continue
        if not menu_item.get("is_available", True):
            result.unavailable.append(menu_item["item_name"])
            continue

        price = float(menu_item.get("price") or 0)
        result.lines.append({"name": menu_item["item_name"], "quantity": qty, "price": price})
        result.total += price * qty

    result.total = round(result.total, 2)
    return result


def strip_stock_replies(history: list[dict]) -> list[dict]:
    """Köhnə 'stokda yoxdur' cavablarını modelə göndərilən tarixçədən çıxarır,
    yoxsa model stok dəyişsə də köhnə cavabı təkrarlayır."""
    return [
        h for h in history
        if not (h.get("role") == "assistant" and "stokda" in str(h.get("content", "")).lower())
    ]


def sanitize_history(raw, limit: int) -> list[dict]:
    if not isinstance(raw, list):
        return []
    cleaned = [
        {"role": m["role"], "content": m["content"]}
        for m in raw
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ]
    return cleaned[-limit:]
