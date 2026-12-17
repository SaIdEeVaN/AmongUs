#include "orbitmart/billing.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>

#include "orbitmart/accounts.hpp"
#include "orbitmart/shipping.hpp"

namespace orbitmart::billing {

const std::map<std::string, int> TAX_RATES_BASIS_POINTS = {{"US", 700}, {"EU", 2000}, {"IN", 1800}};
const std::map<std::string, Coupon> COUPONS = {
    {"WELCOME10", {"percent", 10}},
    {"FIVEOFF", {"fixed", 500}},
};
const int MAX_COUPON_PERCENT = 50;
const std::string ROUNDING = "half_up";
const int CENTS_PER_POINT = 100;

static std::map<int, Order> orders;
static int next_order_id = 1000;

// Exact division with the shop's rounding rule; a half goes away from zero ("half_up") or to the even neighbour ("half_even").
int round_half_up(long long numerator, long long denominator) {
    if (denominator < 0) {
        numerator = -numerator;
        denominator = -denominator;
    }
    long long sign = numerator < 0 ? -1 : 1;
    long long magnitude = std::llabs(numerator);
    long long whole = magnitude / denominator;
    long long twice_rest = 2 * (magnitude % denominator);
    if (twice_rest > denominator || (twice_rest == denominator && (ROUNDING == "half_up" || whole % 2 == 1))) {
        whole += 1;
    }
    return static_cast<int>(sign * whole);
}

int line_total(int unit_cents, int quantity) {
    if (quantity < 1) {
        throw std::invalid_argument("quantity must be at least 1");
    }
    return unit_cents * quantity;
}

// One Line per sku, sorted by sku.
std::vector<Line> cart_lines(const Cart& cart) {
    Cart sorted = cart;
    std::sort(sorted.begin(), sorted.end());
    std::vector<Line> lines;
    for (const auto& [sku, quantity] : sorted) {
        if (!inventory::valid_sku(sku)) {
            throw std::invalid_argument("unknown sku");
        }
        int unit = inventory::price_of(sku);
        lines.push_back(Line{sku, quantity, unit, line_total(unit, quantity)});
    }
    return lines;
}

int subtotal(const std::vector<Line>& lines) {
    int sum = 0;
    for (const Line& line : lines) {
        sum += line.total;
    }
    return sum;
}

int percent_of(int amount, int percent) {
    return round_half_up(static_cast<long long>(amount) * percent, 100);
}

int coupon_discount(int amount, const std::optional<std::string>& code) {
    if (!code) {
        return 0;
    }
    if (!COUPONS.count(*code)) {
        throw std::invalid_argument("unknown coupon");
    }
    const Coupon& coupon = COUPONS.at(*code);
    if (coupon.kind == "percent") {
        return percent_of(amount, std::min(coupon.value, MAX_COUPON_PERCENT));
    }
    return std::min(coupon.value, amount);
}

int loyalty_discount(const std::string& email, int amount) {
    return percent_of(amount, accounts::discount_percent(email));
}

// Coupon first, then the loyalty discount on what is left.
int discounted_subtotal(const std::string& email, int lines_subtotal, const std::optional<std::string>& code) {
    int after_coupon = lines_subtotal - coupon_discount(lines_subtotal, code);
    return after_coupon - loyalty_discount(email, after_coupon);
}

int tax_for(int amount, const std::string& region) {
    if (!TAX_RATES_BASIS_POINTS.count(region)) {
        throw std::invalid_argument("unsupported region");
    }
    return round_half_up(static_cast<long long>(amount) * TAX_RATES_BASIS_POINTS.at(region), 10000);
}

Invoice invoice(const std::string& email, const Cart& cart, const std::string& region, const std::optional<std::string>& code) {
    std::vector<Line> lines = cart_lines(cart);
    int sub = subtotal(lines);
    int net = discounted_subtotal(email, sub, code);
    int ship = shipping::quote(cart, region, net);
    int tax = tax_for(net, region);  // tax applies to goods only, not shipping
    return Invoice{lines, sub, net, ship, tax, net + ship + tax};
}

int points_for_total(int total) {
    return total / CENTS_PER_POINT;
}

// Reserve stock, price the cart, record the order and award loyalty points.
int place_order(const std::string& email, const Cart& cart, const std::string& region, const std::optional<std::string>& code,
                const std::optional<DateTime>& placed_at) {
    Invoice bill = invoice(email, cart, region, code);
    std::vector<Line> held;
    for (const Line& line : bill.lines) {
        if (!inventory::reserve(line.sku, line.quantity)) {
            for (const Line& held_line : held) {
                inventory::release(held_line.sku, held_line.quantity);
            }
            throw std::invalid_argument("insufficient stock for " + line.sku);
        }
        held.push_back(line);
    }
    int order_id = next_order_id;
    next_order_id += 1;
    orders[order_id] = Order{order_id, accounts::normalize_email(email), cart, region, bill, "paid", 0, placed_at};
    for (const Line& line : held) {
        inventory::commit(line.sku, line.quantity);
    }
    accounts::add_points(email, points_for_total(bill.total));
    return order_id;
}

Order* get_order(int order_id) {
    auto found = orders.find(order_id);
    return found == orders.end() ? nullptr : &found->second;
}

std::vector<Order> all_orders() {
    std::vector<Order> list;
    for (const auto& [order_id, order] : orders) {
        list.push_back(order);
    }
    return list;
}

// Cancel a paid order: goods go back on the shelf and the whole total is refunded.
int cancel_order(int order_id) {
    Order& order = orders.at(order_id);
    if (order.status != "paid") {
        throw std::invalid_argument("only paid orders can be cancelled");
    }
    for (const auto& [sku, quantity] : order.cart) {
        inventory::add_stock(sku, quantity);
    }
    order.status = "cancelled";
    order.refunded = order.invoice.total;
    return order.refunded;
}

int refund(int order_id, int amount) {
    Order& order = orders.at(order_id);
    if (amount <= 0) {
        throw std::invalid_argument("refund must be positive");
    }
    if (order.status == "cancelled") {
        throw std::invalid_argument("order already cancelled");
    }
    if (order.refunded + amount > order.invoice.total) {
        throw std::invalid_argument("refund exceeds amount paid");
    }
    order.refunded += amount;
    if (order.refunded == order.invoice.total) {
        order.status = "refunded";
    }
    return order.refunded;
}

// Split cents into parts shares; the first shares absorb the remainder.
std::vector<int> split_payment(int total, int parts) {
    if (parts < 1) {
        throw std::invalid_argument("need at least one part");
    }
    int base = total / parts;
    int extra = total % parts;
    std::vector<int> shares;
    for (int index = 0; index < parts; index++) {
        shares.push_back(index < extra ? base + 1 : base);
    }
    return shares;
}

std::string format_money(int cents) {
    const char* sign = cents < 0 ? "-" : "";
    int amount = std::abs(cents);
    char text[32];
    std::snprintf(text, sizeof text, "%s$%d.%02d", sign, amount / 100, amount % 100);
    return text;
}

// Charge for the unused part of a period.
int prorate(int amount, int days_used, int days_total) {
    if (days_total <= 0 || days_used < 0 || days_used > days_total) {
        throw std::invalid_argument("bad period");
    }
    int remaining = days_total - days_used;
    return round_half_up(static_cast<long long>(amount) * remaining, days_total);
}

}  // namespace orbitmart::billing
