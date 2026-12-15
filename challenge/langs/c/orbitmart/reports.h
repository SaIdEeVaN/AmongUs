/* Reports: revenue, rankings and CSV exports built on billing and inventory. */
#ifndef ORBITMART_REPORTS_H
#define ORBITMART_REPORTS_H

#include <stdbool.h>

#include "orbitmart/billing.h"
#include "testkit/calendar.h"

/* A ranked key (a SKU or an email) and its amount (units or cents). */
typedef struct {
    char key[128];
    int amount;
} Ranked;

typedef struct {
    Ranked items[MAX_ORDERS * CART_MAX_LINES];
    int count;
} RankedList;

/* One day's revenue: an ISO date and cents. */
typedef struct {
    char day[11];
    int cents;
} DayTotal;

typedef struct {
    DayTotal items[MAX_ORDERS];
    int count;
} DayTotals;

/* First day (inclusive) and the first day of the next month (exclusive). */
typedef struct {
    Date start;
    Date end;
} DateRange;

typedef struct {
    int orders;
    int revenue;
    int average;
    RankedList top;
} Summary;

/* One CSV row: column names and their text. */
typedef struct {
    const char* keys[8];
    const char* values[8];
    int count;
} Row;

int net_revenue(const Order* order);
int revenue_total(const Order* orders, int count);
DayTotals revenue_by_day(const Order* orders, int count);  /* sorted by day */
RankedList units_sold(const Order* orders, int count);  /* sorted by SKU */
RankedList top_products(const Order* orders, int count, int how_many);
int average_order_value(const Order* orders, int count);
DateRange month_range(int year, int month);
OrderList orders_in_month(const Order* orders, int count, int year, int month);
const char* to_csv(const Row* rows, int row_count, const char* const* columns, int column_count);
double percent_one_decimal(int part, int whole);
double refund_rate(const Order* orders, int count);
int inventory_valuation(void);
RankedList customer_ranking(const Order* orders, int count, int how_many);
bool growth_percent(int previous, int current, double* percent);  /* false when previous is 0 */
Summary summary(const Order* orders, int count);

#endif
