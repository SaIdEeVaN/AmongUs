#include "testkit/check.hpp"
#include "orbitmart/shipping.hpp"

using namespace orbitmart;

TEST(test_eu_rate_rounds_half_cents_up) {
    assert_equal(749, shipping::quote(cart("ORB-003", 1), "EU", 800));
}
