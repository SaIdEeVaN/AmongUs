#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/billing.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

static std::vector<billing::Order> twoOrders() {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    accounts::register_user("bob@example.com", "builder123", "Bob");
    billing::place_order("ada@example.com", cart("ORB-001", 2), "US", std::nullopt, utc(2026, 3, 2, 12, 0));
    billing::place_order("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", std::nullopt, utc(2026, 3, 3, 12, 0));
    return billing::all_orders();
}

TEST(test_revenue_total) {
    assert_equal(3367 + 4009, reports::revenue_total(twoOrders()));
}

TEST(test_top_products_best_seller_first) {
    assert_equal({reports::Ranked{"ORB-001", 3}, reports::Ranked{"ORB-006", 2}}, reports::top_products(twoOrders(), 2));
}

TEST(test_to_csv_header_first) {
    std::string text = reports::to_csv({{{"sku", "ORB-001"}, {"units", "3"}}}, {"sku", "units"});
    assert_equal("sku,units", text.substr(0, text.find('\n')));
}
