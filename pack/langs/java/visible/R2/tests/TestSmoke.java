import static testkit.Check.*;

import java.util.ArrayList;
import java.util.List;

public class TestSmoke {
    static final List<String> MODULES = List.of("Accounts", "Inventory", "Shipping", "Billing", "Reports");

    public static void test_all_modules_import() {
        List<String> broken = new ArrayList<>();
        for (String name : MODULES) {
            try {
                Class.forName("orbitmart." + name, true, TestSmoke.class.getClassLoader());
            } catch (Throwable error) { // the class did not compile, or its static setup threw
                broken.add(name + ": " + error.getClass().getSimpleName());
            }
        }
        assertTrue("modules that fail to load: " + String.join(", ", broken), broken.isEmpty());
    }
}
