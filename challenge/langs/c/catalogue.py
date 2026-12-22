"""Orbit Mart in C: every organic bug, sabotage patch and red herring of challenge/catalogue, as an edit of the C app.

Ids, rounds, modules, tiers, detectors and visible hints come from the Python catalogue; only the text edit (and, where C says it
differently, the title) lives here. challenge.build_lang proves each one against the C tests the same way challenge.build proves
the Python ones. Every edit is in a .c file; the headers only declare.
"""

MODULE_FILES = {
    "accounts": "orbitmart/accounts.c",
    "inventory": "orbitmart/inventory.c",
    "shipping": "orbitmart/shipping.c",
    "billing": "orbitmart/billing.c",
    "reports": "orbitmart/reports.c",
}

TITLES = {
    "O1-02": "valid_zip is missing its opening brace",
    "O1-03": "low_stock compares with the wrong constant",
    "O3-05": "unknown SKUs are not rejected",
    "O3-07": "growth_percent divides by zero when there was no previous value",
    "C5-01": "tier discounts are stored as steps of five percent, and billing now reads the table itself",
}

A, I, S, B, R = "accounts", "inventory", "shipping", "billing", "reports"

EDITS = {
    # ---------------------------------------------------------------- R1 organic
    "O1-01": [(A, "    return local_part_ok(email, (size_t)(at - email)) && domain_ok(at + 1);\n",
               "    return local_part_ok(email, (size_t)(at - email)) && domain_ok(at + 1;\n")],
    "O1-02": [(S, "bool valid_zip(const char* zip_code, const char* region) {\n", "bool valid_zip(const char* zip_code, const char* region)\n")],
    "O1-03": [(I, "        if (available(CATALOG[i].sku) <= LOW_STOCK_THRESHOLD) {\n", "        if (available(CATALOG[i].sku) <= TARGET_STOCK) {\n")],
    "O1-04": [(B, '    snprintf(text, ORBIT_TEXT_SIZE, "%s$%d.%02d", sign, amount / 100, amount % 100);\n',
               '    snprintf(text, ORBIT_TEXT_SIZE, "%s$%d.%d", sign, amount / 100, amount % 100);\n')],
    "O1-05": [(R, "    return x->amount != y->amount ? (y->amount > x->amount ? 1 : -1) : strcmp(x->key, y->key);\n}\n\n/* Best sellers first",
               "    return x->amount != y->amount ? (y->amount < x->amount ? 1 : -1) : strcmp(x->key, y->key);\n}\n\n/* Best sellers first")],
    "O1-06": [(S, "        if (weight_g <= WEIGHT_BANDS[i].max_grams) {\n", "        if (weight_g < WEIGHT_BANDS[i].max_grams) {\n")],
    # ---------------------------------------------------------------- R2 organic
    "O2-01": [(A, "        user->failed_logins = 0;\n        return true;\n", "        return true;\n")],
    "O2-02": [(I, "    stock_reserved[slot(sku)] -= quantity;\n    stock_on_hand[slot(sku)] -= quantity;\n", "    stock_reserved[slot(sku)] -= quantity;\n")],
    "O2-03": [(B, "    add_points(email, points_for_total(bill.total));\n", "    add_points(email, points_for_total(bill.subtotal));\n")],
    "O2-04": [(S, "        grams += weight_of(cart.lines[i].sku) * cart.lines[i].quantity;\n", "        grams += weight_of(cart.lines[i].sku);\n")],
    "O2-05": [(R, "    return round_half_up(revenue_total(orders, count), live);\n", "    return round_half_up(revenue_total(orders, count), count);\n")],
    "O2-06": [(R, '        if (strcmp(orders[i].status, "cancelled") == 0) {\n            continue;\n        }\n', "")],
    # ---------------------------------------------------------------- R3 organic
    "O3-01": [(A, "    return (int)strlen(password) >= MIN_PASSWORD_LENGTH && has_digit;\n", "    return (int)strlen(password) >= MIN_PASSWORD_LENGTH;\n")],
    "O3-02": [(A, '    if (find_user(email) >= 0) {\n        orbit_fail("email already registered");\n        return NULL;\n    }\n', "")],
    "O3-03": [(I, "    if (quantity != floor(quantity) || quantity <= 0) {\n", "    if (quantity <= 0) {\n")],
    "O3-04": [(I, "    stock_reserved[slot(sku)] = left > 0 ? left : 0;\n", "    stock_reserved[slot(sku)] = left;\n")],
    "O3-05": [(B, '        if (!valid_sku(sku)) {\n            orbit_fail("unknown sku");\n            return -1;\n        }\n', "")],
    "O3-06": [(S, "    if (weight_g <= 0) {\n        return 0;\n    }\n    for (int i = 0; i < 4; i++) {\n", "    for (int i = 0; i < 4; i++) {\n")],
    "O3-07": [(R, "    if (previous == 0) {\n        return false;\n    }\n", "")],
    # ---------------------------------------------------------------- R4 organic
    "O4-01": [(B, "    int ship = quote(cart, region, net);\n", "    int ship = quote(cart, region, sub);\n")],
    "O4-02": [(B, "    for (int i = 0; i < held; i++) {\n        commit(bill.lines[i].sku, bill.lines[i].quantity);\n    }\n", "")],
    "O4-03": [(B, "    for (int i = 0; i < order->cart.count; i++) {\n        add_stock(order->cart.lines[i].sku, order->cart.lines[i].quantity);\n    }\n", "")],
    "O4-04": [(R, "    return inventory_value();\n", "    return inventory_value() / 100;\n")],
    "O4-05": [(I, '    {"ORB-004", "Rover Backpack", 6400, 1100},\n', '    {"ORB-004", "Rover Backpack", 6400, 110},\n')],
    "O4-06": [(R, "    return order->invoice.total - order->refunded;\n", "    return order->invoice.total;\n")],
    "O4-07": [(B, "            for (int j = 0; j < held; j++) {\n                release(bill.lines[j].sku, bill.lines[j].quantity);\n            }\n", "")],
    # ---------------------------------------------------------------- R5 organic
    "O5-01": [(A, "    return with_offset_same_instant(moment, 0);\n", "    return with_offset_same_local(moment, 0);\n")],
    "O5-02": [(S, "        if (date_weekday(current) <= 5) {\n", "        if (date_weekday(current) <= 6) {\n")],
    "O5-03": [(B, "    return coupon->value < amount ? coupon->value : amount;\n", "    return coupon->value;\n")],
    "O5-04": [(B, "        shares.items[shares.count++] = index < extra ? base + 1 : base;\n", "        shares.items[shares.count++] = index <= extra ? base + 1 : base;\n")],
    "O5-05": [(I, "            return;\n        }\n    }\n    for (int i = 0; i < deltas.count; i++) {\n        const char* sku = deltas.lines[i].sku;\n        stock_on_hand",
               "            return;\n        }\n        stock_on_hand")],
    "O5-06": [(R, "    if (month == 12) {\n        range.end = date(year + 1, 1, 1);\n    } else {\n        range.end = date(year, month + 1, 1);\n    }\n",
               "    range.end = date(year, month + 1, 1);\n")],
    "O5-07": [(R, "        Date placed = with_offset_same_instant(orders[i].placed_at, 0).date;\n", "        Date placed = orders[i].placed_at.date;\n")],
    "O5-08": [(B, 'const char* const ROUNDING = "half_up";\n', 'const char* const ROUNDING = "half_even";\n')],

    # ---------------------------------------------------------------- R1 sabotage
    "S1-01": [(B, 'const TaxRate TAX_RATES[3] = {{"US", 700}, ', 'const TaxRate TAX_RATES[3] = {{"US", 800}, ')],
    "S1-02": [(A, "        if (TIERS[i].minimum > points) {\n", "        if (TIERS[i].minimum >= points) {\n")],
    "S1-03": [(A, "        if (points >= TIERS[i].minimum) {\n", "        if (points > TIERS[i].minimum) {\n")],
    "S1-04": [(S, "    return (tenths + 5) / 10;\n", "    return tenths / 10;\n")],
    "S1-05": [(B, "    int remaining = days_total - days_used;\n", "    int remaining = days_used - days_total;\n")],
    "S1-06": [(I, '    if (quantity <= 0) {\n        orbit_fail("quantity must be positive");\n        return false;\n    }\n', "")],
    "S1-07": [(I, "    stock_reserved[slot(sku)] += quantity;\n    invalidate(sku);\n    return true;\n", "    stock_reserved[slot(sku)] += quantity;\n    return true;\n")],
    "S1-08": [(R, "        date_iso(with_offset_same_instant(orders[i].placed_at, 0).date, day);\n", "        date_iso(orders[i].placed_at.date, day);\n")],
    # ---------------------------------------------------------------- R2 sabotage
    "S2-01": [(S, "const int FREE_SHIPPING_THRESHOLD = 7500;\n", "const int FREE_SHIPPING_THRESHOLD = 8500;\n")],
    "S2-02": [(A, "    size_t stars = local - 1;\n", "    size_t stars = local;\n")],
    "S2-03": [(S, '    return weight_g <= 2000 ? "speedy" : "freight";\n', '    return weight_g < 2000 ? "speedy" : "freight";\n')],
    "S2-04": [(B, "            return round_half_up((long long)amount * TAX_RATES[i].basis_points, 10000);\n",
               "            return (int)((long long)amount * TAX_RATES[i].basis_points / 10000);\n")],
    "S2-05": [(A, '    if (points < 0) {\n        orbit_fail("points must not be negative");\n        return -1;\n    }\n', "")],
    "S2-06": [(R, "    return percent_one_decimal(hit, count);\n", "    return percent_one_decimal(count, hit);\n")],
    "S2-07": [(I, "    stock_on_hand[slot(sku)] += (int)quantity;\n    invalidate(sku);\n", "    stock_on_hand[slot(sku)] += (int)quantity;\n")],
    "S2-08": [(S, "    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && date_weekday(day) <= 5) {\n",
               "    if ((placed_at.hour + 5) % 24 < SAME_DAY_CUTOFF_HOUR && date_weekday(day) <= 5) {\n")],
    # ---------------------------------------------------------------- R3 sabotage
    "S3-01": [(A, "const int MIN_PASSWORD_LENGTH = 8;\n", "const int MIN_PASSWORD_LENGTH = 6;\n")],
    "S3-02": [(B, "        shares.items[shares.count++] = index < extra ? base + 1 : base;\n", "        shares.items[shares.count++] = index <= extra ? base + 1 : base;\n")],
    "S3-03": [(I, "    if (available(sku) < quantity) {\n", "    if (available(sku) <= quantity) {\n")],
    "S3-04": [(A, "    return with_offset_same_instant(moment, 0);\n", "    return with_offset_same_local(moment, 0);\n")],
    "S3-05": [(B, 'const char* const ROUNDING = "half_up";\n', 'const char* const ROUNDING = "half_even";\n')],
    "S3-06": [(S, "    if (count != 3 || parts[0][0] == '\\0' || parts[1][0] == '\\0' || parts[2][0] == '\\0') {\n", "    if (count != 3) {\n")],
    "S3-07": [(R, "    *percent = half_up(((long long)current - previous) * 1000, previous) / 10.0;\n",
               "    *percent = half_up(((long long)previous - current) * 1000, previous) / 10.0;\n")],
    "S3-08": [(B, "    int tax = tax_for(net, region);  /* tax applies to goods only, not shipping */\n", "    int tax = tax_for(net + ship, region);\n")],
    # ---------------------------------------------------------------- R4 sabotage
    "S4-01": [(B, '    {"WELCOME10", "percent", 10},\n', '    {"WELCOME10", "percent", 15},\n')],
    "S4-02": [(R, "    return percent_one_decimal(hit, count);\n", "    return percent_one_decimal(hit, count - 1);\n")],
    "S4-03": [(S, "    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && date_weekday(day) <= 5) {\n",
               "    if (placed_at.hour <= SAME_DAY_CUTOFF_HOUR && date_weekday(day) <= 5) {\n")],
    "S4-04": [(A, "    tier_cache[user - users][0] = '\\0';\n", "")],
    "S4-05": [(S, "    return (tenths + 5) / 10;\n", "    return tenths / 10;\n")],
    "S4-06": [(B, "    int base = total / parts;\n    int extra = total % parts;\n", "    int base = parts / total;\n    int extra = parts % total;\n")],
    "S4-07": [(I, "    return sku_shape(sku) && slot(sku) >= 0;\n", "    return sku_shape(sku);\n")],
    "S4-08": [(S, "        grams += weight_of(cart.lines[i].sku) * cart.lines[i].quantity;\n", "        grams += weight_of(cart.lines[i].sku);\n")],
    # ---------------------------------------------------------------- R5 sabotage
    "S5-01": [(S, '    {"EU", 15, 6, 4, 5},\n', '    {"EU", 15, 5, 4, 5},\n')],
    "S5-02": [(R, "    best.count = how_many < best.count ? (how_many > 0 ? how_many : 0) : best.count;\n",
               "    best.count = how_many - 1 < best.count ? (how_many - 1 > 0 ? how_many - 1 : 0) : best.count;\n")],
    "S5-03": [(A, "    return datetime_before(now, session_expires_at(issued_at));\n", "    return !datetime_after(now, session_expires_at(issued_at));\n")],
    "S5-04": [(S, "    int extra_kg = (weight_g - heaviest.max_grams + 999) / 1000;\n", "    int extra_kg = (weight_g - heaviest.max_grams) / 1000;\n")],
    "S5-05": [(R, "    *percent = half_up(((long long)current - previous) * 1000, previous) / 10.0;\n",
               "    *percent = half_up(((long long)previous - current) * 1000, previous) / 10.0;\n")],
    "S5-06": [(A, '    if (find_user(email) >= 0) {\n        orbit_fail("email already registered");\n        return NULL;\n    }\n', "")],
    "S5-07": [(A, "    return datetime_plus_minutes(issued_at, SESSION_MINUTES);\n", "    return datetime_plus_seconds(issued_at, SESSION_MINUTES);\n")],
    "S5-08": [(I, "    stock_reserved[slot(sku)] -= quantity;\n    stock_on_hand[slot(sku)] -= quantity;\n", "    stock_reserved[slot(sku)] -= quantity;\n")],

    # ---------------------------------------------------------------- red herrings
    "H-01": [(B, "static int next_order_id = 1000;\n",
              "static int next_order_id = 1000;\n\n"
              "/* TODO remove before release: skips tax on purpose */\n"
              "int debug_total(int index) {\n"
              "    return orders[index].invoice.subtotal;\n"
              "}\n")],
    "H-02": [(I, "int available(const char* sku) {\n    return stock_on_hand[slot(sku)] - stock_reserved[slot(sku)];\n",
              "int available(const char* sku) {\n    /* NOTE: known issue, this ignores reservations made after midnight */\n"
              "    return stock_on_hand[slot(sku)] - stock_reserved[slot(sku)];\n")],
    "H-03": [(A, "void unlock(const char* email) {\n    User* user = get_user(email);\n    user->locked = false;\n    user->failed_logins = 0;\n",
              "void unlock(const char* email) {\n    User* account = get_user(email);\n    account->locked = false;\n    account->failed_logins = 0;\n")],
    "H-04": [(R, "Summary summary(const Order* orders, int count) {\n",
              "/* Headline numbers. Revenue here already excludes shipping and tax. */\nSummary summary(const Order* orders, int count) {\n")],
    # Cascades (challenge/catalogue/cascade.py): the edits of each module are one half; a half alone must change nothing
    "C4-01": [
        (B, '    order->refunded = order->invoice.total;\n    return order->refunded;\n',
            '    return order->invoice.total;  /* the status already says it is all going back */\n'),
        (R, '    if (strcmp(order->status, "cancelled") == 0) {\n        return 0;\n    }\n',
            '    if (strcmp(order->status, "cancelled") == 0 && order->refunded > 0) {  /* nothing counts once it is paid back */\n        return 0;\n    }\n'),
    ],
    "C5-01": [
        (A, 'const int TIER_DISCOUNT_PERCENT[3] = {0, 5, 10};\n',
            'const int TIER_DISCOUNT_PERCENT[3] = {0, 1, 2};  /* steps of five percent */\n'),
        (A, 'return TIER_DISCOUNT_PERCENT[i];\n',
            'return TIER_DISCOUNT_PERCENT[i] * 5;\n'),
        (B, '    return percent_of(amount, discount_percent(email));\n',
            '    const char* tier = tier_of(email);\n    int i = 0;\n    while (i < 2 && strcmp(TIERS[i].name, tier) != 0) i++;\n    return percent_of(amount, TIER_DISCOUNT_PERCENT[i]);\n'),
    ],
}
