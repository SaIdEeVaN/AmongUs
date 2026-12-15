#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_available_is_on_hand_minus_reserved) {
    reserve("ORB-002", 4);
    assert_equal(8, available("ORB-002"));
}

TEST(test_valid_sku_must_be_in_the_catalog) {
    assert_false(valid_sku("ORB-999"));
}

TEST(test_add_stock_rejects_zero) {
    assert_fails(add_stock("ORB-001", 0));
}

TEST(test_add_stock_rejects_fractions) {
    assert_fails(add_stock("ORB-001", 2.5));
}

TEST(test_reserve_rejects_zero_quantity) {
    assert_fails(reserve("ORB-001", 0));
}

TEST(test_reserve_all_remaining_stock) {
    assert_true(reserve("ORB-004", 6));
    assert_equal(0, available("ORB-004"));
}

TEST(test_cached_available_refreshes_after_reserve) {
    assert_equal(20, cached_available("ORB-001"));
    reserve("ORB-001", 5);
    assert_equal(15, cached_available("ORB-001"));
}

TEST(test_cached_available_refreshes_after_add_stock) {
    assert_equal(12, cached_available("ORB-002"));
    add_stock("ORB-002", 8);
    assert_equal(20, cached_available("ORB-002"));
}

TEST(test_release_never_goes_negative) {
    release("ORB-001", 5);
    assert_equal(0, reserved("ORB-001"));
}

TEST(test_commit_reduces_on_hand_and_reserved) {
    reserve("ORB-001", 3);
    commit("ORB-001", 3);
    assert_equal(17, on_hand("ORB-001"));
    assert_equal(0, reserved("ORB-001"));
}

TEST(test_commit_requires_a_reservation) {
    assert_fails(commit("ORB-001", 1));
}

TEST(test_low_stock_includes_the_threshold_itself) {
    reserve("ORB-004", 1); // 6 on hand, 5 available
    assert_true(contains(low_stock(), "ORB-004"));
}

TEST(test_low_stock_ignores_comfortable_stock) {
    assert_equal(0, (low_stock()).count);
}

TEST(test_restock_suggestion_tops_up_to_target) {
    assert_equal(19, restock_suggestion("ORB-004"));
}

TEST(test_restock_suggestion_is_never_negative) {
    assert_equal(0, restock_suggestion("ORB-003"));
}

TEST(test_inventory_value_counts_stock_on_hand) {
    assert_equal(183600, inventory_value());
    reserve("ORB-001", 5);
    assert_equal(183600, inventory_value());
}

TEST(test_bulk_adjust_is_all_or_nothing) {
    assert_fails(bulk_adjust(cart("ORB-001", 5, "ORB-004", -10)));
    assert_equal(20, on_hand("ORB-001"));
}

TEST(test_bulk_adjust_applies_every_delta) {
    bulk_adjust(cart("ORB-001", 5, "ORB-004", -2));
    assert_ints(NUMBERS(on_hand("ORB-001"), on_hand("ORB-004")), 25, 4);
}

TEST(test_search_is_case_insensitive) {
    assert_strings(search("MUG"), "ORB-001");
}

TEST(test_lamp_price) {
    assert_equal(3900, price_of("ORB-005"));
}

TEST(test_backpack_price) {
    assert_equal(6400, price_of("ORB-004"));
}

TEST(test_backpack_weight_is_in_grams) {
    assert_equal(1100, weight_of("ORB-004"));
}

TEST(test_stock_report_shows_available_not_on_hand) {
    reserve("ORB-001", 5);
    StockReport report = stock_report();
    StockRow row = report.rows[0];
    for (int i = 0; i < report.count; i++) {
        if (strcmp(report.rows[i].sku, "ORB-001") == 0) row = report.rows[i];
    }
    assert_ints(NUMBERS(row.on_hand, row.reserved, row.available), 20, 5, 15);
}
