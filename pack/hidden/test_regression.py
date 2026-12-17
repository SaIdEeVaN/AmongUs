"""Behaviour that must keep working. Not tied to any single bug or sabotage."""
from datetime import datetime, timezone

import pytest

from orbitmart import accounts, billing, inventory, reports, shipping

ADA = "ada@example.com"
UTC = timezone.utc


def test_register_and_login_round_trip():
    accounts.register(ADA, "analytic1", "Ada")
    assert accounts.login(ADA, "analytic1") is True
    assert accounts.login("nobody@example.com", "analytic1") is False


def test_invoice_with_welcome_coupon():
    accounts.register(ADA, "analytic1", "Ada")
    bill = billing.invoice(ADA, {"ORB-001": 2, "ORB-003": 1}, "US", "WELCOME10")
    assert (bill["discounted"], bill["shipping"], bill["tax"], bill["total"]) == (2880, 799, 202, 3881)


def test_insufficient_stock_is_rejected():
    accounts.register(ADA, "analytic1", "Ada")
    with pytest.raises(ValueError):
        billing.place_order(ADA, {"ORB-004": 7}, "US")


def test_partial_refund_keeps_the_order_paid():
    accounts.register(ADA, "analytic1", "Ada")
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    assert billing.refund(order_id, 100) == 100
    assert billing.get_order(order_id)["status"] == "paid"


def test_cancel_refunds_the_whole_total():
    accounts.register(ADA, "analytic1", "Ada")
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    assert billing.cancel_order(order_id) == 3367


def test_summary_headline_numbers():
    accounts.register(ADA, "analytic1", "Ada")
    accounts.register("bob@example.com", "builder123", "Bob")
    billing.place_order(ADA, {"ORB-001": 2}, "US", placed_at=datetime(2026, 3, 2, 12, 0, tzinfo=UTC))
    billing.place_order(
        "bob@example.com", {"ORB-006": 2, "ORB-001": 1}, "US", placed_at=datetime(2026, 3, 3, 12, 0, tzinfo=UTC)
    )
    assert reports.summary(billing.all_orders()) == {
        "orders": 2,
        "revenue": 7376,
        "average": 3688,
        "top": [("ORB-001", 3)],
    }


def test_inventory_search_finds_partial_names():
    assert inventory.search("nebula") == ["ORB-003"]


def test_stock_report_lists_every_sku():
    assert [row["sku"] for row in inventory.stock_report()] == sorted(inventory.CATALOG)


def test_email_masking_and_name_display_work_together():
    accounts.register("Grace.Hopper@example.com", "cobol1959", "grace hopper")
    assert accounts.display_name("grace.hopper@example.com") == "Grace Hopper"


def test_initials_come_from_the_display_name():
    accounts.register("grace.hopper@example.com", "cobol1959", "grace brewster hopper")
    assert accounts.initials("grace.hopper@example.com") == "GBH"


def test_session_valid_inside_the_window():
    start = datetime(2026, 3, 4, 9, 0, tzinfo=UTC)
    assert accounts.session_valid(start, datetime(2026, 3, 4, 9, 10, tzinfo=UTC)) is True


def test_delivery_estimate_for_a_same_day_us_order():
    placed = datetime(2026, 3, 4, 10, 0, tzinfo=UTC)
    assert shipping.estimate_delivery(placed, "US").isoformat() == "2026-03-09"


def test_percent_one_decimal_handles_whole_numbers():
    assert reports.percent_one_decimal(1, 4) == 25.0
