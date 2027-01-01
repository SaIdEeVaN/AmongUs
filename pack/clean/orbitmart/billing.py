"""Billing: pricing, discounts, tax, orders and refunds. All money is integer cents."""
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from . import accounts, inventory, shipping

TAX_RATES = {"US": Decimal("0.07"), "EU": Decimal("0.20"), "IN": Decimal("0.18")}
COUPONS = {
    "WELCOME10": ("percent", 10),
    "FIVEOFF": ("fixed", 500),
}
MAX_COUPON_PERCENT = 50
ROUNDING_MODES = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}
ROUNDING = "half_up"
CENTS_PER_POINT = 100  # one loyalty point per whole dollar of the final total

_orders = {}
_next_order_id = [1000]


def reset():
    _orders.clear()
    _next_order_id[0] = 1000


def round_half_up(value):
    return int(Decimal(value).quantize(Decimal("1"), rounding=ROUNDING_MODES[ROUNDING]))


def line_total(unit_cents, quantity):
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    return unit_cents * quantity


def cart_lines(cart):
    """{sku: qty} -> [(sku, qty, unit, total)] sorted by sku."""
    lines = []
    for sku in sorted(cart):
        if not inventory.valid_sku(sku):
            raise ValueError("unknown sku")
        unit = inventory.price_of(sku)
        lines.append((sku, cart[sku], unit, line_total(unit, cart[sku])))
    return lines


def subtotal(lines):
    return sum(line[3] for line in lines)


def percent_of(amount, percent):
    return round_half_up(Decimal(amount) * Decimal(percent) / Decimal(100))


def coupon_discount(amount, code):
    if code is None:
        return 0
    if code not in COUPONS:
        raise ValueError("unknown coupon")
    kind, value = COUPONS[code]
    if kind == "percent":
        return percent_of(amount, min(value, MAX_COUPON_PERCENT))
    return min(value, amount)


def loyalty_discount(email, amount):
    return percent_of(amount, accounts.discount_percent(email))


def discounted_subtotal(email, lines_subtotal, code):
    """Coupon first, then the loyalty discount on what is left."""
    after_coupon = lines_subtotal - coupon_discount(lines_subtotal, code)
    return after_coupon - loyalty_discount(email, after_coupon)


def tax_for(amount, region):
    if region not in TAX_RATES:
        raise ValueError("unsupported region")
    return round_half_up(Decimal(amount) * TAX_RATES[region])


def invoice(email, cart, region, code=None):
    lines = cart_lines(cart)
    sub = subtotal(lines)
    net = discounted_subtotal(email, sub, code)
    ship = shipping.quote(cart, region, net)
    tax = tax_for(net, region)  # tax applies to goods only, not shipping
    return {
        "lines": lines,
        "subtotal": sub,
        "discounted": net,
        "shipping": ship,
        "tax": tax,
        "total": net + ship + tax,
    }


def points_for_total(total):
    return total // CENTS_PER_POINT


def place_order(email, cart, region, code=None, placed_at=None):
    """Reserve stock, price the cart, record the order and award loyalty points."""
    bill = invoice(email, cart, region, code)
    held = []
    for sku, quantity, _unit, _total in bill["lines"]:
        if not inventory.reserve(sku, quantity):
            for held_sku, held_quantity in held:
                inventory.release(held_sku, held_quantity)
            raise ValueError("insufficient stock for " + sku)
        held.append((sku, quantity))
    order_id = _next_order_id[0]
    _next_order_id[0] += 1
    _orders[order_id] = {
        "id": order_id,
        "email": accounts.normalize_email(email),
        "cart": dict(cart),
        "region": region,
        "invoice": bill,
        "status": "paid",
        "refunded": 0,
        "placed_at": placed_at,
    }
    for sku, quantity in held:
        inventory.commit(sku, quantity)
    accounts.add_points(email, points_for_total(bill["total"]))
    return order_id


def get_order(order_id):
    return _orders[order_id]


def all_orders():
    return [_orders[key] for key in sorted(_orders)]


def cancel_order(order_id):
    """Cancel a paid order: goods go back on the shelf and the whole total is refunded."""
    order = _orders[order_id]
    if order["status"] != "paid":
        raise ValueError("only paid orders can be cancelled")
    for sku, quantity in order["cart"].items():
        inventory.add_stock(sku, quantity)
    order["status"] = "cancelled"
    order["refunded"] = order["invoice"]["total"]
    return order["refunded"]


def refund(order_id, amount):
    order = _orders[order_id]
    if amount <= 0:
        raise ValueError("refund must be positive")
    if order["status"] == "cancelled":
        raise ValueError("order already cancelled")
    if order["refunded"] + amount > order["invoice"]["total"]:
        raise ValueError("refund exceeds amount paid")
    order["refunded"] += amount
    if order["refunded"] == order["invoice"]["total"]:
        order["status"] = "refunded"
    return order["refunded"]


def split_payment(total, parts):
    """Split cents into `parts` shares; the first shares absorb the remainder."""
    if parts < 1:
        raise ValueError("need at least one part")
    base, extra = divmod(total, parts)
    return [base + 1 if index < extra else base for index in range(parts)]


def format_money(cents):
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return "%s$%d.%02d" % (sign, dollars, remainder)


def prorate(amount, days_used, days_total):
    """Charge for the unused part of a period."""
    if days_total <= 0 or days_used < 0 or days_used > days_total:
        raise ValueError("bad period")
    remaining = days_total - days_used
    return round_half_up(Decimal(amount) * remaining / days_total)
