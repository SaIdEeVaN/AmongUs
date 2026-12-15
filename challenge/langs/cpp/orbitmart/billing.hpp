// Billing: pricing, discounts, tax, orders and refunds. All money is integer cents.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

#include "orbitmart/inventory.hpp"
#include "testkit/calendar.hpp"

namespace orbitmart::billing {

using calendar::DateTime;

// A coupon is "percent" (value is a percent) or "fixed" (value is cents).
struct Coupon {
    std::string kind;
    int value;
};

// One cart line: unit price and line total in cents.
struct Line {
    std::string sku;
    int quantity;
    int unit;
    int total;
    bool operator==(const Line&) const = default;
};

struct Invoice {
    std::vector<Line> lines;
    int subtotal;
    int discounted;
    int shipping;
    int tax;
    int total;
    bool operator==(const Invoice&) const = default;
};

struct Order {
    int id;
    std::string email;
    Cart cart;
    std::string region;
    Invoice invoice;
    std::string status;  // "paid", "cancelled" or "refunded"
    int refunded;
    std::optional<DateTime> placed_at;
};

extern const std::map<std::string, int> TAX_RATES_BASIS_POINTS;  // 700 means 7%
extern const std::map<std::string, Coupon> COUPONS;
extern const int MAX_COUPON_PERCENT;
extern const std::string ROUNDING;  // "half_up" or "half_even"
extern const int CENTS_PER_POINT;  // one loyalty point per whole dollar of the final total

int round_half_up(long long numerator, long long denominator);  // numerator / denominator rounded to whole cents
int line_total(int unit_cents, int quantity);
std::vector<Line> cart_lines(const Cart& cart);
int subtotal(const std::vector<Line>& lines);
int percent_of(int amount, int percent);
int coupon_discount(int amount, const std::optional<std::string>& code);
int loyalty_discount(const std::string& email, int amount);
int discounted_subtotal(const std::string& email, int lines_subtotal, const std::optional<std::string>& code);
int tax_for(int amount, const std::string& region);
Invoice invoice(const std::string& email, const Cart& cart, const std::string& region,
                const std::optional<std::string>& code = std::nullopt);
int points_for_total(int total);
int place_order(const std::string& email, const Cart& cart, const std::string& region,
                const std::optional<std::string>& code = std::nullopt, const std::optional<DateTime>& placed_at = std::nullopt);
Order* get_order(int order_id);  // nullptr when there is no such order
std::vector<Order> all_orders();
int cancel_order(int order_id);
int refund(int order_id, int amount);
std::vector<int> split_payment(int total, int parts);
std::string format_money(int cents);
int prorate(int amount, int days_used, int days_total);

}  // namespace orbitmart::billing
