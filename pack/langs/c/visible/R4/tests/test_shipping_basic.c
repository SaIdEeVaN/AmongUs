#include "testkit/check.h"
#include "orbitmart/shipping.h"

TEST(test_base_cost_mid_band) {
    assert_equal(799, base_cost(800));
}

TEST(test_cart_weight) {
    assert_equal(1000, cart_weight(cart("ORB-001", 2, "ORB-003", 1)));
}

TEST(test_quote_us_small_cart) {
    assert_equal(499, quote(cart("ORB-001", 1), "US", 1200));
}

TEST(test_free_shipping_over_threshold) {
    assert_equal(0, quote(cart("ORB-004", 1), "US", 9000));
}

TEST(test_valid_zip_us) {
    assert_true(valid_zip("62704", "US"));
    assert_false(valid_zip("6270", "US"));
}
