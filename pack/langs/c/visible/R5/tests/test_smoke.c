#include "testkit/check.h"

/* No module header here: this test must still compile when a module does not. */
static const char* const MODULES[] = {"accounts", "inventory", "shipping", "billing", "reports"};

TEST(test_all_modules_import) {
    char broken[200] = "";
    for (int i = 0; i < COUNT(MODULES); i++) {
        if (!module_loads(MODULES[i])) {  /* the module (or one it includes) did not compile */
            strcat(broken, broken[0] ? ", " : "");
            strcat(broken, MODULES[i]);
        }
    }
    char message[260];
    snprintf(message, sizeof message, "modules that fail to compile: %s", broken);
    assert_that(broken[0] == '\0', message);
}
