#include "testkit/check.hpp"
#include "orbitmart/shipping.hpp"

using namespace orbitmart;

TEST(test_base_cost_mid_band) {
    assert_equal(799, shipping::base_cost(800));
}

TEST(test_cart_weight) {
    assert_equal(1000, shipping::cart_weight(cart("ORB-001", 2, "ORB-003", 1)));
}

TEST(test_quote_us_small_cart) {
    assert_equal(499, shipping::quote(cart("ORB-001", 1), "US", 1200));
}

TEST(test_free_shipping_over_threshold) {
    assert_equal(0, shipping::quote(cart("ORB-004", 1), "US", 9000));
}

TEST(test_valid_zip_us) {
    assert_true(shipping::valid_zip("62704", "US"));
    assert_false(shipping::valid_zip("6270", "US"));
}
