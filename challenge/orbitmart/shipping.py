"""Shipping: weight bands, regional rates and delivery estimates."""
import math
import re
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import inventory

# (maximum grams inclusive, base cost in cents)
WEIGHT_BANDS = [(500, 499), (1000, 799), (2000, 1199), (5000, 1999)]
OVERWEIGHT_CENTS_PER_KG = 400
REGION_MULTIPLIER = {"US": Decimal("1.0"), "EU": Decimal("1.5"), "IN": Decimal("1.2")}
FREE_SHIPPING_THRESHOLD = 7500  # cents, compared with the discounted subtotal
TRANSIT_DAYS = {"US": 3, "EU": 6, "IN": 5}
SAME_DAY_CUTOFF_HOUR = 14  # UTC
ZIP_PATTERNS = {"US": r"^\d{5}$", "EU": r"^\d{4,5}$", "IN": r"^\d{6}$"}


def cart_weight(cart):
    """cart is {sku: quantity}; returns grams."""
    return sum(inventory.weight_of(sku) * quantity for sku, quantity in cart.items())


def base_cost(weight_g):
    if weight_g <= 0:
        return 0
    for limit, cost in WEIGHT_BANDS:
        if weight_g <= limit:
            return cost
    heaviest_limit, heaviest_cost = WEIGHT_BANDS[-1]
    extra_kg = math.ceil((weight_g - heaviest_limit) / 1000)
    return heaviest_cost + extra_kg * OVERWEIGHT_CENTS_PER_KG


def region_cost(base, region):
    scaled = Decimal(base) * REGION_MULTIPLIER[region]
    return int(scaled.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def quote(cart, region, discounted_subtotal):
    """Shipping in cents. Free at or above FREE_SHIPPING_THRESHOLD (after discounts)."""
    if region not in REGION_MULTIPLIER:
        raise ValueError("unsupported region")
    weight = cart_weight(cart)
    if weight == 0:
        return 0
    if discounted_subtotal >= FREE_SHIPPING_THRESHOLD:
        return 0
    return region_cost(base_cost(weight), region)


def valid_zip(zip_code, region):
    pattern = ZIP_PATTERNS.get(region)
    return bool(pattern and re.match(pattern, zip_code or ""))


def add_business_days(start, days):
    """start is a date; Saturday and Sunday do not count."""
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current


def ship_date(placed_at):
    """placed_at is an aware UTC datetime. Weekday orders before the cutoff hour ship that day."""
    day = placed_at.date()
    if placed_at.hour < SAME_DAY_CUTOFF_HOUR and day.weekday() < 5:
        return day
    return add_business_days(day, 1)


def estimate_delivery(placed_at, region):
    return add_business_days(ship_date(placed_at), TRANSIT_DAYS[region])


def tracking_number(order_id, carrier):
    return "ORB-%s-%06d" % (carrier.upper(), order_id)


def pick_carrier(weight_g, region):
    if region != "US":
        return "globex"
    return "speedy" if weight_g <= 2000 else "freight"


def parse_address(raw):
    """'12 Main St, Springfield, 62704' -> dict. Raises ValueError when a part is missing."""
    parts = [part.strip() for part in raw.split(",")]
    if len(parts) != 3 or not all(parts):
        raise ValueError("address needs street, city and zip")
    street, city, zip_code = parts
    return {"street": street, "city": city, "zip": zip_code}


def format_weight(weight_g):
    return "%.2f kg" % (weight_g / 1000)
