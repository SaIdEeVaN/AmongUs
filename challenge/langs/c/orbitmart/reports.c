#include "orbitmart/reports.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "orbitmart/inventory.h"

/* numerator / denominator, a half rounded away from zero */
static long long half_up(long long numerator, long long denominator) {
    long long sign = (numerator < 0) != (denominator < 0) ? -1 : 1;
    long long top = llabs(numerator);
    long long bottom = llabs(denominator);
    return sign * ((2 * top + bottom) / (2 * bottom));
}

int net_revenue(const Order* order) {
    if (strcmp(order->status, "cancelled") == 0) {
        return 0;
    }
    return order->invoice.total - order->refunded;
}

int revenue_total(const Order* orders, int count) {
    int total = 0;
    for (int i = 0; i < count; i++) {
        total += net_revenue(&orders[i]);
    }
    return total;
}

static int by_day(const void* a, const void* b) {
    return strcmp(((const DayTotal*)a)->day, ((const DayTotal*)b)->day);
}

/* ISO date to cents, using the UTC calendar day the order was placed. */
DayTotals revenue_by_day(const Order* orders, int count) {
    DayTotals totals;
    memset(&totals, 0, sizeof totals);
    for (int i = 0; i < count; i++) {
        char day[11];
        date_iso(with_offset_same_instant(orders[i].placed_at, 0).date, day);
        int found = 0;
        while (found < totals.count && strcmp(totals.items[found].day, day) != 0) found++;
        if (found == totals.count) {
            snprintf(totals.items[found].day, sizeof totals.items[found].day, "%s", day);
            totals.count++;
        }
        totals.items[found].cents += net_revenue(&orders[i]);
    }
    qsort(totals.items, (size_t)totals.count, sizeof totals.items[0], by_day);
    return totals;
}

/* adds amount to key's entry in list */
static void add_to(RankedList* list, const char* key, int amount) {
    int found = 0;
    while (found < list->count && strcmp(list->items[found].key, key) != 0) found++;
    if (found == list->count) {
        snprintf(list->items[found].key, sizeof list->items[found].key, "%s", key);
        list->count++;
    }
    list->items[found].amount += amount;
}

static int by_key(const void* a, const void* b) {
    return strcmp(((const Ranked*)a)->key, ((const Ranked*)b)->key);
}

RankedList units_sold(const Order* orders, int count) {
    RankedList sold;
    memset(&sold, 0, sizeof sold);
    for (int i = 0; i < count; i++) {
        if (strcmp(orders[i].status, "cancelled") == 0) {
            continue;
        }
        for (int j = 0; j < orders[i].cart.count; j++) {
            add_to(&sold, orders[i].cart.lines[j].sku, orders[i].cart.lines[j].quantity);
        }
    }
    qsort(sold.items, (size_t)sold.count, sizeof sold.items[0], by_key);
    return sold;
}

static int best_first(const void* a, const void* b) {
    const Ranked* x = a;
    const Ranked* y = b;
    return x->amount != y->amount ? (y->amount > x->amount ? 1 : -1) : strcmp(x->key, y->key);
}

static int best_seller_first(const void* a, const void* b) {
    const Ranked* x = a;
    const Ranked* y = b;
    return x->amount != y->amount ? (y->amount > x->amount ? 1 : -1) : strcmp(x->key, y->key);
}

/* Best sellers first; ties broken by SKU. */
RankedList top_products(const Order* orders, int count, int how_many) {
    RankedList best = units_sold(orders, count);
    qsort(best.items, (size_t)best.count, sizeof best.items[0], best_seller_first);
    best.count = how_many < best.count ? (how_many > 0 ? how_many : 0) : best.count;
    return best;
}

int average_order_value(const Order* orders, int count) {
    int live = 0;
    for (int i = 0; i < count; i++) {
        if (strcmp(orders[i].status, "cancelled") != 0) {
            live += 1;
        }
    }
    if (live == 0) {
        return 0;
    }
    return round_half_up(revenue_total(orders, count), live);
}

DateRange month_range(int year, int month) {
    DateRange range;
    range.start = date(year, month, 1);
    if (month == 12) {
        range.end = date(year + 1, 1, 1);
    } else {
        range.end = date(year, month + 1, 1);
    }
    return range;
}

OrderList orders_in_month(const Order* orders, int count, int year, int month) {
    DateRange range = month_range(year, month);
    OrderList found;
    memset(&found, 0, sizeof found);
    for (int i = 0; i < count; i++) {
        Date placed = with_offset_same_instant(orders[i].placed_at, 0).date;
        if (!date_before(placed, range.start) && date_before(placed, range.end)) {
            found.items[found.count++] = orders[i];
        }
    }
    return found;
}

static void csv_field(char* out, size_t size, const char* text) {
    if (strpbrk(text, ",\"\n\r") == NULL) {
        snprintf(out + strlen(out), size - strlen(out), "%s", text);
        return;
    }
    snprintf(out + strlen(out), size - strlen(out), "\"");
    for (const char* c = text; *c; c++) {
        snprintf(out + strlen(out), size - strlen(out), *c == '"' ? "\"\"" : "%c", *c);
    }
    snprintf(out + strlen(out), size - strlen(out), "\"");
}

const char* to_csv(const Row* rows, int row_count, const char* const* columns, int column_count) {
    char* out = orbit_text();
    for (int i = 0; i < column_count; i++) {
        if (i) strncat(out, ",", ORBIT_TEXT_SIZE - strlen(out) - 1);
        csv_field(out, ORBIT_TEXT_SIZE, columns[i]);
    }
    strncat(out, "\n", ORBIT_TEXT_SIZE - strlen(out) - 1);
    for (int r = 0; r < row_count; r++) {
        for (int i = 0; i < column_count; i++) {
            if (i) strncat(out, ",", ORBIT_TEXT_SIZE - strlen(out) - 1);
            const char* cell = "";
            for (int k = 0; k < rows[r].count; k++) {
                if (strcmp(rows[r].keys[k], columns[i]) == 0) cell = rows[r].values[k];
            }
            csv_field(out, ORBIT_TEXT_SIZE, cell);
        }
        strncat(out, "\n", ORBIT_TEXT_SIZE - strlen(out) - 1);
    }
    return out;
}

double percent_one_decimal(int part, int whole) {
    return half_up(part * 1000LL, whole) / 10.0;
}

/* Percent of orders that were cancelled or had any refund, one decimal. */
double refund_rate(const Order* orders, int count) {
    if (count == 0) {
        return 0.0;
    }
    int hit = 0;
    for (int i = 0; i < count; i++) {
        if (strcmp(orders[i].status, "cancelled") == 0 || orders[i].refunded > 0) {
            hit += 1;
        }
    }
    return percent_one_decimal(hit, count);
}

int inventory_valuation(void) {
    return inventory_value();
}

RankedList customer_ranking(const Order* orders, int count, int how_many) {
    RankedList ranked;
    memset(&ranked, 0, sizeof ranked);
    for (int i = 0; i < count; i++) {
        add_to(&ranked, orders[i].email, net_revenue(&orders[i]));
    }
    qsort(ranked.items, (size_t)ranked.count, sizeof ranked.items[0], best_first);
    ranked.count = how_many < ranked.count ? (how_many > 0 ? how_many : 0) : ranked.count;
    return ranked;
}

/* Change from previous to current as a percent, one decimal; false when previous is 0. */
bool growth_percent(int previous, int current, double* percent) {
    if (previous == 0) {
        return false;
    }
    *percent = half_up(((long long)current - previous) * 1000, previous) / 10.0;
    return true;
}

Summary summary(const Order* orders, int count) {
    Summary headline;
    headline.orders = count;
    headline.revenue = revenue_total(orders, count);
    headline.average = average_order_value(orders, count);
    headline.top = top_products(orders, count, 1);
    return headline;
}
