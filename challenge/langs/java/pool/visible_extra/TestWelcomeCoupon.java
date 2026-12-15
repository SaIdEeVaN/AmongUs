import static testkit.Check.*;

import orbitmart.Billing;

public class TestWelcomeCoupon {
    public static void test_welcome_coupon_takes_ten_percent() {
        assertEquals(1000, Billing.couponDiscount(10000, "WELCOME10"));
    }
}
