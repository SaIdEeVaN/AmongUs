import static testkit.Check.*;

import java.util.List;
import orbitmart.Inventory;

public class TestInventoryEdge {
    public static void test_available_is_on_hand_minus_reserved() {
        Inventory.reserve("ORB-002", 4);
        assertEquals(8, Inventory.available("ORB-002"));
    }

    public static void test_valid_sku_must_be_in_the_catalog() {
        assertFalse(Inventory.validSku("ORB-999"));
    }

    public static void test_add_stock_rejects_zero() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.addStock("ORB-001", 0));
    }

    public static void test_add_stock_rejects_fractions() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.addStock("ORB-001", 2.5));
    }

    public static void test_reserve_rejects_zero_quantity() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.reserve("ORB-001", 0));
    }

    public static void test_reserve_all_remaining_stock() {
        assertTrue(Inventory.reserve("ORB-004", 6));
        assertEquals(0, Inventory.available("ORB-004"));
    }

    public static void test_cached_available_refreshes_after_reserve() {
        assertEquals(20, Inventory.cachedAvailable("ORB-001"));
        Inventory.reserve("ORB-001", 5);
        assertEquals(15, Inventory.cachedAvailable("ORB-001"));
    }

    public static void test_cached_available_refreshes_after_add_stock() {
        assertEquals(12, Inventory.cachedAvailable("ORB-002"));
        Inventory.addStock("ORB-002", 8);
        assertEquals(20, Inventory.cachedAvailable("ORB-002"));
    }

    public static void test_release_never_goes_negative() {
        Inventory.release("ORB-001", 5);
        assertEquals(0, Inventory.reserved("ORB-001"));
    }

    public static void test_commit_reduces_on_hand_and_reserved() {
        Inventory.reserve("ORB-001", 3);
        Inventory.commit("ORB-001", 3);
        assertEquals(17, Inventory.onHand("ORB-001"));
        assertEquals(0, Inventory.reserved("ORB-001"));
    }

    public static void test_commit_requires_a_reservation() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.commit("ORB-001", 1));
    }

    public static void test_low_stock_includes_the_threshold_itself() {
        Inventory.reserve("ORB-004", 1); // 6 on hand, 5 available
        assertTrue(Inventory.lowStock().contains("ORB-004"));
    }

    public static void test_low_stock_ignores_comfortable_stock() {
        assertEquals(List.of(), Inventory.lowStock());
    }

    public static void test_restock_suggestion_tops_up_to_target() {
        assertEquals(19, Inventory.restockSuggestion("ORB-004"));
    }

    public static void test_restock_suggestion_is_never_negative() {
        assertEquals(0, Inventory.restockSuggestion("ORB-003"));
    }

    public static void test_inventory_value_counts_stock_on_hand() {
        assertEquals(183600, Inventory.inventoryValue());
        Inventory.reserve("ORB-001", 5);
        assertEquals(183600, Inventory.inventoryValue());
    }

    public static void test_bulk_adjust_is_all_or_nothing() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.bulkAdjust(cart("ORB-001", 5, "ORB-004", -10)));
        assertEquals(20, Inventory.onHand("ORB-001"));
    }

    public static void test_bulk_adjust_applies_every_delta() {
        Inventory.bulkAdjust(cart("ORB-001", 5, "ORB-004", -2));
        assertEquals(List.of(25, 4), List.of(Inventory.onHand("ORB-001"), Inventory.onHand("ORB-004")));
    }

    public static void test_search_is_case_insensitive() {
        assertEquals(List.of("ORB-001"), Inventory.search("MUG"));
    }

    public static void test_lamp_price() {
        assertEquals(3900, Inventory.priceOf("ORB-005"));
    }

    public static void test_backpack_price() {
        assertEquals(6400, Inventory.priceOf("ORB-004"));
    }

    public static void test_backpack_weight_is_in_grams() {
        assertEquals(1100, Inventory.weightOf("ORB-004"));
    }

    public static void test_stock_report_shows_available_not_on_hand() {
        Inventory.reserve("ORB-001", 5);
        Inventory.StockRow row = Inventory.stockReport().stream().filter(r -> r.sku().equals("ORB-001")).findFirst().orElseThrow();
        assertEquals(List.of(20, 5, 15), List.of(row.onHand(), row.reserved(), row.available()));
    }
}
