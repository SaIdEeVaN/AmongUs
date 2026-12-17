#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_register_and_login) {
    register_user("ada@example.com", "analytic1", "Ada Lovelace");
    assert_true(login("ada@example.com", "analytic1"));
    assert_false(login("ada@example.com", "wrongpass1"));
}

TEST(test_register_rejects_bad_email) {
    assert_fails(register_user("not-an-email", "analytic1", "Ada"));
}

TEST(test_register_rejects_weak_password) {
    assert_fails(register_user("ada@example.com", "short", "Ada"));
}

TEST(test_loyalty_tier_by_points) {
    assert_equal("bronze", tier_for_points(0));
    assert_equal("silver", tier_for_points(700));
    assert_equal("gold", tier_for_points(3000));
}

TEST(test_account_locks_after_three_bad_logins) {
    register_user("bob@example.com", "builder123", "Bob");
    for (int attempt = 0; attempt < 3; attempt++) {
        login("bob@example.com", "nope");
    }
    assert_false(login("bob@example.com", "builder123"));
}
