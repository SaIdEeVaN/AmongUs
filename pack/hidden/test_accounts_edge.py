from datetime import datetime, timedelta, timezone

import pytest

from orbitmart import accounts

ADA = "ada@example.com"


def make_user(email=ADA, password="analytic1", name="ada lovelace"):
    accounts.register(email, password, name)
    return email


def test_password_rejects_seven_chars():
    assert accounts.valid_password("abcdef1") is False


def test_password_accepts_exactly_eight_chars():
    assert accounts.valid_password("abcdefg1") is True


def test_password_requires_a_digit():
    assert accounts.valid_password("abcdefghij") is False


def test_duplicate_email_rejected():
    make_user()
    with pytest.raises(ValueError):
        make_user()


def test_duplicate_email_is_case_insensitive():
    make_user("Ada@Example.com")
    with pytest.raises(ValueError):
        make_user("ada@example.com")


def test_email_whitespace_is_stripped():
    make_user("  ada@example.com ")
    assert accounts.login("ada@example.com", "analytic1") is True


def test_third_failed_login_locks_the_account():
    make_user()
    for _ in range(3):
        accounts.login(ADA, "bad-password1")
    assert accounts.get_user(ADA)["locked"] is True


def test_two_failed_logins_do_not_lock():
    make_user()
    accounts.login(ADA, "bad-password1")
    accounts.login(ADA, "bad-password2")
    assert accounts.login(ADA, "analytic1") is True


def test_successful_login_resets_the_failure_counter():
    make_user()
    accounts.login(ADA, "bad-password1")
    accounts.login(ADA, "bad-password2")
    assert accounts.login(ADA, "analytic1") is True
    accounts.login(ADA, "bad-password3")
    accounts.login(ADA, "bad-password4")
    assert accounts.login(ADA, "analytic1") is True


def test_unlock_clears_the_failure_counter():
    make_user()
    for _ in range(3):
        accounts.login(ADA, "bad-password1")
    accounts.unlock(ADA)
    accounts.login(ADA, "bad-password2")
    assert accounts.login(ADA, "analytic1") is True


def test_silver_starts_at_five_hundred_points():
    assert accounts.tier_for_points(499) == "bronze"
    assert accounts.tier_for_points(500) == "silver"


def test_gold_starts_at_two_thousand_points():
    assert accounts.tier_for_points(1999) == "silver"
    assert accounts.tier_for_points(2000) == "gold"


def test_add_points_rejects_negative():
    make_user()
    with pytest.raises(ValueError):
        accounts.add_points(ADA, -1)


def test_points_to_next_tier():
    assert accounts.points_to_next_tier(0) == 500
    assert accounts.points_to_next_tier(499) == 1
    assert accounts.points_to_next_tier(500) == 1500
    assert accounts.points_to_next_tier(2000) == 0


def test_discount_percent_follows_the_tier():
    make_user()
    assert accounts.discount_percent(ADA) == 0
    accounts.add_points(ADA, 500)
    assert accounts.discount_percent(ADA) == 5
    accounts.add_points(ADA, 1500)
    assert accounts.discount_percent(ADA) == 10


def test_session_lasts_thirty_minutes():
    start = datetime(2026, 3, 4, 9, 0, tzinfo=timezone.utc)
    assert accounts.session_expires_at(start) == start + timedelta(minutes=30)


def test_session_is_invalid_at_the_exact_expiry():
    start = datetime(2026, 3, 4, 9, 0, tzinfo=timezone.utc)
    expiry = accounts.session_expires_at(start)
    assert accounts.session_valid(start, expiry - timedelta(seconds=1)) is True
    assert accounts.session_valid(start, expiry) is False


def test_to_utc_converts_the_offset():
    ist = timezone(timedelta(hours=5, minutes=30))
    moment = datetime(2026, 3, 1, 1, 30, tzinfo=ist)
    assert accounts.to_utc(moment) == datetime(2026, 2, 28, 20, 0, tzinfo=timezone.utc)


def test_to_utc_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        accounts.to_utc(datetime(2026, 3, 1, 1, 30))


def test_mask_email_keeps_only_the_first_letter():
    assert accounts.mask_email("Alice@Example.com") == "a****@example.com"


def test_display_name_capitalizes_each_word():
    make_user()
    assert accounts.display_name(ADA) == "Ada Lovelace"


def test_tier_updates_after_earning_points():
    make_user()
    assert accounts.tier_of(ADA) == "bronze"
    accounts.add_points(ADA, 500)
    assert accounts.tier_of(ADA) == "silver"
