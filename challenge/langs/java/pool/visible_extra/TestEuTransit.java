import static testkit.Check.*;

import orbitmart.Shipping;

public class TestEuTransit {
    public static void test_eu_parcels_take_six_business_days() {
        assertEquals(date(2026, 3, 12), Shipping.estimateDelivery(utc(2026, 3, 4, 10, 0), "EU"));
    }
}
