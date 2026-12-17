/* Inventory: catalog, stock levels, reservations and a small availability cache. */
#ifndef ORBITMART_INVENTORY_H
#define ORBITMART_INVENTORY_H

#include <stdbool.h>

#include "testkit/support.h"

#define CATALOG_SIZE 6

/* A catalog entry: price in cents, weight in grams. */
typedef struct {
    const char* sku;
    const char* name;
    int price;
    int weight;
} Item;

/* One line of the stock report. */
typedef struct {
    const char* sku;
    const char* name;
    int on_hand;
    int reserved;
    int available;
} StockRow;

/* SKUs (they point into CATALOG) */
typedef struct {
    const char* items[CATALOG_SIZE];
    int count;
} SkuList;

typedef struct {
    StockRow rows[CATALOG_SIZE];
    int count;
} StockReport;

extern const int LOW_STOCK_THRESHOLD;
extern const int TARGET_STOCK;
extern const Item CATALOG[CATALOG_SIZE];  /* sorted by SKU */
extern const int INITIAL_STOCK[CATALOG_SIZE];

bool valid_sku(const char* sku);
int price_of(const char* sku);  /* unit price in cents */
int weight_of(const char* sku);  /* unit weight in grams */
const char* name_of(const char* sku);
int on_hand(const char* sku);
int reserved(const char* sku);
int available(const char* sku);
int cached_available(const char* sku);
int add_stock(const char* sku, double quantity);  /* the new stock on hand, or -1 after orbit_fail */
bool reserve(const char* sku, int quantity);  /* false when there is not enough (or after orbit_fail) */
void release(const char* sku, int quantity);
void commit(const char* sku, int quantity);
SkuList low_stock(void);
int restock_suggestion(const char* sku);
int inventory_value(void);
void bulk_adjust(Cart deltas);  /* each line's quantity is a change, + or - */
SkuList search(const char* term);
StockReport stock_report(void);

#endif
