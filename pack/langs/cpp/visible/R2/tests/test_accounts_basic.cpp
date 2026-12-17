#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_register_and_login) {
    accounts::register_user("ada@example.com", "analytic1", "Ada Lovelace");
    assert_true(accounts::login("ada@example.com", "analytic1"));
    assert_false(accounts::login("ada@example.com", "wrongpass1"));
}

TEST(test_register_rejects_bad_email) {
    assert_throws<std::invalid_argument>([&] { accounts::register_user("not-an-email", "analytic1", "Ada"); });
}

TEST(test_register_rejects_weak_password) {
    assert_throws<std::invalid_argument>([&] { accounts::register_user("ada@example.com", "short", "Ada"); });
}

TEST(test_loyalty_tier_by_points) {
    assert_equal("bronze", accounts::tier_for_points(0));
    assert_equal("silver", accounts::tier_for_points(700));
    assert_equal("gold", accounts::tier_for_points(3000));
}

TEST(test_account_locks_after_three_bad_logins) {
    accounts::register_user("bob@example.com", "builder123", "Bob");
    for (int attempt = 0; attempt < 3; attempt++) {
        accounts::login("bob@example.com", "nope");
    }
    assert_false(accounts::login("bob@example.com", "builder123"));
}
