"""Reports: revenue, rankings and CSV exports built on billing and inventory."""
import csv
import io
from datetime import date, timezone
from decimal import ROUND_HALF_UP, Decimal

from . import billing, inventory


def net_revenue(order):
    if order["status"] == "cancelled":
        return 0
    return order["invoice"]["total"] - order["refunded"]


def revenue_total(orders):
    return sum(net_revenue(order) for order in orders)


def revenue_by_day(orders):
    """{iso date: cents} using the UTC calendar day the order was placed."""
    totals = {}
    for order in orders:
        day = order["placed_at"].astimezone(timezone.utc).date().isoformat()
        totals[day] = totals.get(day, 0) + net_revenue(order)
    return dict(sorted(totals.items()))


def units_sold(orders):
    sold = {}
    for order in orders:
        if order["status"] == "cancelled":
            continue
        for sku, quantity in order["cart"].items():
            sold[sku] = sold.get(sku, 0) + quantity
    return sold


def top_products(orders, count=3):
    """Best sellers first; ties broken by SKU."""
    ranked = sorted(units_sold(orders).items(), key=lambda item: (-item[1], item[0]))
    return ranked[:count]


def average_order_value(orders):
    live = [order for order in orders if order["status"] != "cancelled"]
    if not live:
        return 0
    return billing.round_half_up(Decimal(revenue_total(live)) / len(live))


def month_range(year, month):
    """First day (inclusive) and first day of the next month (exclusive)."""
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, end


def orders_in_month(orders, year, month):
    start, end = month_range(year, month)
    return [
        order
        for order in orders
        if start <= order["placed_at"].astimezone(timezone.utc).date() < end
    ]


def to_csv(rows, columns):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row[column] for column in columns])
    return buffer.getvalue()


def percent_one_decimal(part, whole):
    return float((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def refund_rate(orders):
    """Percent of orders that were cancelled or had any refund, one decimal."""
    if not orders:
        return 0.0
    hit = sum(1 for order in orders if order["status"] == "cancelled" or order["refunded"] > 0)
    return percent_one_decimal(hit, len(orders))


def inventory_valuation():
    return inventory.inventory_value()


def customer_ranking(orders, count=3):
    spent = {}
    for order in orders:
        spent[order["email"]] = spent.get(order["email"], 0) + net_revenue(order)
    ranked = sorted(spent.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:count]


def growth_percent(previous, current):
    """Change from previous to current as a percent, one decimal; None when previous is 0."""
    if previous == 0:
        return None
    return float(
        ((Decimal(current) - Decimal(previous)) * 100 / Decimal(previous)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )


def summary(orders):
    return {
        "orders": len(orders),
        "revenue": revenue_total(orders),
        "average": average_order_value(orders),
        "top": top_products(orders, 1),
    }
