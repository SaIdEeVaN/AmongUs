import static testkit.Check.*;

import orbitmart.Shipping;

public class TestEuShippingRounding {
    public static void test_eu_rate_rounds_half_cents_up() {
        assertEquals(749, Shipping.quote(cart("ORB-003", 1), "EU", 800));
    }
}
