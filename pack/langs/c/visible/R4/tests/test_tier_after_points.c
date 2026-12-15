#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_tier_follows_new_points) {
    register_user("ada@example.com", "analytic1", "Ada");
    assert_equal("bronze", tier_of("ada@example.com"));
    add_points("ada@example.com", 500);
    assert_equal("silver", tier_of("ada@example.com"));
}
