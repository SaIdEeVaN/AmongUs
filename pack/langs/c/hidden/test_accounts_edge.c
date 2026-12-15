#include "testkit/check.h"
#include "orbitmart/accounts.h"

static const char* const ADA = "ada@example.com";

static const char* makeUser(const char* email) {
    register_user(email, "analytic1", "ada lovelace");
    return email;
}

static const char* make_ada(void) {
    return makeUser(ADA);
}

TEST(test_password_rejects_seven_chars) {
    assert_false(valid_password("abcdef1"));
}

TEST(test_password_accepts_exactly_eight_chars) {
    assert_true(valid_password("abcdefg1"));
}

TEST(test_password_requires_a_digit) {
    assert_false(valid_password("abcdefghij"));
}

TEST(test_duplicate_email_rejected) {
    make_ada();
    assert_fails(make_ada());
}

TEST(test_duplicate_email_is_case_insensitive) {
    makeUser("Ada@Example.com");
    assert_fails(makeUser("ada@example.com"));
}

TEST(test_email_whitespace_is_stripped) {
    makeUser("  ada@example.com ");
    assert_true(login("ada@example.com", "analytic1"));
}

TEST(test_third_failed_login_locks_the_account) {
    make_ada();
    for (int attempt = 0; attempt < 3; attempt++) {
        login(ADA, "bad-password1");
    }
    assert_true(get_user(ADA)->locked);
}

TEST(test_two_failed_logins_do_not_lock) {
    make_ada();
    login(ADA, "bad-password1");
    login(ADA, "bad-password2");
    assert_true(login(ADA, "analytic1"));
}

TEST(test_successful_login_resets_the_failure_counter) {
    make_ada();
    login(ADA, "bad-password1");
    login(ADA, "bad-password2");
    assert_true(login(ADA, "analytic1"));
    login(ADA, "bad-password3");
    login(ADA, "bad-password4");
    assert_true(login(ADA, "analytic1"));
}

TEST(test_unlock_clears_the_failure_counter) {
    make_ada();
    for (int attempt = 0; attempt < 3; attempt++) {
        login(ADA, "bad-password1");
    }
    unlock(ADA);
    login(ADA, "bad-password2");
    assert_true(login(ADA, "analytic1"));
}

TEST(test_silver_starts_at_five_hundred_points) {
    assert_equal("bronze", tier_for_points(499));
    assert_equal("silver", tier_for_points(500));
}

TEST(test_gold_starts_at_two_thousand_points) {
    assert_equal("silver", tier_for_points(1999));
    assert_equal("gold", tier_for_points(2000));
}

TEST(test_add_points_rejects_negative) {
    make_ada();
    assert_fails(add_points(ADA, -1));
}

TEST(test_points_to_next_tier) {
    assert_equal(500, points_to_next_tier(0));
    assert_equal(1, points_to_next_tier(499));
    assert_equal(1500, points_to_next_tier(500));
    assert_equal(0, points_to_next_tier(2000));
}

TEST(test_discount_percent_follows_the_tier) {
    make_ada();
    assert_equal(0, discount_percent(ADA));
    add_points(ADA, 500);
    assert_equal(5, discount_percent(ADA));
    add_points(ADA, 1500);
    assert_equal(10, discount_percent(ADA));
}

TEST(test_session_lasts_thirty_minutes) {
    DateTime start = utc(2026, 3, 4, 9, 0);
    assert_equal(datetime_plus_minutes(start, 30), session_expires_at(start));
}

TEST(test_session_is_invalid_at_the_exact_expiry) {
    DateTime start = utc(2026, 3, 4, 9, 0);
    DateTime expiry = session_expires_at(start);
    assert_true(session_valid(start, datetime_plus_seconds(expiry, -1)));
    assert_false(session_valid(start, expiry));
}

TEST(test_to_utc_converts_the_offset) {
    DateTime moment = at(2026, 3, 1, 1, 30, offset(5, 30));
    assert_equal(utc(2026, 2, 28, 20, 0), to_utc(moment));
}

TEST(test_to_utc_rejects_naive_datetimes) {
    assert_fails(to_utc_local(local(2026, 3, 1, 1, 30)));
}

TEST(test_mask_email_keeps_only_the_first_letter) {
    assert_equal("a****@example.com", mask_email("Alice@Example.com"));
}

TEST(test_display_name_capitalizes_each_word) {
    make_ada();
    assert_equal("Ada Lovelace", display_name(ADA));
}

TEST(test_tier_updates_after_earning_points) {
    make_ada();
    assert_equal("bronze", tier_of(ADA));
    add_points(ADA, 500);
    assert_equal("silver", tier_of(ADA));
}
