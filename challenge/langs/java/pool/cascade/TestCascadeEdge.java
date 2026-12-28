import static testkit.Check.*;

import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Reports;

/** Behaviour a Cascade breaks: each of these needs both halves of its patch to fail. */
public class TestCascadeEdge {
    static final String ADA = "ada@example.com";

    public static void test_a_gold_customer_pays_ten_percent_less_for_goods() {
        Accounts.register(ADA, "analytic1", "Ada");
        Accounts.addPoints(ADA, 2500);
        Billing.Invoice bill = Billing.invoice(ADA, cart("ORB-005", 2), "US");
        assertEquals(bill.subtotal() - bill.subtotal() / 10, bill.discounted());
    }

    public static void test_a_cancelled_order_earns_no_revenue() {
        Accounts.register(ADA, "analytic1", "Ada");
        Billing.cancelOrder(Billing.placeOrder(ADA, cart("ORB-001", 2), "US"));
        assertEquals(0, Reports.revenueTotal(Billing.allOrders()));
    }
}
