#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

static const std::string ADA = "ada@example.com";

static std::string makeUser(std::string email) {
    accounts::register_user(email, "analytic1", "ada lovelace");
    return email;
}

static std::string makeUser() {
    return makeUser(ADA);
}

TEST(test_password_rejects_seven_chars) {
    assert_false(accounts::valid_password("abcdef1"));
}

TEST(test_password_accepts_exactly_eight_chars) {
    assert_true(accounts::valid_password("abcdefg1"));
}

TEST(test_password_requires_a_digit) {
    assert_false(accounts::valid_password("abcdefghij"));
}

TEST(test_duplicate_email_rejected) {
    makeUser();
    assert_throws<std::invalid_argument>([&] { makeUser(); });
}

TEST(test_duplicate_email_is_case_insensitive) {
    makeUser("Ada@Example.com");
    assert_throws<std::invalid_argument>([&] { makeUser("ada@example.com"); });
}

TEST(test_email_whitespace_is_stripped) {
    makeUser("  ada@example.com ");
    assert_true(accounts::login("ada@example.com", "analytic1"));
}

TEST(test_third_failed_login_locks_the_account) {
    makeUser();
    for (int attempt = 0; attempt < 3; attempt++) {
        accounts::login(ADA, "bad-password1");
    }
    assert_true(accounts::get_user(ADA)->locked);
}

TEST(test_two_failed_logins_do_not_lock) {
    makeUser();
    accounts::login(ADA, "bad-password1");
    accounts::login(ADA, "bad-password2");
    assert_true(accounts::login(ADA, "analytic1"));
}

TEST(test_successful_login_resets_the_failure_counter) {
    makeUser();
    accounts::login(ADA, "bad-password1");
    accounts::login(ADA, "bad-password2");
    assert_true(accounts::login(ADA, "analytic1"));
    accounts::login(ADA, "bad-password3");
    accounts::login(ADA, "bad-password4");
    assert_true(accounts::login(ADA, "analytic1"));
}

TEST(test_unlock_clears_the_failure_counter) {
    makeUser();
    for (int attempt = 0; attempt < 3; attempt++) {
        accounts::login(ADA, "bad-password1");
    }
    accounts::unlock(ADA);
    accounts::login(ADA, "bad-password2");
    assert_true(accounts::login(ADA, "analytic1"));
}

TEST(test_silver_starts_at_five_hundred_points) {
    assert_equal("bronze", accounts::tier_for_points(499));
    assert_equal("silver", accounts::tier_for_points(500));
}

TEST(test_gold_starts_at_two_thousand_points) {
    assert_equal("silver", accounts::tier_for_points(1999));
    assert_equal("gold", accounts::tier_for_points(2000));
}

TEST(test_add_points_rejects_negative) {
    makeUser();
    assert_throws<std::invalid_argument>([&] { accounts::add_points(ADA, -1); });
}

TEST(test_points_to_next_tier) {
    assert_equal(500, accounts::points_to_next_tier(0));
    assert_equal(1, accounts::points_to_next_tier(499));
    assert_equal(1500, accounts::points_to_next_tier(500));
    assert_equal(0, accounts::points_to_next_tier(2000));
}

TEST(test_discount_percent_follows_the_tier) {
    makeUser();
    assert_equal(0, accounts::discount_percent(ADA));
    accounts::add_points(ADA, 500);
    assert_equal(5, accounts::discount_percent(ADA));
    accounts::add_points(ADA, 1500);
    assert_equal(10, accounts::discount_percent(ADA));
}

TEST(test_session_lasts_thirty_minutes) {
    calendar::DateTime start = utc(2026, 3, 4, 9, 0);
    assert_equal(start.plus_minutes(30), accounts::session_expires_at(start));
}

TEST(test_session_is_invalid_at_the_exact_expiry) {
    calendar::DateTime start = utc(2026, 3, 4, 9, 0);
    calendar::DateTime expiry = accounts::session_expires_at(start);
    assert_true(accounts::session_valid(start, expiry.plus_seconds(-1)));
    assert_false(accounts::session_valid(start, expiry));
}

TEST(test_to_utc_converts_the_offset) {
    calendar::DateTime moment = at(2026, 3, 1, 1, 30, offset(5, 30));
    assert_equal(utc(2026, 2, 28, 20, 0), accounts::to_utc(moment));
}

TEST(test_to_utc_rejects_naive_datetimes) {
    assert_throws<std::invalid_argument>([&] { accounts::to_utc(local(2026, 3, 1, 1, 30)); });
}

TEST(test_mask_email_keeps_only_the_first_letter) {
    assert_equal("a****@example.com", accounts::mask_email("Alice@Example.com"));
}

TEST(test_display_name_capitalizes_each_word) {
    makeUser();
    assert_equal("Ada Lovelace", accounts::display_name(ADA));
}

TEST(test_tier_updates_after_earning_points) {
    makeUser();
    assert_equal("bronze", accounts::tier_of(ADA));
    accounts::add_points(ADA, 500);
    assert_equal("silver", accounts::tier_of(ADA));
}
