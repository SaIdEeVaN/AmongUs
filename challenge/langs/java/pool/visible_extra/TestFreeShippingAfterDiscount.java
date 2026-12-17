import static testkit.Check.*;

import orbitmart.Accounts;
import orbitmart.Billing;

public class TestFreeShippingAfterDiscount {
    public static void test_gold_member_just_under_the_free_shipping_line_pays_shipping() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        Accounts.addPoints("ada@example.com", 2500);
        Billing.Invoice bill = Billing.invoice("ada@example.com", cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1), "US");
        assertEquals(7470, bill.discounted());
        assertEquals(1199, bill.shipping());
    }
}
