import static testkit.Check.*;

import java.util.ArrayList;
import java.util.List;
import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Inventory;
import orbitmart.Reports;
import orbitmart.Shipping;

/** Behaviour that must keep working. Not tied to any single bug or sabotage. */
public class TestRegression {
    static final String ADA = "ada@example.com";

    public static void test_register_and_login_round_trip() {
        Accounts.register(ADA, "analytic1", "Ada");
        assertTrue(Accounts.login(ADA, "analytic1"));
        assertFalse(Accounts.login("nobody@example.com", "analytic1"));
    }

    public static void test_invoice_with_welcome_coupon() {
        Accounts.register(ADA, "analytic1", "Ada");
        Billing.Invoice bill = Billing.invoice(ADA, cart("ORB-001", 2, "ORB-003", 1), "US", "WELCOME10");
        assertEquals(List.of(2880, 799, 202, 3881), List.of(bill.discounted(), bill.shipping(), bill.tax(), bill.total()));
    }

    public static void test_insufficient_stock_is_rejected() {
        Accounts.register(ADA, "analytic1", "Ada");
        assertThrows(IllegalArgumentException.class, () -> Billing.placeOrder(ADA, cart("ORB-004", 7), "US"));
    }

    public static void test_partial_refund_keeps_the_order_paid() {
        Accounts.register(ADA, "analytic1", "Ada");
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        assertEquals(100, Billing.refund(orderId, 100));
        assertEquals("paid", Billing.getOrder(orderId).status);
    }

    public static void test_cancel_refunds_the_whole_total() {
        Accounts.register(ADA, "analytic1", "Ada");
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        assertEquals(3367, Billing.cancelOrder(orderId));
    }

    public static void test_summary_headline_numbers() {
        Accounts.register(ADA, "analytic1", "Ada");
        Accounts.register("bob@example.com", "builder123", "Bob");
        Billing.placeOrder(ADA, cart("ORB-001", 2), "US", null, utc(2026, 3, 2, 12, 0));
        Billing.placeOrder("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", null, utc(2026, 3, 3, 12, 0));
        assertEquals(new Reports.Summary(2, 7376, 3688, List.of(new Reports.Ranked("ORB-001", 3))), Reports.summary(Billing.allOrders()));
    }

    public static void test_inventory_search_finds_partial_names() {
        assertEquals(List.of("ORB-003"), Inventory.search("nebula"));
    }

    public static void test_stock_report_lists_every_sku() {
        List<String> skus = new ArrayList<>();
        for (Inventory.StockRow row : Inventory.stockReport()) {
            skus.add(row.sku());
        }
        assertEquals(new ArrayList<>(Inventory.CATALOG.keySet()), skus);
    }

    public static void test_email_masking_and_name_display_work_together() {
        Accounts.register("Grace.Hopper@example.com", "cobol1959", "grace hopper");
        assertEquals("Grace Hopper", Accounts.displayName("grace.hopper@example.com"));
    }

    public static void test_initials_come_from_the_display_name() {
        Accounts.register("grace.hopper@example.com", "cobol1959", "grace brewster hopper");
        assertEquals("GBH", Accounts.initials("grace.hopper@example.com"));
    }

    public static void test_session_valid_inside_the_window() {
        assertTrue(Accounts.sessionValid(utc(2026, 3, 4, 9, 0), utc(2026, 3, 4, 9, 10)));
    }

    public static void test_delivery_estimate_for_a_same_day_us_order() {
        assertEquals("2026-03-09", Shipping.estimateDelivery(utc(2026, 3, 4, 10, 0), "US").toString());
    }

    public static void test_percent_one_decimal_handles_whole_numbers() {
        assertEquals(25.0, Reports.percentOneDecimal(1, 4));
    }
}
