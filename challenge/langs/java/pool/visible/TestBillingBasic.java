import static testkit.Check.*;

import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Inventory;

public class TestBillingBasic {
    public static void test_line_total() {
        assertEquals(3600, Billing.lineTotal(1200, 3));
    }

    public static void test_format_money() {
        assertEquals("$12.05", Billing.formatMoney(1205));
        assertEquals("-$0.05", Billing.formatMoney(-5));
    }

    public static void test_invoice_us_basic() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        Billing.Invoice bill = Billing.invoice("ada@example.com", cart("ORB-001", 2, "ORB-003", 1), "US");
        assertEquals(3200, bill.subtotal());
        assertEquals(799, bill.shipping());
        assertEquals(224, bill.tax());
        assertEquals(4223, bill.total());
    }

    public static void test_place_order_takes_stock_and_awards_points() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        int orderId = Billing.placeOrder("ada@example.com", cart("ORB-001", 2), "US");
        assertEquals("paid", Billing.getOrder(orderId).status);
        assertEquals(18, Inventory.onHand("ORB-001"));
        assertEquals(33, Accounts.getUser("ada@example.com").points);
    }
}
