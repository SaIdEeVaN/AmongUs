#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_silver_starts_at_500_points) {
    assert_equal("silver", tier_for_points(500));
}
