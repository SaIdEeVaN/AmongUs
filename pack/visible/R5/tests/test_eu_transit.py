from datetime import date, datetime, timezone

from orbitmart import shipping


def test_eu_parcels_take_six_business_days():
    placed = datetime(2026, 3, 4, 10, 0, tzinfo=timezone.utc)
    assert shipping.estimate_delivery(placed, "EU") == date(2026, 3, 12)
