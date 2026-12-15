import static testkit.Check.*;

import orbitmart.Inventory;

public class TestCacheAfterRestock {
    public static void test_cached_availability_follows_restocking() {
        assertEquals(12, Inventory.cachedAvailable("ORB-002"));
        Inventory.addStock("ORB-002", 8);
        assertEquals(20, Inventory.cachedAvailable("ORB-002"));
    }
}
