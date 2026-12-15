#include "testkit/check.h"
#include "orbitmart/shipping.h"

TEST(test_eu_rate_rounds_half_cents_up) {
    assert_equal(749, quote(cart("ORB-003", 1), "EU", 800));
}
