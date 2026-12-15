#include "orbitmart/shipping.h"

#include <ctype.h>
#include <stdio.h>
#include <string.h>

const Band WEIGHT_BANDS[4] = {{500, 499}, {1000, 799}, {2000, 1199}, {5000, 1999}};
const int OVERWEIGHT_CENTS_PER_KG = 400;
const Region REGIONS[3] = {
    {"US", 10, 3, 5, 5},
    {"EU", 15, 6, 4, 5},
    {"IN", 12, 5, 6, 6},
};
const int FREE_SHIPPING_THRESHOLD = 7500;
const int SAME_DAY_CUTOFF_HOUR = 14;

static const Region* region_of(const char* code) {
    for (int i = 0; code != NULL && i < 3; i++) {
        if (strcmp(REGIONS[i].code, code) == 0) return &REGIONS[i];
    }
    return NULL;
}

/* returns grams */
int cart_weight(Cart cart) {
    int grams = 0;
    for (int i = 0; i < cart.count; i++) {
        grams += weight_of(cart.lines[i].sku) * cart.lines[i].quantity;
    }
    return grams;
}

int base_cost(int weight_g) {
    if (weight_g <= 0) {
        return 0;
    }
    for (int i = 0; i < 4; i++) {
        if (weight_g <= WEIGHT_BANDS[i].max_grams) {
            return WEIGHT_BANDS[i].cents;
        }
    }
    const Band heaviest = WEIGHT_BANDS[3];
    int extra_kg = (weight_g - heaviest.max_grams + 999) / 1000;
    return heaviest.cents + extra_kg * OVERWEIGHT_CENTS_PER_KG;
}

/* base times the region's multiplier, rounded half up to whole cents */
int region_cost(int base, const char* region) {
    int tenths = base * region_of(region)->multiplier_tenths;
    return (tenths + 5) / 10;
}

/* Shipping in cents. Free at or above FREE_SHIPPING_THRESHOLD (after discounts). */
int quote(Cart cart, const char* region, int discounted_subtotal) {
    if (region_of(region) == NULL) {
        orbit_fail("unsupported region");
        return -1;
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

bool valid_zip(const char* zip_code, const char* region) {
    const Region* rules = region_of(region);
    if (rules == NULL || zip_code == NULL) {
        return false;
    }
    for (const char* c = zip_code; *c; c++) {
        if (!isdigit((unsigned char)*c)) return false;
    }
    int length = (int)strlen(zip_code);
    return length >= rules->zip_digits_min && length <= rules->zip_digits_max;
}

/* Saturday and Sunday do not count. date_weekday is 1 for Monday up to 7 for Sunday. */
Date add_business_days(Date start, int days) {
    Date current = start;
    int remaining = days;
    while (remaining > 0) {
        current = date_plus_days(current, 1);
        if (date_weekday(current) <= 5) {
            remaining -= 1;
        }
    }
    return current;
}

/* placed_at is in UTC. Weekday orders before the cutoff hour ship that day. */
Date ship_date(DateTime placed_at) {
    Date day = placed_at.date;
    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && date_weekday(day) <= 5) {
        return day;
    }
    return add_business_days(day, 1);
}

Date estimate_delivery(DateTime placed_at, const char* region) {
    return add_business_days(ship_date(placed_at), region_of(region)->transit_days);
}

const char* tracking_number(int order_id, const char* carrier) {
    char upper[64];
    snprintf(upper, sizeof upper, "%s", carrier);
    for (char* c = upper; *c; c++) *c = (char)toupper((unsigned char)*c);
    char* text = orbit_text();
    snprintf(text, ORBIT_TEXT_SIZE, "ORB-%s-%06d", upper, order_id);
    return text;
}

const char* pick_carrier(int weight_g, const char* region) {
    if (strcmp(region, "US") != 0) {
        return "globex";
    }
    return weight_g <= 2000 ? "speedy" : "freight";
}

/* copies text[start, end) without the spaces around it */
static void stripped(const char* start, const char* end, char* out, size_t size) {
    while (start < end && isspace((unsigned char)*start)) start++;
    while (end > start && isspace((unsigned char)end[-1])) end--;
    snprintf(out, size, "%.*s", (int)(end - start), start);
}

/* "12 Main St, Springfield, 62704" becomes an Address. Fails when a part is missing. */
Address parse_address(const char* raw) {
    Address address;
    memset(&address, 0, sizeof address);
    char parts[4][128];
    int count = 0;
    const char* start = raw;
    for (;;) {
        const char* comma = strchr(start, ',');
        const char* end = comma ? comma : start + strlen(start);
        if (count < 4) stripped(start, end, parts[count], sizeof parts[count]);
        count++;
        if (!comma) break;
        start = comma + 1;
    }
    if (count != 3 || parts[0][0] == '\0' || parts[1][0] == '\0' || parts[2][0] == '\0') {
        orbit_fail("address needs street, city and zip");
        return address;
    }
    snprintf(address.street, sizeof address.street, "%s", parts[0]);
    snprintf(address.city, sizeof address.city, "%s", parts[1]);
    snprintf(address.zip, sizeof address.zip, "%s", parts[2]);
    return address;
}

const char* format_weight(int weight_g) {
    char* text = orbit_text();
    snprintf(text, ORBIT_TEXT_SIZE, "%.2f kg", weight_g / 1000.0);
    return text;
}
