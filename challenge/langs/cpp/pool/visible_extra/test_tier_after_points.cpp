#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_tier_follows_new_points) {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    assert_equal("bronze", accounts::tier_of("ada@example.com"));
    accounts::add_points("ada@example.com", 500);
    assert_equal("silver", accounts::tier_of("ada@example.com"));
}
