"""Inventory: catalog, stock levels, reservations and a small availability cache."""
import re

SKU_PATTERN = re.compile(r"^ORB-\d{3}$")
LOW_STOCK_THRESHOLD = 5
TARGET_STOCK = 25

CATALOG = {
    "ORB-001": {"name": "Orbit Mug", "price": 1200, "weight": 350},
    "ORB-002": {"name": "Comet T-Shirt", "price": 2500, "weight": 220},
    "ORB-003": {"name": "Nebula Notebook", "price": 800, "weight": 300},
    "ORB-004": {"name": "Rover Backpack", "price": 6400, "weight": 1100},
    "ORB-005": {"name": "Lunar Lamp", "price": 3900, "weight": 900},
    "ORB-006": {"name": "Satellite Socks", "price": 900, "weight": 100},
}
INITIAL_STOCK = {
    "ORB-001": 20,
    "ORB-002": 12,
    "ORB-003": 30,
    "ORB-004": 6,
    "ORB-005": 8,
    "ORB-006": 40,
}

_on_hand = {}
_reserved = {}
_availability_cache = {}


def reset():
    _on_hand.clear()
    _on_hand.update(INITIAL_STOCK)
    _reserved.clear()
    _reserved.update({sku: 0 for sku in INITIAL_STOCK})
    _availability_cache.clear()


reset()


def valid_sku(sku):
    return bool(SKU_PATTERN.match(sku or "")) and sku in CATALOG


def price_of(sku):
    """Unit price in cents."""
    return CATALOG[sku]["price"]


def weight_of(sku):
    """Unit weight in grams."""
    return CATALOG[sku]["weight"]


def name_of(sku):
    return CATALOG[sku]["name"]


def on_hand(sku):
    return _on_hand[sku]


def reserved(sku):
    return _reserved[sku]


def available(sku):
    return _on_hand[sku] - _reserved[sku]


def cached_available(sku):
    if sku not in _availability_cache:
        _availability_cache[sku] = available(sku)
    return _availability_cache[sku]


def _invalidate(sku):
    _availability_cache.pop(sku, None)


def add_stock(sku, quantity):
    if not valid_sku(sku):
        raise ValueError("unknown sku")
    if not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer")
    _on_hand[sku] += quantity
    _invalidate(sku)
    return _on_hand[sku]


def reserve(sku, quantity):
    """Hold stock for an order. Returns False when there is not enough available."""
    if not valid_sku(sku):
        raise ValueError("unknown sku")
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    if available(sku) < quantity:
        return False
    _reserved[sku] += quantity
    _invalidate(sku)
    return True


def release(sku, quantity):
    _reserved[sku] = max(0, _reserved[sku] - quantity)
    _invalidate(sku)


def commit(sku, quantity):
    """Turn a reservation into a sale."""
    if _reserved[sku] < quantity:
        raise ValueError("not reserved")
    _reserved[sku] -= quantity
    _on_hand[sku] -= quantity
    _invalidate(sku)


def low_stock():
    return sorted(sku for sku in CATALOG if available(sku) <= LOW_STOCK_THRESHOLD)


def restock_suggestion(sku):
    return max(0, TARGET_STOCK - available(sku))


def inventory_value():
    return sum(_on_hand[sku] * price_of(sku) for sku in CATALOG)


def bulk_adjust(deltas):
    """Apply {sku: delta} atomically: if any result would dip below reserved stock, change nothing."""
    for sku, delta in deltas.items():
        if not valid_sku(sku):
            raise ValueError("unknown sku")
        if _on_hand[sku] + delta < _reserved[sku]:
            raise ValueError("would drop below reserved stock")
    for sku, delta in deltas.items():
        _on_hand[sku] += delta
        _invalidate(sku)


def search(term):
    needle = term.strip().lower()
    return sorted(sku for sku, item in CATALOG.items() if needle in item["name"].lower())


def stock_report():
    return [
        {
            "sku": sku,
            "name": CATALOG[sku]["name"],
            "on_hand": _on_hand[sku],
            "reserved": _reserved[sku],
            "available": available(sku),
        }
        for sku in sorted(CATALOG)
    ]
