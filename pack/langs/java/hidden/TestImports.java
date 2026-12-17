import static testkit.Check.*;

public class TestImports {
    static void loads(String name) throws ClassNotFoundException {
        Class.forName("orbitmart." + name, true, TestImports.class.getClassLoader());
    }

    public static void test_module_imports__accounts() throws Exception {
        loads("Accounts");
    }

    public static void test_module_imports__inventory() throws Exception {
        loads("Inventory");
    }

    public static void test_module_imports__shipping() throws Exception {
        loads("Shipping");
    }

    public static void test_module_imports__billing() throws Exception {
        loads("Billing");
    }

    public static void test_module_imports__reports() throws Exception {
        loads("Reports");
    }
}
