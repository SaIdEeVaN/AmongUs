from datetime import date, datetime, timedelta, timezone

from orbitmart import inventory, reports

ADA = "ada@example.com"
BOB = "bob@example.com"
UTC = timezone.utc


def make_order(order_id, email, cart, total, when, status="paid", refunded=0):
    """An order record shaped like billing's, built directly so these tests only exercise reports."""
    return {
        "id": order_id,
        "email": email,
        "cart": dict(cart),
        "region": "US",
        "invoice": {"total": total},
        "status": status,
        "refunded": refunded,
        "placed_at": when,
    }


def test_net_revenue_subtracts_refunds():
    order = make_order(1, ADA, {"ORB-001": 2}, 3367, datetime(2026, 3, 2, 12, 0, tzinfo=UTC), refunded=500)
    assert reports.net_revenue(order) == 2867


def test_revenue_by_day_uses_the_utc_day():
    minus_five = timezone(timedelta(hours=-5))
    orders = [make_order(1, ADA, {"ORB-001": 2}, 3367, datetime(2026, 3, 2, 23, 30, tzinfo=minus_five))]
    assert list(reports.revenue_by_day(orders)) == ["2026-03-03"]  # 04:30 UTC on the 3rd


def test_revenue_by_day_groups_orders_from_the_same_day():
    orders = [
        make_order(1, ADA, {"ORB-001": 2}, 3367, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-006": 2}, 4009, datetime(2026, 3, 2, 20, 0, tzinfo=UTC)),
    ]
    assert reports.revenue_by_day(orders) == {"2026-03-02": 3367 + 4009}


def test_top_products_best_seller_first():
    orders = [
        make_order(1, ADA, {"ORB-002": 2}, 100, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-001": 3}, 100, datetime(2026, 3, 2, 9, 0, tzinfo=UTC)),
    ]
    assert reports.top_products(orders, 1) == [("ORB-001", 3)]


def test_top_products_break_ties_by_sku():
    orders = [
        make_order(1, ADA, {"ORB-003": 1}, 100, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-002": 1}, 100, datetime(2026, 3, 2, 9, 0, tzinfo=UTC)),
    ]
    assert reports.top_products(orders, 2) == [("ORB-002", 1), ("ORB-003", 1)]


def test_top_products_returns_the_requested_count():
    orders = [
        make_order(1, ADA, {"ORB-001": 3}, 100, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-002": 2, "ORB-003": 1}, 100, datetime(2026, 3, 2, 9, 0, tzinfo=UTC)),
    ]
    assert len(reports.top_products(orders, 3)) == 3
    assert len(reports.top_products(orders, 1)) == 1


def test_average_order_value_ignores_cancelled_orders():
    orders = [
        make_order(1, ADA, {"ORB-001": 2}, 3367, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-006": 2}, 4009, datetime(2026, 3, 2, 9, 0, tzinfo=UTC), status="cancelled", refunded=4009),
    ]
    assert reports.average_order_value(orders) == 3367


def test_average_order_value_of_nothing_is_zero():
    assert reports.average_order_value([]) == 0


def test_units_sold_ignores_cancelled_orders():
    orders = [
        make_order(1, ADA, {"ORB-001": 2}, 3367, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-001": 1}, 1500, datetime(2026, 3, 2, 9, 0, tzinfo=UTC), status="cancelled", refunded=1500),
    ]
    assert reports.units_sold(orders) == {"ORB-001": 2}


def test_month_range_december():
    assert reports.month_range(2026, 12) == (date(2026, 12, 1), date(2027, 1, 1))


def test_month_range_regular_month():
    assert reports.month_range(2026, 3) == (date(2026, 3, 1), date(2026, 4, 1))


def test_orders_in_month_excludes_the_first_of_next_month():
    orders = [make_order(1, ADA, {"ORB-001": 1}, 100, datetime(2026, 4, 1, 0, 0, tzinfo=UTC))]
    assert reports.orders_in_month(orders, 2026, 3) == []


def test_orders_in_month_uses_the_utc_date():
    minus_five = timezone(timedelta(hours=-5))
    orders = [make_order(1, ADA, {"ORB-001": 1}, 100, datetime(2026, 3, 31, 22, 0, tzinfo=minus_five))]  # 03:00 UTC, 1 April
    assert reports.orders_in_month(orders, 2026, 3) == []
    assert len(reports.orders_in_month(orders, 2026, 4)) == 1


def test_to_csv_quotes_commas():
    assert reports.to_csv([{"a": 1, "b": "x,y"}], ["a", "b"]) == 'a,b\n1,"x,y"\n'


def test_refund_rate_percent():
    when = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
    orders = [make_order(n, ADA, {"ORB-001": 1}, 1500, when) for n in range(3)]
    orders.append(make_order(9, ADA, {"ORB-001": 1}, 1500, when, status="cancelled", refunded=1500))
    assert reports.refund_rate(orders) == 25.0


def test_percent_one_decimal_rounds_half_up():
    assert reports.percent_one_decimal(1, 16) == 6.3
    assert reports.percent_one_decimal(1, 8) == 12.5


def test_growth_percent_handles_a_zero_previous_value():
    assert reports.growth_percent(0, 500) is None


def test_growth_percent_sign_and_rounding():
    assert reports.growth_percent(1000, 1250) == 25.0
    assert reports.growth_percent(1000, 800) == -20.0
    assert reports.growth_percent(3, 4) == 33.3


def test_customer_ranking_highest_spender_first():
    orders = [
        make_order(1, ADA, {"ORB-001": 1}, 1500, datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        make_order(2, BOB, {"ORB-004": 1}, 7400, datetime(2026, 3, 2, 9, 0, tzinfo=UTC)),
    ]
    assert [email for email, _ in reports.customer_ranking(orders, 2)] == [BOB, ADA]


def test_inventory_valuation_is_in_cents():
    assert reports.inventory_valuation() == inventory.inventory_value() == 183600
