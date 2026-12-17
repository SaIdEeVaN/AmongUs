import static testkit.Check.*;

import orbitmart.Inventory;

public class TestInventoryBasic {
    public static void test_reserve_reduces_available() {
        assertEquals(20, Inventory.available("ORB-001"));
        assertTrue(Inventory.reserve("ORB-001", 5));
        assertEquals(15, Inventory.available("ORB-001"));
    }

    public static void test_reserve_refuses_more_than_available() {
        assertFalse(Inventory.reserve("ORB-004", 7));
        assertEquals(0, Inventory.reserved("ORB-004"));
    }

    public static void test_add_stock() {
        assertEquals(15, Inventory.addStock("ORB-002", 3));
    }

    public static void test_valid_sku_format() {
        assertTrue(Inventory.validSku("ORB-003"));
        assertFalse(Inventory.validSku("XYZ-003"));
    }

    public static void test_catalog_price_and_weight() {
        assertEquals(1200, Inventory.priceOf("ORB-001"));
        assertEquals(350, Inventory.weightOf("ORB-001"));
    }
}
