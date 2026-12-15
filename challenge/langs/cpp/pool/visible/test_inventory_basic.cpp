#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_reserve_reduces_available) {
    assert_equal(20, inventory::available("ORB-001"));
    assert_true(inventory::reserve("ORB-001", 5));
    assert_equal(15, inventory::available("ORB-001"));
}

TEST(test_reserve_refuses_more_than_available) {
    assert_false(inventory::reserve("ORB-004", 7));
    assert_equal(0, inventory::reserved("ORB-004"));
}

TEST(test_add_stock) {
    assert_equal(15, inventory::add_stock("ORB-002", 3));
}

TEST(test_valid_sku_format) {
    assert_true(inventory::valid_sku("ORB-003"));
    assert_false(inventory::valid_sku("XYZ-003"));
}

TEST(test_catalog_price_and_weight) {
    assert_equal(1200, inventory::price_of("ORB-001"));
    assert_equal(350, inventory::weight_of("ORB-001"));
}
