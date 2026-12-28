"""Behaviour a Cascade breaks: each of these needs both halves of its patch to fail."""
from orbitmart import accounts, billing, reports

ADA = "ada@example.com"


def test_a_gold_customer_pays_ten_percent_less_for_goods():
    accounts.register(ADA, "analytic1", "Ada")
    accounts.add_points(ADA, 2500)
    bill = billing.invoice(ADA, {"ORB-005": 2}, "US")
    assert bill["discounted"] == bill["subtotal"] - bill["subtotal"] // 10


def test_a_cancelled_order_earns_no_revenue():
    accounts.register(ADA, "analytic1", "Ada")
    billing.cancel_order(billing.place_order(ADA, {"ORB-001": 2}, "US"))
    assert reports.revenue_total(billing.all_orders()) == 0
