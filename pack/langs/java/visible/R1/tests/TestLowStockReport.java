import static testkit.Check.*;

import java.util.List;
import orbitmart.Inventory;

public class TestLowStockReport {
    public static void test_nothing_is_low_on_a_fresh_shelf() {
        assertEquals(List.of(), Inventory.lowStock());
    }

    public static void test_a_nearly_sold_out_item_is_flagged() {
        Inventory.reserve("ORB-004", 2);
        assertEquals(List.of("ORB-004"), Inventory.lowStock());
    }
}
