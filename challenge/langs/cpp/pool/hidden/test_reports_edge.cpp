#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"
#include "orbitmart/billing.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

static const std::string ADA = "ada@example.com";
static const std::string BOB = "bob@example.com";

/** An order shaped like billing's, built directly so these tests only exercise reports. */
static billing::Order makeOrder(int orderId, std::string email, Cart cart, int total, calendar::DateTime when, std::string status, int refunded) {
    billing::Invoice invoice = billing::Invoice{{}, total, total, 0, 0, total};
    return billing::Order{orderId, email, cart, "US", invoice, status, refunded, when};
}

static billing::Order makeOrder(int orderId, std::string email, Cart cart, int total, calendar::DateTime when) {
    return makeOrder(orderId, email, cart, total, when, "paid", 0);
}

TEST(test_net_revenue_subtracts_refunds) {
    billing::Order order = makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 12, 0), "paid", 500);
    assert_equal(2867, reports::net_revenue(order));
}

TEST(test_revenue_by_day_uses_the_utc_day) {
    std::vector<billing::Order> orders = {makeOrder(1, ADA, cart("ORB-001", 2), 3367, at(2026, 3, 2, 23, 30, offset(-5, 0)))};
    assert_equal({"2026-03-03"}, keys(reports::revenue_by_day(orders))); // 04:30 UTC on the 3rd
}

TEST(test_revenue_by_day_groups_orders_from_the_same_day) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 20, 0))};
    assert_equal((std::map<std::string, int>{{"2026-03-02", 3367 + 4009}}), reports::revenue_by_day(orders));
}

TEST(test_top_products_best_seller_first) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-002", 2), 100, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-001", 3), 100, utc(2026, 3, 2, 9, 0))};
    assert_equal({reports::Ranked{"ORB-001", 3}}, reports::top_products(orders, 1));
}

TEST(test_top_products_break_ties_by_sku) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-003", 1), 100, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-002", 1), 100, utc(2026, 3, 2, 9, 0))};
    assert_equal({reports::Ranked{"ORB-002", 1}, reports::Ranked{"ORB-003", 1}}, reports::top_products(orders, 2));
}

TEST(test_top_products_returns_the_requested_count) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-001", 3), 100, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-002", 2, "ORB-003", 1), 100, utc(2026, 3, 2, 9, 0))};
    assert_equal(3, reports::top_products(orders, 3).size());
    assert_equal(1, reports::top_products(orders, 1).size());
}

TEST(test_average_order_value_ignores_cancelled_orders) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 9, 0), "cancelled", 4009)};
    assert_equal(3367, reports::average_order_value(orders));
}

TEST(test_average_order_value_of_nothing_is_zero) {
    assert_equal(0, reports::average_order_value({}));
}

TEST(test_units_sold_ignores_cancelled_orders) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 9, 0), "cancelled", 1500)};
    assert_equal((std::map<std::string, int>{{"ORB-001", 2}}), reports::units_sold(orders));
}

TEST(test_month_range_december) {
    assert_equal(reports::DateRange{date(2026, 12, 1), date(2027, 1, 1)}, reports::month_range(2026, 12));
}

TEST(test_month_range_regular_month) {
    assert_equal(reports::DateRange{date(2026, 3, 1), date(2026, 4, 1)}, reports::month_range(2026, 3));
}

TEST(test_orders_in_month_excludes_the_first_of_next_month) {
    std::vector<billing::Order> orders = {makeOrder(1, ADA, cart("ORB-001", 1), 100, utc(2026, 4, 1, 0, 0))};
    assert_true((reports::orders_in_month(orders, 2026, 3)).empty());
}

TEST(test_orders_in_month_uses_the_utc_date) {
    std::vector<billing::Order> orders = {makeOrder(1, ADA, cart("ORB-001", 1), 100, at(2026, 3, 31, 22, 0, offset(-5, 0)))}; // 03:00 UTC, 1 April
    assert_true((reports::orders_in_month(orders, 2026, 3)).empty());
    assert_equal(1, reports::orders_in_month(orders, 2026, 4).size());
}

TEST(test_to_csv_quotes_commas) {
    reports::Row row = {{"a", "1"}, {"b", "x,y"}};
    assert_equal("a,b\n1,\"x,y\"\n", reports::to_csv({row}, {"a", "b"}));
}

TEST(test_refund_rate_percent) {
    calendar::DateTime when = utc(2026, 3, 2, 8, 0);
    std::vector<billing::Order> orders = {};
    for (int n = 0; n < 3; n++) {
        orders.push_back(makeOrder(n, ADA, cart("ORB-001", 1), 1500, when));
    }
    orders.push_back(makeOrder(9, ADA, cart("ORB-001", 1), 1500, when, "cancelled", 1500));
    assert_equal(25.0, reports::refund_rate(orders));
}

TEST(test_percent_one_decimal_rounds_half_up) {
    assert_equal(6.3, reports::percent_one_decimal(1, 16));
    assert_equal(12.5, reports::percent_one_decimal(1, 8));
}

TEST(test_growth_percent_handles_a_zero_previous_value) {
    assert_nothing(reports::growth_percent(0, 500));
}

TEST(test_growth_percent_sign_and_rounding) {
    assert_equal(25.0, reports::growth_percent(1000, 1250));
    assert_equal(-20.0, reports::growth_percent(1000, 800));
    assert_equal(33.3, reports::growth_percent(3, 4));
}

TEST(test_customer_ranking_highest_spender_first) {
    std::vector<billing::Order> orders = {
        makeOrder(1, ADA, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 8, 0)),
        makeOrder(2, BOB, cart("ORB-004", 1), 7400, utc(2026, 3, 2, 9, 0))};
    std::vector<std::string> emails = {};
    for (reports::Ranked entry : reports::customer_ranking(orders, 2)) {
        emails.push_back(entry.key);
    }
    assert_equal({BOB, ADA}, emails);
}

TEST(test_inventory_valuation_is_in_cents) {
    assert_equal(inventory::inventory_value(), reports::inventory_valuation());
    assert_equal(183600, reports::inventory_valuation());
}
