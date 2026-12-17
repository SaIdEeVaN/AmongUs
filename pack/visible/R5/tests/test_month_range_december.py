from datetime import date

from orbitmart import reports


def test_december_ends_on_the_first_of_january():
    assert reports.month_range(2026, 12)[1] == date(2027, 1, 1)
