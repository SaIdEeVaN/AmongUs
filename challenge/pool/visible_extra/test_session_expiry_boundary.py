from datetime import datetime, timedelta, timezone

from orbitmart import accounts


def test_session_ends_after_thirty_minutes():
    start = datetime(2026, 3, 4, 9, 0, tzinfo=timezone.utc)
    assert accounts.session_valid(start, start + timedelta(minutes=30)) is False
