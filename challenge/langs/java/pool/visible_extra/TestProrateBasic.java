import static testkit.Check.*;

import orbitmart.Billing;

public class TestProrateBasic {
    public static void test_prorate_charges_for_the_unused_days() {
        assertEquals(2000, Billing.prorate(3000, 10, 30));
    }
}
