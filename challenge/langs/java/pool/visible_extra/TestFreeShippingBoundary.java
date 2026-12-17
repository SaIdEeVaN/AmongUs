import static testkit.Check.*;

import orbitmart.Shipping;

public class TestFreeShippingBoundary {
    public static void test_shipping_is_free_at_exactly_75_dollars() {
        assertEquals(0, Shipping.quote(cart("ORB-001", 1), "US", 7500));
    }
}
