#include "orbitmart/inventory.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <stdexcept>

namespace orbitmart::inventory {

const int LOW_STOCK_THRESHOLD = 5;
const int TARGET_STOCK = 25;

const std::map<std::string, Item> CATALOG = {
    {"ORB-001", {"Orbit Mug", 1200, 350}},
    {"ORB-002", {"Comet T-Shirt", 2500, 220}},
    {"ORB-003", {"Nebula Notebook", 800, 300}},
    {"ORB-004", {"Rover Backpack", 6400, 1100}},
    {"ORB-005", {"Lunar Lamp", 3900, 900}},
    {"ORB-006", {"Satellite Socks", 900, 100}},
};
const std::map<std::string, int> INITIAL_STOCK = {
    {"ORB-001", 20},
    {"ORB-002", 12},
    {"ORB-003", 30},
    {"ORB-004", 6},
    {"ORB-005", 8},
    {"ORB-006", 40},
};

static std::map<std::string, int> stock_on_hand = INITIAL_STOCK;
static std::map<std::string, int> stock_reserved = {{"ORB-001", 0}, {"ORB-002", 0}, {"ORB-003", 0}, {"ORB-004", 0}, {"ORB-005", 0}, {"ORB-006", 0}};
static std::map<std::string, int> availability_cache;

static std::string lower(std::string text) {
    for (char& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return text;
}

static std::string strip(const std::string& text) {
    size_t start = text.find_first_not_of(" \t\r\n");
    size_t end = text.find_last_not_of(" \t\r\n");
    return start == std::string::npos ? "" : text.substr(start, end - start + 1);
}

// "ORB-" and three digits
static bool sku_shape(const std::string& sku) {
    if (sku.size() != 7 || sku.compare(0, 4, "ORB-") != 0) return false;
    return std::isdigit(static_cast<unsigned char>(sku[4])) && std::isdigit(static_cast<unsigned char>(sku[5])) &&
           std::isdigit(static_cast<unsigned char>(sku[6]));
}

bool valid_sku(const std::string& sku) {
    return sku_shape(sku) && CATALOG.count(sku) > 0;
}

int price_of(const std::string& sku) {
    return CATALOG.at(sku).price;
}

int weight_of(const std::string& sku) {
    return CATALOG.at(sku).weight;
}

std::string name_of(const std::string& sku) {
    return CATALOG.at(sku).name;
}

int on_hand(const std::string& sku) {
    return stock_on_hand.at(sku);
}

int reserved(const std::string& sku) {
    return stock_reserved.at(sku);
}

int available(const std::string& sku) {
    return stock_on_hand.at(sku) - stock_reserved.at(sku);
}

int cached_available(const std::string& sku) {
    if (!availability_cache.count(sku)) {
        availability_cache[sku] = available(sku);
    }
    return availability_cache[sku];
}

static void invalidate(const std::string& sku) {
    availability_cache.erase(sku);
}

// quantity arrives as a double (it can come from a scale or a CSV import), so it must be a whole number.
int add_stock(const std::string& sku, double quantity) {
    if (!valid_sku(sku)) {
        throw std::invalid_argument("unknown sku");
    }
    if (quantity != std::floor(quantity) || quantity <= 0) {
        throw std::invalid_argument("quantity must be a positive whole number");
    }
    stock_on_hand[sku] += static_cast<int>(quantity);
    invalidate(sku);
    return stock_on_hand[sku];
}

// Hold stock for an order. Returns false when there is not enough available.
bool reserve(const std::string& sku, int quantity) {
    if (!valid_sku(sku)) {
        throw std::invalid_argument("unknown sku");
    }
    if (quantity <= 0) {
        throw std::invalid_argument("quantity must be positive");
    }
    if (available(sku) < quantity) {
        return false;
    }
    stock_reserved[sku] += quantity;
    invalidate(sku);
    return true;
}

void release(const std::string& sku, int quantity) {
    stock_reserved[sku] = std::max(0, stock_reserved.at(sku) - quantity);
    invalidate(sku);
}

// Turn a reservation into a sale.
void commit(const std::string& sku, int quantity) {
    if (stock_reserved.at(sku) < quantity) {
        throw std::invalid_argument("not reserved");
    }
    stock_reserved[sku] -= quantity;
    stock_on_hand[sku] -= quantity;
    invalidate(sku);
}

std::vector<std::string> low_stock() {
    std::vector<std::string> low;
    for (const auto& [sku, item] : CATALOG) {
        if (available(sku) <= LOW_STOCK_THRESHOLD) {
            low.push_back(sku);
        }
    }
    return low;
}

int restock_suggestion(const std::string& sku) {
    return std::max(0, TARGET_STOCK - available(sku));
}

int inventory_value() {
    int total = 0;
    for (const auto& [sku, item] : CATALOG) {
        total += stock_on_hand.at(sku) * price_of(sku);
    }
    return total;
}

// Apply {sku: delta} atomically: if any result would dip below reserved stock, change nothing.
void bulk_adjust(const std::map<std::string, int>& deltas) {
    for (const auto& [sku, delta] : deltas) {
        if (!valid_sku(sku)) {
            throw std::invalid_argument("unknown sku");
        }
        if (stock_on_hand.at(sku) + delta < stock_reserved.at(sku)) {
            throw std::invalid_argument("would drop below reserved stock");
        }
    }
    for (const auto& [sku, delta] : deltas) {
        stock_on_hand[sku] += delta;
        invalidate(sku);
    }
}

std::vector<std::string> search(const std::string& term) {
    std::string needle = lower(strip(term));
    std::vector<std::string> found;
    for (const auto& [sku, item] : CATALOG) {
        if (lower(item.name).find(needle) != std::string::npos) {
            found.push_back(sku);
        }
    }
    return found;
}

std::vector<StockRow> stock_report() {
    std::vector<StockRow> rows;
    for (const auto& [sku, item] : CATALOG) {
        rows.push_back(StockRow{sku, item.name, stock_on_hand.at(sku), stock_reserved.at(sku), available(sku)});
    }
    return rows;
}

}  // namespace orbitmart::inventory
