#include "orbitmart/shipping.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <stdexcept>

namespace orbitmart::shipping {

const std::vector<Band> WEIGHT_BANDS = {{500, 499}, {1000, 799}, {2000, 1199}, {5000, 1999}};
const int OVERWEIGHT_CENTS_PER_KG = 400;
const std::map<std::string, int> REGION_MULTIPLIER_TENTHS = {{"US", 10}, {"EU", 15}, {"IN", 12}};
const int FREE_SHIPPING_THRESHOLD = 7500;
const std::map<std::string, int> TRANSIT_DAYS = {{"US", 3}, {"EU", 6}, {"IN", 5}};
const int SAME_DAY_CUTOFF_HOUR = 14;
const std::map<std::string, std::vector<int>> ZIP_DIGITS = {{"US", {5}}, {"EU", {4, 5}}, {"IN", {6}}};

// cart maps sku to quantity; returns grams.
int cart_weight(const Cart& cart) {
    int grams = 0;
    for (const auto& [sku, quantity] : cart) {
        grams += inventory::weight_of(sku) * quantity;
    }
    return grams;
}

int base_cost(int weight_g) {
    if (weight_g <= 0) {
        return 0;
    }
    for (const Band& band : WEIGHT_BANDS) {
        if (weight_g <= band.max_grams) {
            return band.cents;
        }
    }
    const Band& heaviest = WEIGHT_BANDS.back();
    int extra_kg = (weight_g - heaviest.max_grams + 999) / 1000;
    return heaviest.cents + extra_kg * OVERWEIGHT_CENTS_PER_KG;
}

// base times the region's multiplier, rounded half up to whole cents
int region_cost(int base, const std::string& region) {
    int tenths = base * REGION_MULTIPLIER_TENTHS.at(region);
    return (tenths + 5) / 10;
}

// Shipping in cents. Free at or above FREE_SHIPPING_THRESHOLD (after discounts).
int quote(const Cart& cart, const std::string& region, int discounted_subtotal) {
    if (!REGION_MULTIPLIER_TENTHS.count(region)) {
        throw std::invalid_argument("unsupported region");
    }
    int weight = cart_weight(cart);
    if (weight == 0) {
        return 0;
    }
    if (discounted_subtotal >= FREE_SHIPPING_THRESHOLD) {
        return 0;
    }
    return region_cost(base_cost(weight), region);
}

bool valid_zip(const std::string& zip_code, const std::string& region) {
    auto lengths = ZIP_DIGITS.find(region);
    if (lengths == ZIP_DIGITS.end()) {
        return false;
    }
    for (char c : zip_code) {
        if (!std::isdigit(static_cast<unsigned char>(c))) return false;
    }
    const std::vector<int>& allowed = lengths->second;
    return std::find(allowed.begin(), allowed.end(), static_cast<int>(zip_code.size())) != allowed.end();
}

// Saturday and Sunday do not count. weekday() is 1 for Monday up to 7 for Sunday.
Date add_business_days(const Date& start, int days) {
    Date current = start;
    int remaining = days;
    while (remaining > 0) {
        current = current.plus_days(1);
        if (current.weekday() <= 5) {
            remaining -= 1;
        }
    }
    return current;
}

// placed_at is in UTC. Weekday orders before the cutoff hour ship that day.
Date ship_date(const DateTime& placed_at) {
    Date day = placed_at.to_local_date();
    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && day.weekday() <= 5) {
        return day;
    }
    return add_business_days(day, 1);
}

Date estimate_delivery(const DateTime& placed_at, const std::string& region) {
    return add_business_days(ship_date(placed_at), TRANSIT_DAYS.at(region));
}

std::string tracking_number(int order_id, const std::string& carrier) {
    std::string upper = carrier;
    for (char& c : upper) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    char text[64];
    std::snprintf(text, sizeof text, "ORB-%s-%06d", upper.c_str(), order_id);
    return text;
}

std::string pick_carrier(int weight_g, const std::string& region) {
    if (region != "US") {
        return "globex";
    }
    return weight_g <= 2000 ? "speedy" : "freight";
}

static std::string strip(const std::string& text) {
    size_t start = text.find_first_not_of(" \t\r\n");
    size_t end = text.find_last_not_of(" \t\r\n");
    return start == std::string::npos ? "" : text.substr(start, end - start + 1);
}

// "12 Main St, Springfield, 62704" becomes an Address. Throws when a part is missing.
Address parse_address(const std::string& raw) {
    std::vector<std::string> parts;
    std::string current;
    for (char c : raw + ",") {
        if (c == ',') {
            parts.push_back(strip(current));
            current.clear();
        } else {
            current += c;
        }
    }
    if (parts.size() != 3 || std::find(parts.begin(), parts.end(), "") != parts.end()) {
        throw std::invalid_argument("address needs street, city and zip");
    }
    return Address{parts[0], parts[1], parts[2]};
}

std::string format_weight(int weight_g) {
    char text[32];
    std::snprintf(text, sizeof text, "%.2f kg", weight_g / 1000.0);
    return text;
}

}  // namespace orbitmart::shipping
