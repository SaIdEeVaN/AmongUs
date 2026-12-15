#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_available_is_on_hand_minus_reserved) {
    inventory::reserve("ORB-002", 4);
    assert_equal(8, inventory::available("ORB-002"));
}

TEST(test_valid_sku_must_be_in_the_catalog) {
    assert_false(inventory::valid_sku("ORB-999"));
}

TEST(test_add_stock_rejects_zero) {
    assert_throws<std::invalid_argument>([&] { inventory::add_stock("ORB-001", 0); });
}

TEST(test_add_stock_rejects_fractions) {
    assert_throws<std::invalid_argument>([&] { inventory::add_stock("ORB-001", 2.5); });
}

TEST(test_reserve_rejects_zero_quantity) {
    assert_throws<std::invalid_argument>([&] { inventory::reserve("ORB-001", 0); });
}

TEST(test_reserve_all_remaining_stock) {
    assert_true(inventory::reserve("ORB-004", 6));
    assert_equal(0, inventory::available("ORB-004"));
}

TEST(test_cached_available_refreshes_after_reserve) {
    assert_equal(20, inventory::cached_available("ORB-001"));
    inventory::reserve("ORB-001", 5);
    assert_equal(15, inventory::cached_available("ORB-001"));
}

TEST(test_cached_available_refreshes_after_add_stock) {
    assert_equal(12, inventory::cached_available("ORB-002"));
    inventory::add_stock("ORB-002", 8);
    assert_equal(20, inventory::cached_available("ORB-002"));
}

TEST(test_release_never_goes_negative) {
    inventory::release("ORB-001", 5);
    assert_equal(0, inventory::reserved("ORB-001"));
}

TEST(test_commit_reduces_on_hand_and_reserved) {
    inventory::reserve("ORB-001", 3);
    inventory::commit("ORB-001", 3);
    assert_equal(17, inventory::on_hand("ORB-001"));
    assert_equal(0, inventory::reserved("ORB-001"));
}

TEST(test_commit_requires_a_reservation) {
    assert_throws<std::invalid_argument>([&] { inventory::commit("ORB-001", 1); });
}

TEST(test_low_stock_includes_the_threshold_itself) {
    inventory::reserve("ORB-004", 1); // 6 on hand, 5 available
    assert_true(contains(inventory::low_stock(), "ORB-004"));
}

TEST(test_low_stock_ignores_comfortable_stock) {
    assert_true((inventory::low_stock()).empty());
}

TEST(test_restock_suggestion_tops_up_to_target) {
    assert_equal(19, inventory::restock_suggestion("ORB-004"));
}

TEST(test_restock_suggestion_is_never_negative) {
    assert_equal(0, inventory::restock_suggestion("ORB-003"));
}

TEST(test_inventory_value_counts_stock_on_hand) {
    assert_equal(183600, inventory::inventory_value());
    inventory::reserve("ORB-001", 5);
    assert_equal(183600, inventory::inventory_value());
}

TEST(test_bulk_adjust_is_all_or_nothing) {
    assert_throws<std::invalid_argument>([&] { inventory::bulk_adjust({{"ORB-001", 5}, {"ORB-004", -10}}); });
    assert_equal(20, inventory::on_hand("ORB-001"));
}

TEST(test_bulk_adjust_applies_every_delta) {
    inventory::bulk_adjust({{"ORB-001", 5}, {"ORB-004", -2}});
    assert_equal({25, 4}, std::vector{inventory::on_hand("ORB-001"), inventory::on_hand("ORB-004")});
}

TEST(test_search_is_case_insensitive) {
    assert_equal({"ORB-001"}, inventory::search("MUG"));
}

TEST(test_lamp_price) {
    assert_equal(3900, inventory::price_of("ORB-005"));
}

TEST(test_backpack_price) {
    assert_equal(6400, inventory::price_of("ORB-004"));
}

TEST(test_backpack_weight_is_in_grams) {
    assert_equal(1100, inventory::weight_of("ORB-004"));
}

TEST(test_stock_report_shows_available_not_on_hand) {
    inventory::reserve("ORB-001", 5);
    inventory::StockRow row = inventory::stock_report().front();
    for (const inventory::StockRow& candidate : inventory::stock_report()) {
        if (candidate.sku == "ORB-001") row = candidate;
    }
    assert_equal({20, 5, 15}, std::vector{row.on_hand, row.reserved, row.available});
}
