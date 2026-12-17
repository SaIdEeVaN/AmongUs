import static testkit.Check.*;

import java.util.List;
import java.util.Map;
import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Reports;

public class TestReportsBasic {
    static List<Billing.Order> twoOrders() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        Accounts.register("bob@example.com", "builder123", "Bob");
        Billing.placeOrder("ada@example.com", cart("ORB-001", 2), "US", null, utc(2026, 3, 2, 12, 0));
        Billing.placeOrder("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", null, utc(2026, 3, 3, 12, 0));
        return Billing.allOrders();
    }

    public static void test_revenue_total() {
        assertEquals(3367 + 4009, Reports.revenueTotal(twoOrders()));
    }

    public static void test_top_products_best_seller_first() {
        assertEquals(List.of(new Reports.Ranked("ORB-001", 3), new Reports.Ranked("ORB-006", 2)), Reports.topProducts(twoOrders(), 2));
    }

    public static void test_to_csv_header_first() {
        String text = Reports.toCsv(List.of(Map.of("sku", "ORB-001", "units", 3)), List.of("sku", "units"));
        assertEquals("sku,units", text.lines().findFirst().orElse(""));
    }
}
