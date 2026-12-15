#include "orbitmart/reports.hpp"

#include <algorithm>
#include <cstdlib>

#include "orbitmart/inventory.hpp"

namespace orbitmart::reports {

// numerator / denominator, a half rounded away from zero
static long long half_up(long long numerator, long long denominator) {
    long long sign = (numerator < 0) != (denominator < 0) ? -1 : 1;
    long long top = std::llabs(numerator);
    long long bottom = std::llabs(denominator);
    return sign * ((2 * top + bottom) / (2 * bottom));
}

int net_revenue(const Order& order) {
    if (order.status == "cancelled") {
        return 0;
    }
    return order.invoice.total - order.refunded;
}

int revenue_total(const std::vector<Order>& orders) {
    int total = 0;
    for (const Order& order : orders) {
        total += net_revenue(order);
    }
    return total;
}

// ISO date to cents, using the UTC calendar day the order was placed.
std::map<std::string, int> revenue_by_day(const std::vector<Order>& orders) {
    std::map<std::string, int> totals;
    for (const Order& order : orders) {
        std::string day = order.placed_at->with_offset_same_instant(0).to_local_date().to_string();
        totals[day] += net_revenue(order);
    }
    return totals;
}

std::map<std::string, int> units_sold(const std::vector<Order>& orders) {
    std::map<std::string, int> sold;
    for (const Order& order : orders) {
        if (order.status == "cancelled") {
            continue;
        }
        for (const auto& [sku, quantity] : order.cart) {
            sold[sku] += quantity;
        }
    }
    return sold;
}

static bool best_first(const Ranked& a, const Ranked& b) {
    return a.amount != b.amount ? a.amount > b.amount : a.key < b.key;
}

// Best sellers first; ties broken by SKU.
std::vector<Ranked> top_products(const std::vector<Order>& orders, int count) {
    std::vector<Ranked> best;
    for (const auto& [sku, units] : units_sold(orders)) {
        best.push_back(Ranked{sku, units});
    }
    std::sort(best.begin(), best.end(), best_first);
    best.resize(std::min<size_t>(std::max(count, 0), best.size()));
    return best;
}

int average_order_value(const std::vector<Order>& orders) {
    std::vector<Order> live;
    for (const Order& order : orders) {
        if (order.status != "cancelled") {
            live.push_back(order);
        }
    }
    if (live.empty()) {
        return 0;
    }
    return billing::round_half_up(revenue_total(live), static_cast<long long>(live.size()));
}

DateRange month_range(int year, int month) {
    Date start{year, month, 1};
    Date end;
    if (month == 12) {
        end = Date{year + 1, 1, 1};
    } else {
        end = Date{year, month + 1, 1};
    }
    return DateRange{start, end};
}

std::vector<Order> orders_in_month(const std::vector<Order>& orders, int year, int month) {
    DateRange range = month_range(year, month);
    std::vector<Order> found;
    for (const Order& order : orders) {
        Date placed = order.placed_at->with_offset_same_instant(0).to_local_date();
        if (!placed.is_before(range.start) && placed.is_before(range.end)) {
            found.push_back(order);
        }
    }
    return found;
}

static std::string csv_field(const std::string& text) {
    if (text.find_first_of(",\"\n\r") != std::string::npos) {
        std::string quoted = "\"";
        for (char c : text) {
            quoted += c == '"' ? std::string("\"\"") : std::string(1, c);
        }
        return quoted + "\"";
    }
    return text;
}

std::string to_csv(const std::vector<Row>& rows, const std::vector<std::string>& columns) {
    std::string out;
    for (size_t index = 0; index < columns.size(); index++) {
        out += (index ? "," : "") + csv_field(columns[index]);
    }
    out += "\n";
    for (const Row& row : rows) {
        for (size_t index = 0; index < columns.size(); index++) {
            auto cell = row.find(columns[index]);
            out += (index ? "," : "") + csv_field(cell == row.end() ? "" : cell->second);
        }
        out += "\n";
    }
    return out;
}

double percent_one_decimal(int part, int whole) {
    return half_up(part * 1000LL, whole) / 10.0;
}

// Percent of orders that were cancelled or had any refund, one decimal.
double refund_rate(const std::vector<Order>& orders) {
    if (orders.empty()) {
        return 0.0;
    }
    int hit = 0;
    for (const Order& order : orders) {
        if (order.status == "cancelled" || order.refunded > 0) {
            hit += 1;
        }
    }
    return percent_one_decimal(hit, static_cast<int>(orders.size()));
}

int inventory_valuation() {
    return inventory::inventory_value();
}

std::vector<Ranked> customer_ranking(const std::vector<Order>& orders, int count) {
    std::map<std::string, int> spent;
    for (const Order& order : orders) {
        spent[order.email] += net_revenue(order);
    }
    std::vector<Ranked> ranked;
    for (const auto& [email, cents] : spent) {
        ranked.push_back(Ranked{email, cents});
    }
    std::sort(ranked.begin(), ranked.end(), best_first);
    ranked.resize(std::min<size_t>(std::max(count, 0), ranked.size()));
    return ranked;
}

// Change from previous to current as a percent, one decimal; nothing when previous is 0.
std::optional<double> growth_percent(int previous, int current) {
    if (previous == 0) {
        return std::nullopt;
    }
    return half_up((static_cast<long long>(current) - previous) * 1000, previous) / 10.0;
}

Summary summary(const std::vector<Order>& orders) {
    return Summary{static_cast<int>(orders.size()), revenue_total(orders), average_order_value(orders), top_products(orders, 1)};
}

}  // namespace orbitmart::reports
