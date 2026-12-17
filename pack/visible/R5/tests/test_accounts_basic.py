import pytest

from orbitmart import accounts


def test_register_and_login():
    accounts.register("ada@example.com", "analytic1", "Ada Lovelace")
    assert accounts.login("ada@example.com", "analytic1") is True
    assert accounts.login("ada@example.com", "wrongpass1") is False


def test_register_rejects_bad_email():
    with pytest.raises(ValueError):
        accounts.register("not-an-email", "analytic1", "Ada")


def test_register_rejects_weak_password():
    with pytest.raises(ValueError):
        accounts.register("ada@example.com", "short", "Ada")


def test_loyalty_tier_by_points():
    assert accounts.tier_for_points(0) == "bronze"
    assert accounts.tier_for_points(700) == "silver"
    assert accounts.tier_for_points(3000) == "gold"


def test_account_locks_after_three_bad_logins():
    accounts.register("bob@example.com", "builder123", "Bob")
    for _ in range(3):
        accounts.login("bob@example.com", "nope")
    assert accounts.login("bob@example.com", "builder123") is False
