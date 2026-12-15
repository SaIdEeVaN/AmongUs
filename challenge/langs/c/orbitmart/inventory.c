#include "orbitmart/inventory.h"

#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

const int LOW_STOCK_THRESHOLD = 5;
const int TARGET_STOCK = 25;

const Item CATALOG[CATALOG_SIZE] = {
    {"ORB-001", "Orbit Mug", 1200, 350},
    {"ORB-002", "Comet T-Shirt", 2500, 220},
    {"ORB-003", "Nebula Notebook", 800, 300},
    {"ORB-004", "Rover Backpack", 6400, 1100},
    {"ORB-005", "Lunar Lamp", 3900, 900},
    {"ORB-006", "Satellite Socks", 900, 100},
};
const int INITIAL_STOCK[CATALOG_SIZE] = {20, 12, 30, 6, 8, 40};

static int stock_on_hand[CATALOG_SIZE] = {20, 12, 30, 6, 8, 40};
static int stock_reserved[CATALOG_SIZE];
static int availability_cache[CATALOG_SIZE];
static bool cached[CATALOG_SIZE];

/* the SKU's place in CATALOG, or -1 */
static int slot(const char* sku) {
    for (int i = 0; sku != NULL && i < CATALOG_SIZE; i++) {
        if (strcmp(CATALOG[i].sku, sku) == 0) return i;
    }
    return -1;
}

/* "ORB-" and three digits */
static bool sku_shape(const char* sku) {
    if (sku == NULL || strlen(sku) != 7 || strncmp(sku, "ORB-", 4) != 0) return false;
    return isdigit((unsigned char)sku[4]) && isdigit((unsigned char)sku[5]) && isdigit((unsigned char)sku[6]);
}

bool valid_sku(const char* sku) {
    return sku_shape(sku) && slot(sku) >= 0;
}

int price_of(const char* sku) {
    return CATALOG[slot(sku)].price;
}

int weight_of(const char* sku) {
    return CATALOG[slot(sku)].weight;
}

const char* name_of(const char* sku) {
    return CATALOG[slot(sku)].name;
}

int on_hand(const char* sku) {
    return stock_on_hand[slot(sku)];
}

int reserved(const char* sku) {
    return stock_reserved[slot(sku)];
}

int available(const char* sku) {
    return stock_on_hand[slot(sku)] - stock_reserved[slot(sku)];
}

int cached_available(const char* sku) {
    int i = slot(sku);
    if (!cached[i]) {
        availability_cache[i] = available(sku);
        cached[i] = true;
    }
    return availability_cache[i];
}

static void invalidate(const char* sku) {
    cached[slot(sku)] = false;
}

/* quantity arrives as a double (it can come from a scale or a CSV import), so it must be a whole number. */
int add_stock(const char* sku, double quantity) {
    if (!valid_sku(sku)) {
        orbit_fail("unknown sku");
        return -1;
    }
    if (quantity != floor(quantity) || quantity <= 0) {
        orbit_fail("quantity must be a positive whole number");
        return -1;
    }
    stock_on_hand[slot(sku)] += (int)quantity;
    invalidate(sku);
    return stock_on_hand[slot(sku)];
}

/* Hold stock for an order. Returns false when there is not enough available. */
bool reserve(const char* sku, int quantity) {
    if (!valid_sku(sku)) {
        orbit_fail("unknown sku");
        return false;
    }
    if (quantity <= 0) {
        orbit_fail("quantity must be positive");
        return false;
    }
    if (available(sku) < quantity) {
        return false;
    }
    stock_reserved[slot(sku)] += quantity;
    invalidate(sku);
    return true;
}

void release(const char* sku, int quantity) {
    int left = stock_reserved[slot(sku)] - quantity;
    stock_reserved[slot(sku)] = left > 0 ? left : 0;
    invalidate(sku);
}

/* Turn a reservation into a sale. */
void commit(const char* sku, int quantity) {
    if (stock_reserved[slot(sku)] < quantity) {
        orbit_fail("not reserved");
        return;
    }
    stock_reserved[slot(sku)] -= quantity;
    stock_on_hand[slot(sku)] -= quantity;
    invalidate(sku);
}

SkuList low_stock(void) {
    SkuList low = {{0}, 0};
    for (int i = 0; i < CATALOG_SIZE; i++) {
        if (available(CATALOG[i].sku) <= LOW_STOCK_THRESHOLD) {
            low.items[low.count++] = CATALOG[i].sku;
        }
    }
    return low;
}

int restock_suggestion(const char* sku) {
    int missing = TARGET_STOCK - available(sku);
    return missing > 0 ? missing : 0;
}

int inventory_value(void) {
    int total = 0;
    for (int i = 0; i < CATALOG_SIZE; i++) {
        total += stock_on_hand[i] * price_of(CATALOG[i].sku);
    }
    return total;
}

/* Apply every change atomically: if any result would dip below reserved stock, change nothing. */
void bulk_adjust(Cart deltas) {
    for (int i = 0; i < deltas.count; i++) {
        const char* sku = deltas.lines[i].sku;
        if (!valid_sku(sku)) {
            orbit_fail("unknown sku");
            return;
        }
        if (stock_on_hand[slot(sku)] + deltas.lines[i].quantity < stock_reserved[slot(sku)]) {
            orbit_fail("would drop below reserved stock");
            return;
        }
    }
    for (int i = 0; i < deltas.count; i++) {
        const char* sku = deltas.lines[i].sku;
        stock_on_hand[slot(sku)] += deltas.lines[i].quantity;
        invalidate(sku);
    }
}

static void lower(char* text) {
    for (; *text; text++) *text = (char)tolower((unsigned char)*text);
}

SkuList search(const char* term) {
    char needle[128];
    while (*term && isspace((unsigned char)*term)) term++;
    snprintf(needle, sizeof needle, "%s", term);
    size_t length = strlen(needle);
    while (length > 0 && isspace((unsigned char)needle[length - 1])) needle[--length] = '\0';
    lower(needle);
    SkuList found = {{0}, 0};
    for (int i = 0; i < CATALOG_SIZE; i++) {
        char name[128];
        snprintf(name, sizeof name, "%s", CATALOG[i].name);
        lower(name);
        if (strstr(name, needle) != NULL) {
            found.items[found.count++] = CATALOG[i].sku;
        }
    }
    return found;
}

StockReport stock_report(void) {
    StockReport report = {{{0}}, 0};
    for (int i = 0; i < CATALOG_SIZE; i++) {
        StockRow row = {CATALOG[i].sku, CATALOG[i].name, stock_on_hand[i], stock_reserved[i], available(CATALOG[i].sku)};
        report.rows[report.count++] = row;
    }
    return report;
}
