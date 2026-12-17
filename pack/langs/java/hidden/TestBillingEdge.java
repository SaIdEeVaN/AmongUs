import static testkit.Check.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import orbitmart.Accounts;
import orbitmart.Billing;
import orbitmart.Inventory;
import orbitmart.Shipping;

public class TestBillingEdge {
    static final String ADA = "ada@example.com";

    static String makeUser(int points) {
        Accounts.register(ADA, "analytic1", "Ada");
        if (points > 0) {
            Accounts.addPoints(ADA, points);
        }
        return ADA;
    }

    static String makeUser() {
        return makeUser(0);
    }

    public static void test_format_money_pads_the_cents() {
        assertEquals("$1.00", Billing.formatMoney(100));
        assertEquals("$0.07", Billing.formatMoney(7));
    }

    public static void test_line_total_rejects_zero_quantity() {
        assertThrows(IllegalArgumentException.class, () -> Billing.lineTotal(1200, 0));
    }

    public static void test_unknown_sku_is_a_value_error() {
        assertThrows(IllegalArgumentException.class, () -> Billing.cartLines(cart("NOPE-1", 1)));
    }

    public static void test_round_half_up() {
        List<Integer> rounded = new ArrayList<>();
        for (String value : List.of("0.5", "2.5", "3.5", "2.4")) {
            rounded.add(Billing.roundHalfUp(new BigDecimal(value)));
        }
        assertEquals(List.of(1, 3, 4, 2), rounded);
    }

    public static void test_percent_of_rounds_half_up() {
        assertEquals(18, Billing.percentOf(250, 7)); // 17.5
    }

    public static void test_unknown_coupon_is_a_value_error() {
        assertThrows(IllegalArgumentException.class, () -> Billing.couponDiscount(1000, "NOSUCH"));
    }

    public static void test_welcome_coupon_is_ten_percent() {
        assertEquals(1000, Billing.couponDiscount(10000, "WELCOME10"));
    }

    public static void test_fixed_coupon_never_exceeds_the_amount() {
        assertEquals(300, Billing.couponDiscount(300, "FIVEOFF"));
        assertEquals(500, Billing.couponDiscount(1000, "FIVEOFF"));
    }

    public static void test_loyalty_discount_applies_the_tier_percent() {
        makeUser(700); // silver, well clear of the tier edge
        assertEquals(100, Billing.loyaltyDiscount(ADA, 2000));
    }

    public static void test_discounts_apply_coupon_then_loyalty() {
        makeUser(700);
        assertEquals(8550, Billing.discountedSubtotal(ADA, 10000, "WELCOME10"));
    }

    public static void test_us_tax_rate_is_seven_percent() {
        assertEquals(700, Billing.taxFor(10000, "US"));
    }

    public static void test_tax_rounds_half_up() {
        assertEquals(18, Billing.taxFor(250, "US"));
    }

    public static void test_tax_rejects_unknown_region() {
        assertThrows(IllegalArgumentException.class, () -> Billing.taxFor(100, "MARS"));
    }

    public static void test_tax_excludes_shipping() {
        makeUser();
        Billing.Invoice bill = Billing.invoice(ADA, cart("ORB-001", 2), "US");
        assertEquals(168, bill.tax());
    }

    public static void test_free_shipping_uses_the_discounted_subtotal() {
        makeUser(2500); // gold: 10% off
        Map<String, Integer> cart = cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1);
        Billing.Invoice bill = Billing.invoice(ADA, cart, "US");
        assertEquals(List.of(8300, 7470), List.of(bill.subtotal(), bill.discounted())); // over the line before discounts, under it after
        assertTrue(bill.shipping() > 0);
        assertEquals(Shipping.quote(cart, "US", bill.discounted()), bill.shipping());
    }

    public static void test_points_are_one_per_whole_dollar() {
        assertEquals(123, Billing.pointsForTotal(12345));
    }

    public static void test_points_follow_the_final_total_not_the_subtotal() {
        makeUser();
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        int total = Billing.getOrder(orderId).invoice.total();
        assertEquals(total / 100, Accounts.getUser(ADA).points);
    }

    public static void test_place_order_commits_stock() {
        makeUser();
        Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        assertEquals(List.of(18, 0), List.of(Inventory.onHand("ORB-001"), Inventory.reserved("ORB-001")));
    }

    public static void test_failed_order_releases_held_stock() {
        makeUser();
        assertThrows(IllegalArgumentException.class, () -> Billing.placeOrder(ADA, cart("ORB-001", 1, "ORB-004", 7), "US"));
        assertEquals(0, Inventory.reserved("ORB-001"));
    }

    public static void test_cancel_returns_stock_to_the_shelf() {
        makeUser();
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        int before = Inventory.onHand("ORB-001");
        Billing.cancelOrder(orderId);
        assertEquals(before + 2, Inventory.onHand("ORB-001"));
    }

    public static void test_cancel_requires_a_paid_order() {
        makeUser();
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        Billing.cancelOrder(orderId);
        assertThrows(IllegalArgumentException.class, () -> Billing.cancelOrder(orderId));
    }

    public static void test_refund_can_equal_the_remaining_balance() {
        makeUser();
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        int total = Billing.getOrder(orderId).invoice.total();
        Billing.refund(orderId, 1000);
        Billing.refund(orderId, total - 1000);
        assertEquals("refunded", Billing.getOrder(orderId).status);
    }

    public static void test_refund_cannot_exceed_the_total() {
        makeUser();
        int orderId = Billing.placeOrder(ADA, cart("ORB-001", 2), "US");
        assertThrows(IllegalArgumentException.class, () -> Billing.refund(orderId, 3368));
    }

    public static void test_split_payment_gives_the_remainder_to_the_first_shares() {
        assertEquals(List.of(34, 33, 33), Billing.splitPayment(100, 3));
        assertEquals(List.of(3, 3, 2, 2), Billing.splitPayment(10, 4));
    }

    public static void test_prorate_charges_the_remaining_days() {
        assertEquals(2000, Billing.prorate(3000, 10, 30));
    }

    public static void test_prorate_full_period_costs_nothing() {
        assertEquals(0, Billing.prorate(1000, 30, 30));
    }
}
