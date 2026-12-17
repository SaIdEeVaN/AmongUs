#include "testkit/check.h"

// No module header here: these tests must still compile when a module does not.

TEST(test_module_imports__accounts) {
    assert_that(module_loads("accounts"), "accounts does not compile");
}

TEST(test_module_imports__inventory) {
    assert_that(module_loads("inventory"), "inventory does not compile");
}

TEST(test_module_imports__shipping) {
    assert_that(module_loads("shipping"), "shipping does not compile");
}

TEST(test_module_imports__billing) {
    assert_that(module_loads("billing"), "billing does not compile");
}

TEST(test_module_imports__reports) {
    assert_that(module_loads("reports"), "reports does not compile");
}
