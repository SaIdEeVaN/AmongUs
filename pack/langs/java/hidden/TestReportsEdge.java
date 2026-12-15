import static testkit.Check.*;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import orbitmart.Billing;
import orbitmart.Inventory;
import orbitmart.Reports;

public class TestReportsEdge {
    static final String ADA = "ada@example.com";
    static final String BOB = "bob@example.com";

    /** An order shaped like billing's, built directly so these tests only exercise reports. */
    static Billing.Order makeOrder(int orderId, String email, Map<String, Integer> cart, int total, OffsetDateTime when, String status, int refunded) {
        Billing.Invoice invoice = new Billing.Invoice(List.of(), total, total, 0, 0, total);
        return new Billing.Order(orderId, email, cart, "US", invoice, status, refunded, when);
    }

    static Billing.Order makeOrder(int orderId, String email, Map<String, Integer> cart, int total, OffsetDateTime when) {
        return makeOrder(orderId, email, cart, total, when, "paid", 0);
    }

    public static void test_net_revenue_subtracts_refunds() {
        Billing.Order order = makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 12, 0), "paid", 500);
        assertEquals(2867, Reports.netRevenue(order));
    }

    public static void test_revenue_by_day_uses_the_utc_day() {
        List<Billing.Order> orders = List.of(makeOrder(1, ADA, cart("ORB-001", 2), 3367, at(2026, 3, 2, 23, 30, offset(-5, 0))));
        assertEquals(List.of("2026-03-03"), List.copyOf(Reports.revenueByDay(orders).keySet())); // 04:30 UTC on the 3rd
    }

    public static void test_revenue_by_day_groups_orders_from_the_same_day() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 20, 0)));
        assertEquals(Map.of("2026-03-02", 3367 + 4009), Reports.revenueByDay(orders));
    }

    public static void test_top_products_best_seller_first() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-002", 2), 100, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-001", 3), 100, utc(2026, 3, 2, 9, 0)));
        assertEquals(List.of(new Reports.Ranked("ORB-001", 3)), Reports.topProducts(orders, 1));
    }

    public static void test_top_products_break_ties_by_sku() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-003", 1), 100, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-002", 1), 100, utc(2026, 3, 2, 9, 0)));
        assertEquals(List.of(new Reports.Ranked("ORB-002", 1), new Reports.Ranked("ORB-003", 1)), Reports.topProducts(orders, 2));
    }

    public static void test_top_products_returns_the_requested_count() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-001", 3), 100, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-002", 2, "ORB-003", 1), 100, utc(2026, 3, 2, 9, 0)));
        assertEquals(3, Reports.topProducts(orders, 3).size());
        assertEquals(1, Reports.topProducts(orders, 1).size());
    }

    public static void test_average_order_value_ignores_cancelled_orders() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-006", 2), 4009, utc(2026, 3, 2, 9, 0), "cancelled", 4009));
        assertEquals(3367, Reports.averageOrderValue(orders));
    }

    public static void test_average_order_value_of_nothing_is_zero() {
        assertEquals(0, Reports.averageOrderValue(List.of()));
    }

    public static void test_units_sold_ignores_cancelled_orders() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-001", 2), 3367, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 9, 0), "cancelled", 1500));
        assertEquals(Map.of("ORB-001", 2), Reports.unitsSold(orders));
    }

    public static void test_month_range_december() {
        assertEquals(new Reports.DateRange(date(2026, 12, 1), date(2027, 1, 1)), Reports.monthRange(2026, 12));
    }

    public static void test_month_range_regular_month() {
        assertEquals(new Reports.DateRange(date(2026, 3, 1), date(2026, 4, 1)), Reports.monthRange(2026, 3));
    }

    public static void test_orders_in_month_excludes_the_first_of_next_month() {
        List<Billing.Order> orders = List.of(makeOrder(1, ADA, cart("ORB-001", 1), 100, utc(2026, 4, 1, 0, 0)));
        assertEquals(List.of(), Reports.ordersInMonth(orders, 2026, 3));
    }

    public static void test_orders_in_month_uses_the_utc_date() {
        List<Billing.Order> orders = List.of(makeOrder(1, ADA, cart("ORB-001", 1), 100, at(2026, 3, 31, 22, 0, offset(-5, 0)))); // 03:00 UTC, 1 April
        assertEquals(List.of(), Reports.ordersInMonth(orders, 2026, 3));
        assertEquals(1, Reports.ordersInMonth(orders, 2026, 4).size());
    }

    public static void test_to_csv_quotes_commas() {
        Map<String, Object> row = Map.of("a", 1, "b", "x,y");
        assertEquals("a,b\n1,\"x,y\"\n", Reports.toCsv(List.of(row), List.of("a", "b")));
    }

    public static void test_refund_rate_percent() {
        OffsetDateTime when = utc(2026, 3, 2, 8, 0);
        List<Billing.Order> orders = new ArrayList<>();
        for (int n = 0; n < 3; n++) {
            orders.add(makeOrder(n, ADA, cart("ORB-001", 1), 1500, when));
        }
        orders.add(makeOrder(9, ADA, cart("ORB-001", 1), 1500, when, "cancelled", 1500));
        assertEquals(25.0, Reports.refundRate(orders));
    }

    public static void test_percent_one_decimal_rounds_half_up() {
        assertEquals(6.3, Reports.percentOneDecimal(1, 16));
        assertEquals(12.5, Reports.percentOneDecimal(1, 8));
    }

    public static void test_growth_percent_handles_a_zero_previous_value() {
        assertNull(Reports.growthPercent(0, 500));
    }

    public static void test_growth_percent_sign_and_rounding() {
        assertEquals(25.0, (double) Reports.growthPercent(1000, 1250));
        assertEquals(-20.0, (double) Reports.growthPercent(1000, 800));
        assertEquals(33.3, (double) Reports.growthPercent(3, 4));
    }

    public static void test_customer_ranking_highest_spender_first() {
        List<Billing.Order> orders = List.of(
            makeOrder(1, ADA, cart("ORB-001", 1), 1500, utc(2026, 3, 2, 8, 0)),
            makeOrder(2, BOB, cart("ORB-004", 1), 7400, utc(2026, 3, 2, 9, 0)));
        List<String> emails = new ArrayList<>();
        for (Reports.Ranked entry : Reports.customerRanking(orders, 2)) {
            emails.add(entry.key());
        }
        assertEquals(List.of(BOB, ADA), emails);
    }

    public static void test_inventory_valuation_is_in_cents() {
        assertEquals(Inventory.inventoryValue(), Reports.inventoryValuation());
        assertEquals(183600, Reports.inventoryValuation());
    }
}
