from datetime import datetime, timezone

from orbitmart import accounts, billing, reports


def two_orders():
    accounts.register("ada@example.com", "analytic1", "Ada")
    accounts.register("bob@example.com", "builder123", "Bob")
    day1 = datetime(2026, 3, 2, 12, 0, tzinfo=timezone.utc)
    day2 = datetime(2026, 3, 3, 12, 0, tzinfo=timezone.utc)
    billing.place_order("ada@example.com", {"ORB-001": 2}, "US", placed_at=day1)
    billing.place_order("bob@example.com", {"ORB-006": 2, "ORB-001": 1}, "US", placed_at=day2)
    return billing.all_orders()


def test_revenue_total():
    assert reports.revenue_total(two_orders()) == 3367 + 4009


def test_top_products_best_seller_first():
    assert reports.top_products(two_orders(), 2) == [("ORB-001", 3), ("ORB-006", 2)]


def test_to_csv_header_first():
    text = reports.to_csv([{"sku": "ORB-001", "units": 3}], ["sku", "units"])
    assert text.splitlines()[0] == "sku,units"
