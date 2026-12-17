#include "testkit/check.hpp"

// No module header here: this test must still compile when a module does not.
static const std::vector<std::string> MODULES = {"accounts", "inventory", "shipping", "billing", "reports"};

TEST(test_all_modules_import) {
    std::vector<std::string> broken = {};
    for (const std::string& name : MODULES) {
        if (!module_loads(name)) {  // the module (or one it includes) did not compile
            broken.push_back(name);
        }
    }
    std::string names;
    for (const std::string& name : broken) names += (names.empty() ? "" : ", ") + name;
    assert_true(broken.empty(), "modules that fail to compile: " + names);
}
