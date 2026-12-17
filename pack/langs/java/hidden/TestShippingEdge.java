import static testkit.Check.*;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import orbitmart.Shipping;

public class TestShippingEdge {
    static final OffsetDateTime WED = utc(2026, 3, 4, 10, 0);

    static List<Integer> costs(int... weights) {
        List<Integer> out = new ArrayList<>();
        for (int weight : weights) {
            out.add(Shipping.baseCost(weight));
        }
        return out;
    }

    public static void test_base_cost_of_nothing_is_zero() {
        assertEquals(0, Shipping.baseCost(0));
    }

    public static void test_base_cost_band_edges() {
        assertEquals(List.of(499, 799, 799, 1199, 1199, 1999, 1999), costs(500, 501, 1000, 1001, 2000, 2001, 5000));
    }

    public static void test_overweight_rounds_up_to_the_next_kilo() {
        assertEquals(List.of(2399, 2399, 2799), costs(5001, 6000, 6001));
    }

    public static void test_region_cost_rounds_half_up() {
        assertEquals(749, Shipping.regionCost(499, "EU"));
        assertEquals(1799, Shipping.regionCost(1199, "EU"));
    }

    public static void test_region_multiplier_india() {
        assertEquals(1200, Shipping.regionCost(1000, "IN"));
    }

    public static void test_free_shipping_starts_exactly_at_the_threshold() {
        Map<String, Integer> cart = cart("ORB-001", 1);
        assertEquals(499, Shipping.quote(cart, "US", 7499));
        assertEquals(0, Shipping.quote(cart, "US", 7500));
    }

    public static void test_quote_rejects_unknown_region() {
        assertThrows(IllegalArgumentException.class, () -> Shipping.quote(cart("ORB-001", 1), "MARS", 100));
    }

    public static void test_empty_cart_ships_for_free() {
        assertEquals(0, Shipping.quote(cart(), "US", 0));
    }

    public static void test_cart_weight_counts_quantity() {
        assertEquals(1050, Shipping.cartWeight(cart("ORB-001", 3)));
    }

    public static void test_india_zip_has_six_digits() {
        assertTrue(Shipping.validZip("560001", "IN"));
        assertFalse(Shipping.validZip("56000", "IN"));
    }

    public static void test_eu_zip_allows_four_or_five_digits() {
        assertTrue(Shipping.validZip("1011", "EU"));
        assertTrue(Shipping.validZip("10115", "EU"));
        assertFalse(Shipping.validZip("101", "EU"));
    }

    public static void test_business_days_skip_the_weekend() {
        assertEquals(date(2026, 3, 9), Shipping.addBusinessDays(date(2026, 3, 6), 1));
    }

    public static void test_cutoff_hour_is_exclusive() {
        assertEquals(date(2026, 3, 4), Shipping.shipDate(WED.withHour(13).withMinute(59)));
        assertEquals(date(2026, 3, 5), Shipping.shipDate(WED.withHour(14).withMinute(0)));
    }

    public static void test_cutoff_uses_the_utc_hour() {
        assertEquals(date(2026, 3, 4), Shipping.shipDate(WED.withHour(9)));
    }

    public static void test_weekend_orders_ship_monday() {
        assertEquals(date(2026, 3, 9), Shipping.shipDate(utc(2026, 3, 7, 9, 0)));
    }

    public static void test_us_transit_is_three_business_days() {
        assertEquals(date(2026, 3, 9), Shipping.estimateDelivery(WED, "US"));
    }

    public static void test_eu_transit_is_six_business_days() {
        assertEquals(Shipping.addBusinessDays(Shipping.shipDate(WED), 6), Shipping.estimateDelivery(WED, "EU"));
    }

    public static void test_late_orders_start_transit_the_next_day() {
        assertEquals(date(2026, 3, 10), Shipping.estimateDelivery(WED.withHour(15), "US"));
    }

    public static void test_pick_carrier_two_kilo_boundary() {
        assertEquals("speedy", Shipping.pickCarrier(2000, "US"));
        assertEquals("freight", Shipping.pickCarrier(2001, "US"));
    }

    public static void test_tracking_number_is_zero_padded() {
        assertEquals("ORB-SPEEDY-000042", Shipping.trackingNumber(42, "speedy"));
    }

    public static void test_parse_address_rejects_an_empty_part() {
        assertThrows(IllegalArgumentException.class, () -> Shipping.parseAddress("1 Main St,,62704"));
    }

    public static void test_parse_address_splits_three_parts() {
        assertEquals(new Shipping.Address("12 Main St", "Springfield", "62704"), Shipping.parseAddress("12 Main St, Springfield, 62704"));
    }

    public static void test_format_weight_in_kilograms() {
        assertEquals("1.25 kg", Shipping.formatWeight(1250));
    }
}
