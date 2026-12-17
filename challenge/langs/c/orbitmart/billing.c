#include "orbitmart/billing.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "orbitmart/accounts.h"
#include "orbitmart/shipping.h"

const TaxRate TAX_RATES[3] = {{"US", 700}, {"EU", 2000}, {"IN", 1800}};
const Coupon COUPONS[2] = {
    {"WELCOME10", "percent", 10},
    {"FIVEOFF", "fixed", 500},
};
const int MAX_COUPON_PERCENT = 50;
const char* const ROUNDING = "half_up";
const int CENTS_PER_POINT = 100;

static Order orders[MAX_ORDERS];
static int order_count;
static int next_order_id = 1000;

/* Exact division with the shop's rounding rule; a half goes away from zero ("half_up") or to the even neighbour ("half_even"). */
int round_half_up(long long numerator, long long denominator) {
    if (denominator < 0) {
        numerator = -numerator;
        denominator = -denominator;
    }
    long long sign = numerator < 0 ? -1 : 1;
    long long magnitude = llabs(numerator);
    long long whole = magnitude / denominator;
    long long twice_rest = 2 * (magnitude % denominator);
    if (twice_rest > denominator || (twice_rest == denominator && (strcmp(ROUNDING, "half_up") == 0 || whole % 2 == 1))) {
        whole += 1;
    }
    return (int)(sign * whole);
}

int line_total(int unit_cents, int quantity) {
    if (quantity < 1) {
        orbit_fail("quantity must be at least 1");
        return -1;
    }
    return unit_cents * quantity;
}

static int by_sku(const void* a, const void* b) {
    return strcmp(((const CartLine*)a)->sku, ((const CartLine*)b)->sku);
}

/* One Line per sku, sorted by sku. */
int cart_lines(Cart cart, Line* lines) {
    qsort(cart.lines, (size_t)cart.count, sizeof cart.lines[0], by_sku);
    for (int i = 0; i < cart.count; i++) {
        const char* sku = cart.lines[i].sku;
        if (!valid_sku(sku)) {
            orbit_fail("unknown sku");
            return -1;
        }
        int unit = price_of(sku);
        Line line = {sku, cart.lines[i].quantity, unit, line_total(unit, cart.lines[i].quantity)};
        lines[i] = line;
    }
    return cart.count;
}

int subtotal(const Line* lines, int count) {
    int sum = 0;
    for (int i = 0; i < count; i++) {
        sum += lines[i].total;
    }
    return sum;
}

int percent_of(int amount, int percent) {
    return round_half_up((long long)amount * percent, 100);
}

static const Coupon* coupon_named(const char* code) {
    for (int i = 0; i < 2; i++) {
        if (strcmp(COUPONS[i].code, code) == 0) return &COUPONS[i];
    }
    return NULL;
}

int coupon_discount(int amount, const char* code) {
    if (code == NULL) {
        return 0;
    }
    const Coupon* coupon = coupon_named(code);
    if (coupon == NULL) {
        orbit_fail("unknown coupon");
        return 0;
    }
    if (strcmp(coupon->kind, "percent") == 0) {
        return percent_of(amount, coupon->value < MAX_COUPON_PERCENT ? coupon->value : MAX_COUPON_PERCENT);
    }
    return coupon->value < amount ? coupon->value : amount;
}

int loyalty_discount(const char* email, int amount) {
    return percent_of(amount, discount_percent(email));
}

/* Coupon first, then the loyalty discount on what is left. */
int discounted_subtotal(const char* email, int lines_subtotal, const char* code) {
    int after_coupon = lines_subtotal - coupon_discount(lines_subtotal, code);
    return after_coupon - loyalty_discount(email, after_coupon);
}

int tax_for(int amount, const char* region) {
    for (int i = 0; i < 3; i++) {
        if (strcmp(TAX_RATES[i].region, region) == 0) {
            return round_half_up((long long)amount * TAX_RATES[i].basis_points, 10000);
        }
    }
    orbit_fail("unsupported region");
    return -1;
}

Invoice invoice(const char* email, Cart cart, const char* region, const char* code) {
    Invoice bill;
    memset(&bill, 0, sizeof bill);
    int count = cart_lines(cart, bill.lines);
    if (count < 0) {
        return bill;
    }
    bill.line_count = count;
    int sub = subtotal(bill.lines, count);
    int net = discounted_subtotal(email, sub, code);
    int ship = quote(cart, region, net);
    int tax = tax_for(net, region);  /* tax applies to goods only, not shipping */
    bill.subtotal = sub;
    bill.discounted = net;
    bill.shipping = ship;
    bill.tax = tax;
    bill.total = net + ship + tax;
    return bill;
}

int points_for_total(int total) {
    return total / CENTS_PER_POINT;
}

/* Reserve stock, price the cart, record the order and award loyalty points. */
int place_order(const char* email, Cart cart, const char* region, const char* code, const DateTime* placed_at) {
    orbit_error[0] = '\0';
    Invoice bill = invoice(email, cart, region, code);
    if (orbit_error[0] != '\0') {
        return -1;
    }
    int held = 0;
    for (int i = 0; i < bill.line_count; i++) {
        if (!reserve(bill.lines[i].sku, bill.lines[i].quantity)) {
            for (int j = 0; j < held; j++) {
                release(bill.lines[j].sku, bill.lines[j].quantity);
            }
            orbit_fail("insufficient stock");
            return -1;
        }
        held++;
    }
    if (order_count >= MAX_ORDERS) {
        orbit_fail("too many orders");
        return -1;
    }
    Order* order = &orders[order_count++];
    memset(order, 0, sizeof *order);
    order->id = next_order_id;
    next_order_id += 1;
    snprintf(order->email, sizeof order->email, "%s", normalize_email(email));
    order->cart = cart;
    snprintf(order->region, sizeof order->region, "%s", region);
    order->invoice = bill;
    snprintf(order->status, sizeof order->status, "paid");
    order->refunded = 0;
    order->has_placed_at = placed_at != NULL;
    if (placed_at != NULL) order->placed_at = *placed_at;
    for (int i = 0; i < held; i++) {
        commit(bill.lines[i].sku, bill.lines[i].quantity);
    }
    add_points(email, points_for_total(bill.total));
    return order->id;
}

Order* get_order(int order_id) {
    for (int i = 0; i < order_count; i++) {
        if (orders[i].id == order_id) return &orders[i];
    }
    return NULL;
}

OrderList all_orders(void) {
    OrderList list;
    memset(&list, 0, sizeof list);
    for (int i = 0; i < order_count; i++) {
        list.items[list.count++] = orders[i];
    }
    return list;
}

/* Cancel a paid order: goods go back on the shelf and the whole total is refunded. */
int cancel_order(int order_id) {
    Order* order = get_order(order_id);
    if (strcmp(order->status, "paid") != 0) {
        orbit_fail("only paid orders can be cancelled");
        return -1;
    }
    for (int i = 0; i < order->cart.count; i++) {
        add_stock(order->cart.lines[i].sku, order->cart.lines[i].quantity);
    }
    snprintf(order->status, sizeof order->status, "cancelled");
    order->refunded = order->invoice.total;
    return order->refunded;
}

int refund(int order_id, int amount) {
    Order* order = get_order(order_id);
    if (amount <= 0) {
        orbit_fail("refund must be positive");
        return -1;
    }
    if (strcmp(order->status, "cancelled") == 0) {
        orbit_fail("order already cancelled");
        return -1;
    }
    if (order->refunded + amount > order->invoice.total) {
        orbit_fail("refund exceeds amount paid");
        return -1;
    }
    order->refunded += amount;
    if (order->refunded == order->invoice.total) {
        snprintf(order->status, sizeof order->status, "refunded");
    }
    return order->refunded;
}

/* Split cents into parts shares; the first shares absorb the remainder. */
Shares split_payment(int total, int parts) {
    Shares shares;
    memset(&shares, 0, sizeof shares);
    if (parts < 1 || parts > MAX_SHARES) {
        orbit_fail("need between 1 and 16 parts");
        return shares;
    }
    int base = total / parts;
    int extra = total % parts;
    for (int index = 0; index < parts; index++) {
        shares.items[shares.count++] = index < extra ? base + 1 : base;
    }
    return shares;
}

const char* format_money(int cents) {
    const char* sign = cents < 0 ? "-" : "";
    int amount = abs(cents);
    char* text = orbit_text();
    snprintf(text, ORBIT_TEXT_SIZE, "%s$%d.%02d", sign, amount / 100, amount % 100);
    return text;
}

/* Charge for the unused part of a period. */
int prorate(int amount, int days_used, int days_total) {
    if (days_total <= 0 || days_used < 0 || days_used > days_total) {
        orbit_fail("bad period");
        return -1;
    }
    int remaining = days_total - days_used;
    return round_half_up((long long)amount * remaining, days_total);
}
