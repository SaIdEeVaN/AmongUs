from datetime import datetime, timedelta, timezone

from orbitmart import accounts, billing, reports


def test_late_evening_orders_count_on_the_next_utc_day():
    accounts.register("ada@example.com", "analytic1", "Ada")
    evening = datetime(2026, 3, 2, 22, 0, tzinfo=timezone(timedelta(hours=-5)))  # 03:00 UTC on the 3rd
    billing.place_order("ada@example.com", {"ORB-001": 1}, "US", placed_at=evening)
    assert list(reports.revenue_by_day(billing.all_orders())) == ["2026-03-03"]
