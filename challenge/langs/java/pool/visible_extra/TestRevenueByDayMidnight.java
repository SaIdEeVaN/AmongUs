import static testkit.Check.*;

import java.util.List;
import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Reports;

public class TestRevenueByDayMidnight {
    public static void test_late_evening_orders_count_on_the_next_utc_day() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        Billing.placeOrder("ada@example.com", cart("ORB-001", 1), "US", null, at(2026, 3, 2, 22, 0, offset(-5, 0))); // 03:00 UTC on the 3rd
        assertEquals(List.of("2026-03-03"), List.copyOf(Reports.revenueByDay(Billing.allOrders()).keySet()));
    }
}
