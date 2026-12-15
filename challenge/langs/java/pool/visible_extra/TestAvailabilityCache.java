import static testkit.Check.*;

import orbitmart.Inventory;

public class TestAvailabilityCache {
    public static void test_cached_availability_follows_reservations() {
        assertEquals(30, Inventory.cachedAvailable("ORB-003"));
        Inventory.reserve("ORB-003", 10);
        assertEquals(20, Inventory.cachedAvailable("ORB-003"));
    }
}
