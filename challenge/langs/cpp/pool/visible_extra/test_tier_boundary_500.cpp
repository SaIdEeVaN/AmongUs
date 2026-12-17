#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_silver_starts_at_500_points) {
    assert_equal("silver", accounts::tier_for_points(500));
}
