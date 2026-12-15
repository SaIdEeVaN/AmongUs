// Shipping: weight bands, regional rates and delivery estimates.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "orbitmart/inventory.hpp"
#include "testkit/calendar.hpp"

namespace orbitmart::shipping {

using calendar::Date;
using calendar::DateTime;

// Parcels up to max_grams (inclusive) cost cents.
struct Band {
    int max_grams;
    int cents;
};

// A parsed postal address.
struct Address {
    std::string street;
    std::string city;
    std::string zip;
    bool operator==(const Address&) const = default;
};

extern const std::vector<Band> WEIGHT_BANDS;
extern const int OVERWEIGHT_CENTS_PER_KG;
extern const std::map<std::string, int> REGION_MULTIPLIER_TENTHS;  // 15 means 1.5 times
extern const int FREE_SHIPPING_THRESHOLD;  // cents, compared with the discounted subtotal
extern const std::map<std::string, int> TRANSIT_DAYS;
extern const int SAME_DAY_CUTOFF_HOUR;  // UTC
extern const std::map<std::string, std::vector<int>> ZIP_DIGITS;  // how many digits a zip code may have

int cart_weight(const Cart& cart);
int base_cost(int weight_g);
int region_cost(int base, const std::string& region);
int quote(const Cart& cart, const std::string& region, int discounted_subtotal);
bool valid_zip(const std::string& zip_code, const std::string& region);
Date add_business_days(const Date& start, int days);
Date ship_date(const DateTime& placed_at);
Date estimate_delivery(const DateTime& placed_at, const std::string& region);
std::string tracking_number(int order_id, const std::string& carrier);
std::string pick_carrier(int weight_g, const std::string& region);
Address parse_address(const std::string& raw);
std::string format_weight(int weight_g);

}  // namespace orbitmart::shipping
