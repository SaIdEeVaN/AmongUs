from datetime import datetime, timedelta, timezone

from orbitmart import accounts


def test_india_time_converts_to_utc():
    ist = timezone(timedelta(hours=5, minutes=30))
    assert accounts.to_utc(datetime(2026, 3, 1, 1, 30, tzinfo=ist)) == datetime(2026, 2, 28, 20, 0, tzinfo=timezone.utc)
