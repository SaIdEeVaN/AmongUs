/* What Orbit Mart's C code uses in place of exceptions and garbage collection. Part of the test kit: it is not yours to edit.
 *
 *   orbit_fail("unknown sku");    report an error (the tests check it); the function then returns a value that means "failed"
 *   char* text = orbit_text();     a 512-byte buffer for a returned string; it stays valid for the next 63 calls */
#ifndef ORBIT_SUPPORT_H
#define ORBIT_SUPPORT_H

#define ORBIT_TEXT_SIZE 512
#define CART_MAX_LINES 8

/* One cart line: a SKU and how many. A cart keeps the order the customer added things in. */
typedef struct {
    const char* sku;
    int quantity;
} CartLine;

typedef struct {
    CartLine lines[CART_MAX_LINES];
    int count;
} Cart;

extern char orbit_error[256];
void orbit_fail(const char* message);
char* orbit_text(void);

#endif
