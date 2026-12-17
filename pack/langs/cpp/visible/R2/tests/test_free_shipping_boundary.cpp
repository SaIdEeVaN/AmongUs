#include "testkit/check.hpp"
#include "orbitmart/shipping.hpp"

using namespace orbitmart;

TEST(test_shipping_is_free_at_exactly_75_dollars) {
    assert_equal(0, shipping::quote(cart("ORB-001", 1), "US", 7500));
}
