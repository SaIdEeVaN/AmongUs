// Inventory: catalog, stock levels, reservations and a small availability cache.
#pragma once

#include <map>
#include <string>
#include <utility>
#include <vector>

namespace orbitmart {

// sku and quantity, in the order the customer added them
using Cart = std::vector<std::pair<std::string, int>>;

}  // namespace orbitmart

namespace orbitmart::inventory {

// A catalog entry: price in cents, weight in grams.
struct Item {
    std::string name;
    int price;
    int weight;
};

// One line of the stock report.
struct StockRow {
    std::string sku;
    std::string name;
    int on_hand;
    int reserved;
    int available;
    bool operator==(const StockRow&) const = default;
};

extern const int LOW_STOCK_THRESHOLD;
extern const int TARGET_STOCK;
extern const std::map<std::string, Item> CATALOG;  // sorted by SKU
extern const std::map<std::string, int> INITIAL_STOCK;

bool valid_sku(const std::string& sku);
int price_of(const std::string& sku);  // unit price in cents
int weight_of(const std::string& sku);  // unit weight in grams
std::string name_of(const std::string& sku);
int on_hand(const std::string& sku);
int reserved(const std::string& sku);
int available(const std::string& sku);
int cached_available(const std::string& sku);
int add_stock(const std::string& sku, double quantity);
bool reserve(const std::string& sku, int quantity);
void release(const std::string& sku, int quantity);
void commit(const std::string& sku, int quantity);
std::vector<std::string> low_stock();
int restock_suggestion(const std::string& sku);
int inventory_value();
void bulk_adjust(const std::map<std::string, int>& deltas);
std::vector<std::string> search(const std::string& term);
std::vector<StockRow> stock_report();

}  // namespace orbitmart::inventory
