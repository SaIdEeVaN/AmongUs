import static testkit.Check.*;

import orbitmart.Shipping;

public class TestShippingBasic {
    public static void test_base_cost_mid_band() {
        assertEquals(799, Shipping.baseCost(800));
    }

    public static void test_cart_weight() {
        assertEquals(1000, Shipping.cartWeight(cart("ORB-001", 2, "ORB-003", 1)));
    }

    public static void test_quote_us_small_cart() {
        assertEquals(499, Shipping.quote(cart("ORB-001", 1), "US", 1200));
    }

    public static void test_free_shipping_over_threshold() {
        assertEquals(0, Shipping.quote(cart("ORB-004", 1), "US", 9000));
    }

    public static void test_valid_zip_us() {
        assertTrue(Shipping.validZip("62704", "US"));
        assertFalse(Shipping.validZip("6270", "US"));
    }
}
