/* Billing: pricing, discounts, tax, orders and refunds. All money is integer cents. */
#ifndef ORBITMART_BILLING_H
#define ORBITMART_BILLING_H

#include <stdbool.h>

#include "orbitmart/inventory.h"
#include "testkit/calendar.h"
#include "testkit/support.h"

#define MAX_ORDERS 32
#define MAX_SHARES 16

/* A coupon is "percent" (value is a percent) or "fixed" (value is cents). */
typedef struct {
    const char* code;
    const char* kind;
    int value;
} Coupon;

/* A region's tax in basis points: 700 means 7%. */
typedef struct {
    const char* region;
    int basis_points;
} TaxRate;

/* One cart line: unit price and line total in cents. */
typedef struct {
    const char* sku;
    int quantity;
    int unit;
    int total;
} Line;

typedef struct {
    Line lines[CART_MAX_LINES];
    int line_count;
    int subtotal;
    int discounted;
    int shipping;
    int tax;
    int total;
} Invoice;

typedef struct {
    int id;
    char email[128];
    Cart cart;
    char region[8];
    Invoice invoice;
    char status[16];  /* "paid", "cancelled" or "refunded" */
    int refunded;
    bool has_placed_at;
    DateTime placed_at;
} Order;

typedef struct {
    Order items[MAX_ORDERS];
    int count;
} OrderList;

typedef struct {
    int items[MAX_SHARES];
    int count;
} Shares;

extern const TaxRate TAX_RATES[3];
extern const Coupon COUPONS[2];
extern const int MAX_COUPON_PERCENT;
extern const char* const ROUNDING;  /* "half_up" or "half_even" */
extern const int CENTS_PER_POINT;  /* one loyalty point per whole dollar of the final total */

int round_half_up(long long numerator, long long denominator);  /* numerator / denominator rounded to whole cents */
int line_total(int unit_cents, int quantity);  /* -1 after orbit_fail */
int cart_lines(Cart cart, Line* lines);  /* fills lines (sorted by SKU) and returns how many, or -1 after orbit_fail */
int subtotal(const Line* lines, int count);
int percent_of(int amount, int percent);
int coupon_discount(int amount, const char* code);  /* code may be NULL */
int loyalty_discount(const char* email, int amount);
int discounted_subtotal(const char* email, int lines_subtotal, const char* code);
int tax_for(int amount, const char* region);
Invoice invoice(const char* email, Cart cart, const char* region, const char* code);
int points_for_total(int total);
/* The new order's id, or -1 after orbit_fail. code and placed_at may be NULL. */
int place_order(const char* email, Cart cart, const char* region, const char* code, const DateTime* placed_at);
Order* get_order(int order_id);  /* NULL when there is no such order */
OrderList all_orders(void);
int cancel_order(int order_id);
int refund(int order_id, int amount);  /* refunded so far, or -1 after orbit_fail */
Shares split_payment(int total, int parts);
const char* format_money(int cents);
int prorate(int amount, int days_used, int days_total);

#endif
