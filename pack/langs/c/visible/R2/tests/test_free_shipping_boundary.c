#include "testkit/check.h"
#include "orbitmart/shipping.h"

TEST(test_shipping_is_free_at_exactly_75_dollars) {
    assert_equal(0, quote(cart("ORB-001", 1), "US", 7500));
}
