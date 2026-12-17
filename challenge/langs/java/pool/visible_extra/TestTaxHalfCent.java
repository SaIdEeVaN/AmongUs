import static testkit.Check.*;

import orbitmart.Billing;

public class TestTaxHalfCent {
    public static void test_tax_on_two_fifty_rounds_up() {
        assertEquals(18, Billing.taxFor(250, "US"));
    }
}
