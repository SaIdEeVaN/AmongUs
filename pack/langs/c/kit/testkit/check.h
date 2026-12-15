/* Assertions and the test registry for the Orbit Mart tests. Part of the test kit: it is not yours to edit.
 *
 *   TEST(test_line_total) {
 *       assert_equal(3600, line_total(1200, 3));
 *   }
 */
#ifndef ORBIT_CHECK_H
#define ORBIT_CHECK_H

#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "testkit/calendar.h"
#include "testkit/support.h"

void check_register(const char* file, const char* name, void (*run)(void));
void check_report_failure(const char* message, const char* file, int line);
bool module_loads(const char* name);

#define TEST(name)                                                                                     \
    static void name(void);                                                                            \
    __attribute__((constructor)) static void name##_registered(void) { check_register(__FILE__, #name, name); } \
    static void name(void)

static inline void check_fail(const char* file, int line, const char* format, ...) {
    char message[400];
    va_list args;
    va_start(args, format);
    vsnprintf(message, sizeof message, format, args);
    va_end(args);
    check_report_failure(message, file, line);
}

static inline void check_true(bool value, const char* message, const char* file, int line) {
    if (!value) check_fail(file, line, "%s", message);
}

static inline void check_long(long long expected, long long actual, const char* file, int line) {
    if (expected != actual) check_fail(file, line, "expected %lld but was %lld", expected, actual);
}

static inline void check_double(double expected, double actual, const char* file, int line) {
    if (expected != actual) check_fail(file, line, "expected %g but was %g", expected, actual);
}

static inline void check_string(const char* expected, const char* actual, const char* file, int line) {
    if (actual == NULL) check_fail(file, line, "expected \"%s\" but was NULL", expected);
    if (strcmp(expected, actual) != 0) check_fail(file, line, "expected \"%s\" but was \"%s\"", expected, actual);
}

static inline void check_date(Date expected, Date actual, const char* file, int line) {
    char a[11], b[11];
    date_iso(expected, a);
    date_iso(actual, b);
    if (!date_equal(expected, actual)) check_fail(file, line, "expected %s but was %s", a, b);
}

static inline void check_ints(const int* actual, int count, const int* expected, int expected_count, const char* file, int line) {
    bool same = count == expected_count;
    for (int i = 0; same && i < count; i++) same = actual[i] == expected[i];
    if (!same) {
        char text[300] = "";
        for (int i = 0; i < count && strlen(text) < 250; i++) snprintf(text + strlen(text), sizeof text - strlen(text), "%s%d", i ? ", " : "", actual[i]);
        check_fail(file, line, "expected %d numbers but was [%s]", expected_count, text);
    }
}

static inline void check_strings(const char* const* actual, int count, const char* const* expected, int expected_count, const char* file, int line) {
    bool same = count == expected_count;
    for (int i = 0; same && i < count; i++) same = actual[i] != NULL && strcmp(actual[i], expected[i]) == 0;
    if (!same) {
        char text[300] = "";
        for (int i = 0; i < count && strlen(text) < 250; i++) snprintf(text + strlen(text), sizeof text - strlen(text), "%s\"%s\"", i ? ", " : "", actual[i] ? actual[i] : "NULL");
        check_fail(file, line, "expected %d texts but was [%s]", expected_count, text);
    }
}

#define assert_true(value) check_true((value), "expected true but was false", __FILE__, __LINE__)
#define assert_that(value, message) check_true((value), (message), __FILE__, __LINE__)
#define assert_false(value) check_true(!(value), "expected false but was true", __FILE__, __LINE__)

static inline void check_datetime(DateTime expected, DateTime actual, const char* file, int line) {
    if (!datetime_equal(expected, actual)) {
        char a[11], b[11];
        date_iso(expected.date, a);
        date_iso(actual.date, b);
        check_fail(file, line, "expected %s %02d:%02d (offset %d min) but was %s %02d:%02d (offset %d min)", a, expected.hour, expected.minute,
                   expected.offset_minutes, b, actual.hour, actual.minute, actual.offset_minutes);
    }
}

/* assert_equal(expected, actual) for numbers, text, dates and moments */
#define assert_equal(expected, actual)                                         \
    _Generic((actual),                                                         \
        char*: check_string,                                                   \
        const char*: check_string,                                             \
        double: check_double,                                                  \
        float: check_double,                                                   \
        Date: check_date,                                                      \
        DateTime: check_datetime,                                              \
        default: check_long)((expected), (actual), __FILE__, __LINE__)

/* assert_ints(split_payment(100, 3), 34, 33, 33): a list with .items and .count, then the numbers it should hold */
#define assert_ints(list, ...)                                                                                              \
    do {                                                                                                                     \
        __typeof__(list) list_ = (list);                                                                                     \
        check_ints(list_.items, list_.count, (const int[]){__VA_ARGS__}, (int)(sizeof((const int[]){__VA_ARGS__}) / sizeof(int)), \
                   __FILE__, __LINE__);                                                                                      \
    } while (0)
/* assert_strings(low_stock(), "ORB-004"): a list of texts with .items and .count, then the texts it should hold */
#define assert_strings(list, ...)                                                                                           \
    do {                                                                                                                     \
        __typeof__(list) list_ = (list);                                                                                     \
        check_strings((const char* const*)list_.items, list_.count, (const char* const[]){__VA_ARGS__},                       \
                      (int)(sizeof((const char* const[]){__VA_ARGS__}) / sizeof(const char*)), __FILE__, __LINE__);           \
    } while (0)
/* assert_numbers(bill.subtotal, bill.discounted)(8300, 7470) reads badly in C, so: assert_pair(8300, 7470, bill.subtotal, bill.discounted) */
#define assert_pair(e1, e2, a1, a2) \
    do {                            \
        assert_equal((e1), (a1));   \
        assert_equal((e2), (a2));   \
    } while (0)

/* place_order(..., NULL, when(utc(2026, 3, 2, 12, 0))): a pointer to a moment, for an argument that may be NULL */
#define when(moment) ((const DateTime[]){moment})

/* revenue_total(ORDERS(all_orders())): a list's items and count, for the report functions */
#define ORDERS(list) (list).items, (list).count

/* assert_ints(NUMBERS(bill.subtotal, bill.discounted), 8300, 7470): a few numbers as a list */
typedef struct {
    int items[16];
    int count;
} Numbers;
#define NUMBERS(...) ((Numbers){{__VA_ARGS__}, (int)(sizeof((int[]){__VA_ARGS__}) / sizeof(int))})

static inline bool list_has(const char* const* items, int count, const char* wanted) {
    for (int i = 0; i < count; i++) {
        if (items[i] != NULL && strcmp(items[i], wanted) == 0) return true;
    }
    return false;
}
/* contains(low_stock(), "ORB-004"): a list of texts holds this one */
#define contains(list, wanted)                                                        \
    ({                                                                                \
        __typeof__(list) list_ = (list);                                              \
        list_has((const char* const*)list_.items, list_.count, (wanted));             \
    })

/* the number of elements in an array */
#define COUNT(array) ((int)(sizeof(array) / sizeof((array)[0])))

/* assert_fails(register_user("not an email", "secret123", "Ada")): the call must report an error with orbit_fail */
#define assert_fails(call)                                                                                      \
    do {                                                                                                         \
        orbit_error[0] = '\0';                                                                                   \
        (void)(call);                                                                                            \
        if (orbit_error[0] == '\0') check_fail(__FILE__, __LINE__, "expected an error but nothing was reported"); \
        orbit_error[0] = '\0';                                                                                   \
    } while (0)

/* cart("ORB-001", 2, "ORB-003", 1): SKU and quantity pairs, in the order you wrote them; cart() is an empty cart */
static inline Cart make_cart(int unused, ...) {
    Cart cart;
    memset(&cart, 0, sizeof cart);
    va_list args;
    va_start(args, unused);
    const char* sku = va_arg(args, const char*);
    while (sku != NULL && cart.count < CART_MAX_LINES) {
        cart.lines[cart.count].sku = sku;
        cart.lines[cart.count].quantity = va_arg(args, int);
        cart.count++;
        sku = va_arg(args, const char*);
    }
    va_end(args);
    return cart;
}
#define cart(...) make_cart(0, ##__VA_ARGS__, (const char*)NULL)

#endif
