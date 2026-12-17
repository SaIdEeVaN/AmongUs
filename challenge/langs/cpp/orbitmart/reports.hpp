// Reports: revenue, rankings and CSV exports built on billing and inventory.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

#include "orbitmart/billing.hpp"
#include "testkit/calendar.hpp"

namespace orbitmart::reports {

using billing::Order;
using calendar::Date;

// A ranked key (a SKU or an email) and its amount (units or cents).
struct Ranked {
    std::string key;
    int amount;
    bool operator==(const Ranked&) const = default;
    std::string to_string() const { return key + ": " + std::to_string(amount); }
};

// First day (inclusive) and the first day of the next month (exclusive).
struct DateRange {
    Date start;
    Date end;
    bool operator==(const DateRange&) const = default;
    std::string to_string() const { return start.to_string() + " to " + end.to_string(); }
};

struct Summary {
    int orders;
    int revenue;
    int average;
    std::vector<Ranked> top;
    bool operator==(const Summary&) const = default;
};

// One CSV row: column name to its text.
using Row = std::map<std::string, std::string>;

int net_revenue(const Order& order);
int revenue_total(const std::vector<Order>& orders);
std::map<std::string, int> revenue_by_day(const std::vector<Order>& orders);
std::map<std::string, int> units_sold(const std::vector<Order>& orders);
std::vector<Ranked> top_products(const std::vector<Order>& orders, int count = 3);
int average_order_value(const std::vector<Order>& orders);
DateRange month_range(int year, int month);
std::vector<Order> orders_in_month(const std::vector<Order>& orders, int year, int month);
std::string to_csv(const std::vector<Row>& rows, const std::vector<std::string>& columns);
double percent_one_decimal(int part, int whole);
double refund_rate(const std::vector<Order>& orders);
int inventory_valuation();
std::vector<Ranked> customer_ranking(const std::vector<Order>& orders, int count);
std::optional<double> growth_percent(int previous, int current);
Summary summary(const std::vector<Order>& orders);

}  // namespace orbitmart::reports
