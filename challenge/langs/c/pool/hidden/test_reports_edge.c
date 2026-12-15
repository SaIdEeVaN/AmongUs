#include "testkit/check.h"
#include "orbitmart/inventory.h"
#include "orbitmart/billing.h"
#include "orbitmart/reports.h"

static const char* const ADA = "ada@example.com";
static const char* const BOB = "bob@example.com";

/* An order shaped like billing's, built directly so these tests only exercise reports. */
static Order order_with(int order_id, const char* email, Cart cart, int total, DateTime when, const char* status, int refunded) {
    Order order;
    memset(&order, 0, sizeof order);
    order.id = order_id;
    snprintf(order.email, sizeof order.email, "%s", email);
    order.cart = cart;
    snprintf(order.region, sizeof order.region, "US");
    order.invoice.subtotal = order.invoice.discounted = order.invoice.total = total;
    snprintf(order.status, sizeof order.status, "%s", status);
    order.refunded = refunded;
    order.has_placed_at = true;
    order.placed_at = when;
    return order;
}

static Order paid(int order_id, const char* email, Cart cart, int total, DateTime when) {
    return order_with(order_id, email, cart, total, when, "paid", 0);
}

TEST(test_net_revenue_subtracts_refunds) {
    Order order = order_with(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 12, 0), "paid", 500);
    assert_equal(2867, net_revenue(&order));
}

TEST(test_revenue_by_day_uses_the_utc_day) {
    Order orders[] = {paid(1, ADA, cart("ORB-001", 2), 3367, at(2026, 3, 2, 23, 30, offset(-5, 0)))};
    DayTotals days = revenue_by_day(orders, COUNT(orders));
    assert_equal(1, days.count);
    assert_equal("2026-03-03", days.items[0].day);  /* 04:30 UTC on the 3rd */
}

TEST(test_revenue_by_day_groups_orders_from_the_same_day) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        paid(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 20, 0)),
    };
    DayTotals days = revenue_by_day(orders, COUNT(orders));
    assert_equal(1, days.count);
    assert_equal("2026-03-02", days.items[0].day);
    assert_equal(3367 + 4009, days.items[0].cents);
}

TEST(test_top_products_best_seller_first) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-002", 2), 100, utc(2026, 3, 2, 8, 0)),
        paid(2, BOB, cart("ORB-001", 3), 100, utc(2026, 3, 2, 9, 0)),
    };
    RankedList top = top_products(orders, COUNT(orders), 1);
    assert_equal(1, top.count);
    assert_equal("ORB-001", top.items[0].key);
    assert_equal(3, top.items[0].amount);
}

TEST(test_top_products_break_ties_by_sku) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-003", 1), 100, utc(2026, 3, 2, 8, 0)),
        paid(2, BOB, cart("ORB-002", 1), 100, utc(2026, 3, 2, 9, 0)),
    };
    RankedList top = top_products(orders, COUNT(orders), 2);
    assert_equal(2, top.count);
    assert_equal("ORB-002", top.items[0].key);
    assert_equal("ORB-003", top.items[1].key);
    assert_ints(NUMBERS(top.items[0].amount, top.items[1].amount), 1, 1);
}

TEST(test_top_products_returns_the_requested_count) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-001", 3), 100, utc(2026, 3, 2, 8, 0)),
        paid(2, BOB, cart("ORB-002", 2, "ORB-003", 1), 100, utc(2026, 3, 2, 9, 0)),
    };
    assert_equal(3, top_products(orders, COUNT(orders), 3).count);
    assert_equal(1, top_products(orders, COUNT(orders), 1).count);
}

TEST(test_average_order_value_ignores_cancelled_orders) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        order_with(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 9, 0), "cancelled", 4009),
    };
    assert_equal(3367, average_order_value(orders, COUNT(orders)));
}

TEST(test_average_order_value_of_nothing_is_zero) {
    assert_equal(0, average_order_value(NULL, 0));
}

TEST(test_units_sold_ignores_cancelled_orders) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
        order_with(2, BOB, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 9, 0), "cancelled", 1500),
    };
    RankedList sold = units_sold(orders, COUNT(orders));
    assert_equal(1, sold.count);
    assert_equal("ORB-001", sold.items[0].key);
    assert_equal(2, sold.items[0].amount);
}

TEST(test_month_range_december) {
    DateRange range = month_range(2026, 12);
    assert_equal(date(2026, 12, 1), range.start);
    assert_equal(date(2027, 1, 1), range.end);
}

TEST(test_month_range_regular_month) {
    DateRange range = month_range(2026, 3);
    assert_equal(date(2026, 3, 1), range.start);
    assert_equal(date(2026, 4, 1), range.end);
}

TEST(test_orders_in_month_excludes_the_first_of_next_month) {
    Order orders[] = {paid(1, ADA, cart("ORB-001", 1), 100, utc(2026, 4, 1, 0, 0))};
    assert_equal(0, orders_in_month(orders, COUNT(orders), 2026, 3).count);
}

TEST(test_orders_in_month_uses_the_utc_date) {
    Order orders[] = {paid(1, ADA, cart("ORB-001", 1), 100, at(2026, 3, 31, 22, 0, offset(-5, 0)))};  /* 03:00 UTC, 1 April */
    assert_equal(0, orders_in_month(orders, COUNT(orders), 2026, 3).count);
    assert_equal(1, orders_in_month(orders, COUNT(orders), 2026, 4).count);
}

TEST(test_to_csv_quotes_commas) {
    Row rows[] = {{{"a", "b"}, {"1", "x,y"}, 2}};
    const char* columns[] = {"a", "b"};
    assert_equal("a,b\n1,\"x,y\"\n", to_csv(rows, COUNT(rows), columns, COUNT(columns)));
}

TEST(test_refund_rate_percent) {
    DateTime when = utc(2026, 3, 2, 8, 0);
    Order orders[4];
    for (int n = 0; n < 3; n++) {
        orders[n] = paid(n, ADA, cart("ORB-001", 1), 1500, when);
    }
    orders[3] = order_with(9, ADA, cart("ORB-001", 1), 1500, when, "cancelled", 1500);
    assert_equal(25.0, refund_rate(orders, COUNT(orders)));
}

TEST(test_percent_one_decimal_rounds_half_up) {
    assert_equal(6.3, percent_one_decimal(1, 16));
    assert_equal(12.5, percent_one_decimal(1, 8));
}

TEST(test_growth_percent_handles_a_zero_previous_value) {
    double percent = 0;
    assert_false(growth_percent(0, 500, &percent));
}

TEST(test_growth_percent_sign_and_rounding) {
    double percent = 0;
    assert_true(growth_percent(1000, 1250, &percent));
    assert_equal(25.0, percent);
    assert_true(growth_percent(1000, 800, &percent));
    assert_equal(-20.0, percent);
    assert_true(growth_percent(3, 4, &percent));
    assert_equal(33.3, percent);
}

TEST(test_customer_ranking_highest_spender_first) {
    Order orders[] = {
        paid(1, ADA, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 8, 0)),
        paid(2, BOB, cart("ORB-004", 1), 7400, utc(2026, 3, 2, 9, 0)),
    };
    RankedList ranked = customer_ranking(orders, COUNT(orders), 2);
    assert_equal(2, ranked.count);
    assert_equal(BOB, ranked.items[0].key);
    assert_equal(ADA, ranked.items[1].key);
}

TEST(test_inventory_valuation_is_in_cents) {
    assert_equal(inventory_value(), inventory_valuation());
    assert_equal(183600, inventory_valuation());
}
