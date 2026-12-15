import static testkit.Check.*;

import java.util.List;
import orbitmart.Billing;

public class TestSplitPaymentBasic {
    public static void test_split_a_hundred_cents_three_ways() {
        assertEquals(List.of(34, 33, 33), Billing.splitPayment(100, 3));
    }
}
