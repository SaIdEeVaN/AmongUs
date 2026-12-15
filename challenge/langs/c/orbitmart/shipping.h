/* Shipping: weight bands, regional rates and delivery estimates. */
#ifndef ORBITMART_SHIPPING_H
#define ORBITMART_SHIPPING_H

#include <stdbool.h>

#include "orbitmart/inventory.h"
#include "testkit/calendar.h"
#include "testkit/support.h"

/* Parcels up to max_grams (inclusive) cost cents. */
typedef struct {
    int max_grams;
    int cents;
} Band;

/* A parsed postal address. */
typedef struct {
    char street[128];
    char city[128];
    char zip[128];
} Address;

/* A region's numbers: its shipping multiplier in tenths (15 means 1.5 times), business days in transit, and zip code length. */
typedef struct {
    const char* code;
    int multiplier_tenths;
    int transit_days;
    int zip_digits_min;
    int zip_digits_max;
} Region;

extern const Band WEIGHT_BANDS[4];
extern const int OVERWEIGHT_CENTS_PER_KG;
extern const Region REGIONS[3];
extern const int FREE_SHIPPING_THRESHOLD;  /* cents, compared with the discounted subtotal */
extern const int SAME_DAY_CUTOFF_HOUR;  /* UTC */

int cart_weight(Cart cart);
int base_cost(int weight_g);
int region_cost(int base, const char* region);
int quote(Cart cart, const char* region, int discounted_subtotal);  /* -1 after orbit_fail */
bool valid_zip(const char* zip_code, const char* region);
Date add_business_days(Date start, int days);
Date ship_date(DateTime placed_at);
Date estimate_delivery(DateTime placed_at, const char* region);
const char* tracking_number(int order_id, const char* carrier);
const char* pick_carrier(int weight_g, const char* region);
Address parse_address(const char* raw);  /* orbit_fail when a part is missing */
const char* format_weight(int weight_g);

#endif
