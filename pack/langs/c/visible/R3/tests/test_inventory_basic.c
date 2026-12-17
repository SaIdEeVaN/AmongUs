#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_reserve_reduces_available) {
    assert_equal(20, available("ORB-001"));
    assert_true(reserve("ORB-001", 5));
    assert_equal(15, available("ORB-001"));
}

TEST(test_reserve_refuses_more_than_available) {
    assert_false(reserve("ORB-004", 7));
    assert_equal(0, reserved("ORB-004"));
}

TEST(test_add_stock) {
    assert_equal(15, add_stock("ORB-002", 3));
}

TEST(test_valid_sku_format) {
    assert_true(valid_sku("ORB-003"));
    assert_false(valid_sku("XYZ-003"));
}

TEST(test_catalog_price_and_weight) {
    assert_equal(1200, price_of("ORB-001"));
    assert_equal(350, weight_of("ORB-001"));
}
