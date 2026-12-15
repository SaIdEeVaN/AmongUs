import static testkit.Check.*;

import orbitmart.Inventory;

public class TestReserveRejectsZeroQuantity {
    public static void test_reserving_nothing_is_an_error() {
        assertThrows(IllegalArgumentException.class, () -> Inventory.reserve("ORB-001", 0));
    }
}
