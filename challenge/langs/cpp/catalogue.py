"""Orbit Mart in C++: every organic bug, sabotage patch and red herring of challenge/catalogue, as an edit of the C++ app.

Ids, rounds, modules, tiers, detectors and visible hints come from the Python catalogue; only the text edit (and, where C++ says
it differently, the title) lives here. challenge.build_lang proves each one against the C++ tests the same way challenge.build
proves the Python ones. Every edit is in a .cpp file; the headers only declare.
"""

MODULE_FILES = {
    "accounts": "orbitmart/accounts.cpp",
    "inventory": "orbitmart/inventory.cpp",
    "shipping": "orbitmart/shipping.cpp",
    "billing": "orbitmart/billing.cpp",
    "reports": "orbitmart/reports.cpp",
}

TITLES = {
    "O1-02": "valid_zip is missing its opening brace",
    "O1-03": "low_stock compares with the wrong constant",
    "C5-01": "tier discounts are stored as steps of five percent, and billing now reads the table itself",
}

A, I, S, B, R = "accounts", "inventory", "shipping", "billing", "reports"

EDITS = {
    # ---------------------------------------------------------------- R1 organic
    "O1-01": [(A, "    return local_part_ok(email.substr(0, at)) && domain_ok(email.substr(at + 1));\n",
               "    return local_part_ok(email.substr(0, at)) && domain_ok(email.substr(at + 1);\n")],
    "O1-02": [(S, "bool valid_zip(const std::string& zip_code, const std::string& region) {\n",
               "bool valid_zip(const std::string& zip_code, const std::string& region)\n")],
    "O1-03": [(I, "        if (available(sku) <= LOW_STOCK_THRESHOLD) {\n", "        if (available(sku) <= TARGET_STOCK) {\n")],
    "O1-04": [(B, '    std::snprintf(text, sizeof text, "%s$%d.%02d", sign, amount / 100, amount % 100);\n',
               '    std::snprintf(text, sizeof text, "%s$%d.%d", sign, amount / 100, amount % 100);\n')],
    "O1-05": [(R, "    std::sort(best.begin(), best.end(), best_first);\n",
               "    std::sort(best.begin(), best.end(), [](const Ranked& a, const Ranked& b) { return a.amount != b.amount ? a.amount < b.amount : a.key < b.key; });\n")],
    "O1-06": [(S, "        if (weight_g <= band.max_grams) {\n", "        if (weight_g < band.max_grams) {\n")],
    # ---------------------------------------------------------------- R2 organic
    "O2-01": [(A, "        user->failed_logins = 0;\n        return true;\n", "        return true;\n")],
    "O2-02": [(I, "    stock_reserved[sku] -= quantity;\n    stock_on_hand[sku] -= quantity;\n", "    stock_reserved[sku] -= quantity;\n")],
    "O2-03": [(B, "    accounts::add_points(email, points_for_total(bill.total));\n", "    accounts::add_points(email, points_for_total(bill.subtotal));\n")],
    "O2-04": [(S, "        grams += inventory::weight_of(sku) * quantity;\n", "        grams += inventory::weight_of(sku);\n")],
    "O2-05": [(R, "    return billing::round_half_up(revenue_total(live), static_cast<long long>(live.size()));\n",
               "    return billing::round_half_up(revenue_total(live), static_cast<long long>(orders.size()));\n")],
    "O2-06": [(R, '        if (order.status == "cancelled") {\n            continue;\n        }\n', "")],
    # ---------------------------------------------------------------- R3 organic
    "O3-01": [(A, "    return static_cast<int>(password.size()) >= MIN_PASSWORD_LENGTH && has_digit;\n",
               "    return static_cast<int>(password.size()) >= MIN_PASSWORD_LENGTH;\n")],
    "O3-02": [(A, '    if (users.count(email)) {\n        throw std::invalid_argument("email already registered");\n    }\n', "")],
    "O3-03": [(I, "    if (quantity != std::floor(quantity) || quantity <= 0) {\n", "    if (quantity <= 0) {\n")],
    "O3-04": [(I, "    stock_reserved[sku] = std::max(0, stock_reserved.at(sku) - quantity);\n",
               "    stock_reserved[sku] = stock_reserved.at(sku) - quantity;\n")],
    "O3-05": [(B, '        if (!inventory::valid_sku(sku)) {\n            throw std::invalid_argument("unknown sku");\n        }\n', "")],
    "O3-06": [(S, "    if (weight_g <= 0) {\n        return 0;\n    }\n    for (const Band& band : WEIGHT_BANDS) {\n",
               "    for (const Band& band : WEIGHT_BANDS) {\n")],
    "O3-07": [(R, "    if (previous == 0) {\n        return std::nullopt;\n    }\n", "")],
    # ---------------------------------------------------------------- R4 organic
    "O4-01": [(B, "    int ship = shipping::quote(cart, region, net);\n", "    int ship = shipping::quote(cart, region, sub);\n")],
    "O4-02": [(B, "    for (const Line& line : held) {\n        inventory::commit(line.sku, line.quantity);\n    }\n", "")],
    "O4-03": [(B, "    for (const auto& [sku, quantity] : order.cart) {\n        inventory::add_stock(sku, quantity);\n    }\n", "")],
    "O4-04": [(R, "    return inventory::inventory_value();\n", "    return inventory::inventory_value() / 100;\n")],
    "O4-05": [(I, '    {"ORB-004", {"Rover Backpack", 6400, 1100}},\n', '    {"ORB-004", {"Rover Backpack", 6400, 110}},\n')],
    "O4-06": [(R, "    return order.invoice.total - order.refunded;\n", "    return order.invoice.total;\n")],
    "O4-07": [(B, "            for (const Line& held_line : held) {\n                inventory::release(held_line.sku, held_line.quantity);\n            }\n", "")],
    # ---------------------------------------------------------------- R5 organic
    "O5-01": [(A, "    return moment.with_offset_same_instant(0);\n", "    return moment.with_offset_same_local(0);\n")],
    "O5-02": [(S, "        if (current.weekday() <= 5) {\n", "        if (current.weekday() <= 6) {\n")],
    "O5-03": [(B, "    return std::min(coupon.value, amount);\n", "    return coupon.value;\n")],
    "O5-04": [(B, "        shares.push_back(index < extra ? base + 1 : base);\n", "        shares.push_back(index <= extra ? base + 1 : base);\n")],
    "O5-05": [(I, "        }\n    }\n    for (const auto& [sku, delta] : deltas) {\n        stock_on_hand[sku] += delta;\n",
               "        }\n        stock_on_hand[sku] += delta;\n")],
    "O5-06": [(R, "    Date end;\n    if (month == 12) {\n        end = Date{year + 1, 1, 1};\n    } else {\n        end = Date{year, month + 1, 1};\n    }\n",
               "    Date end = Date{year, month + 1, 1};\n")],
    "O5-07": [(R, "        Date placed = order.placed_at->with_offset_same_instant(0).to_local_date();\n",
               "        Date placed = order.placed_at->to_local_date();\n")],
    "O5-08": [(B, 'const std::string ROUNDING = "half_up";\n', 'const std::string ROUNDING = "half_even";\n')],

    # ---------------------------------------------------------------- R1 sabotage
    "S1-01": [(B, 'const std::map<std::string, int> TAX_RATES_BASIS_POINTS = {{"US", 700}, ',
               'const std::map<std::string, int> TAX_RATES_BASIS_POINTS = {{"US", 800}, ')],
    "S1-02": [(A, "        if (tier.minimum > points) {\n", "        if (tier.minimum >= points) {\n")],
    "S1-03": [(A, "        if (points >= candidate.minimum) {\n", "        if (points > candidate.minimum) {\n")],
    "S1-04": [(S, "    return (tenths + 5) / 10;\n", "    return tenths / 10;\n")],
    "S1-05": [(B, "    int remaining = days_total - days_used;\n", "    int remaining = days_used - days_total;\n")],
    "S1-06": [(I, '    if (quantity <= 0) {\n        throw std::invalid_argument("quantity must be positive");\n    }\n', "")],
    "S1-07": [(I, "    stock_reserved[sku] += quantity;\n    invalidate(sku);\n    return true;\n",
               "    stock_reserved[sku] += quantity;\n    return true;\n")],
    "S1-08": [(R, "        std::string day = order.placed_at->with_offset_same_instant(0).to_local_date().to_string();\n",
               "        std::string day = order.placed_at->to_local_date().to_string();\n")],
    # ---------------------------------------------------------------- R2 sabotage
    "S2-01": [(S, "const int FREE_SHIPPING_THRESHOLD = 7500;\n", "const int FREE_SHIPPING_THRESHOLD = 8500;\n")],
    "S2-02": [(A, "    return local[0] + std::string(local.size() - 1, '*') + \"@\" + domain;\n",
               "    return local[0] + std::string(local.size(), '*') + \"@\" + domain;\n")],
    "S2-03": [(S, '    return weight_g <= 2000 ? "speedy" : "freight";\n', '    return weight_g < 2000 ? "speedy" : "freight";\n')],
    "S2-04": [(B, "    return round_half_up(static_cast<long long>(amount) * TAX_RATES_BASIS_POINTS.at(region), 10000);\n",
               "    return static_cast<int>(static_cast<long long>(amount) * TAX_RATES_BASIS_POINTS.at(region) / 10000);\n")],
    "S2-05": [(A, '    if (points < 0) {\n        throw std::invalid_argument("points must not be negative");\n    }\n', "")],
    "S2-06": [(R, "    return percent_one_decimal(hit, static_cast<int>(orders.size()));\n",
               "    return percent_one_decimal(static_cast<int>(orders.size()), hit);\n")],
    "S2-07": [(I, "    stock_on_hand[sku] += static_cast<int>(quantity);\n    invalidate(sku);\n",
               "    stock_on_hand[sku] += static_cast<int>(quantity);\n")],
    "S2-08": [(S, "    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && day.weekday() <= 5) {\n",
               "    if ((placed_at.hour + 5) % 24 < SAME_DAY_CUTOFF_HOUR && day.weekday() <= 5) {\n")],
    # ---------------------------------------------------------------- R3 sabotage
    "S3-01": [(A, "const int MIN_PASSWORD_LENGTH = 8;\n", "const int MIN_PASSWORD_LENGTH = 6;\n")],
    "S3-02": [(B, "        shares.push_back(index < extra ? base + 1 : base);\n", "        shares.push_back(index <= extra ? base + 1 : base);\n")],
    "S3-03": [(I, "    if (available(sku) < quantity) {\n", "    if (available(sku) <= quantity) {\n")],
    "S3-04": [(A, "    return moment.with_offset_same_instant(0);\n", "    return moment.with_offset_same_local(0);\n")],
    "S3-05": [(B, 'const std::string ROUNDING = "half_up";\n', 'const std::string ROUNDING = "half_even";\n')],
    "S3-06": [(S, '    if (parts.size() != 3 || std::find(parts.begin(), parts.end(), "") != parts.end()) {\n',
               "    if (parts.size() != 3) {\n")],
    "S3-07": [(R, "    return half_up((static_cast<long long>(current) - previous) * 1000, previous) / 10.0;\n",
               "    return half_up((static_cast<long long>(previous) - current) * 1000, previous) / 10.0;\n")],
    "S3-08": [(B, "    int tax = tax_for(net, region);  // tax applies to goods only, not shipping\n", "    int tax = tax_for(net + ship, region);\n")],
    # ---------------------------------------------------------------- R4 sabotage
    "S4-01": [(B, '    {"WELCOME10", {"percent", 10}},\n', '    {"WELCOME10", {"percent", 15}},\n')],
    "S4-02": [(R, "    return percent_one_decimal(hit, static_cast<int>(orders.size()));\n",
               "    return percent_one_decimal(hit, static_cast<int>(orders.size()) - 1);\n")],
    "S4-03": [(S, "    if (placed_at.hour < SAME_DAY_CUTOFF_HOUR && day.weekday() <= 5) {\n",
               "    if (placed_at.hour <= SAME_DAY_CUTOFF_HOUR && day.weekday() <= 5) {\n")],
    "S4-04": [(A, "    tier_cache.erase(user->email);\n", "")],
    "S4-05": [(S, "    return (tenths + 5) / 10;\n", "    return tenths / 10;\n")],
    "S4-06": [(B, "    int base = total / parts;\n    int extra = total % parts;\n", "    int base = parts / total;\n    int extra = parts % total;\n")],
    "S4-07": [(I, "    return sku_shape(sku) && CATALOG.count(sku) > 0;\n", "    return sku_shape(sku);\n")],
    "S4-08": [(S, "        grams += inventory::weight_of(sku) * quantity;\n", "        grams += inventory::weight_of(sku);\n")],
    # ---------------------------------------------------------------- R5 sabotage
    "S5-01": [(S, 'const std::map<std::string, int> TRANSIT_DAYS = {{"US", 3}, {"EU", 6}, {"IN", 5}};\n',
               'const std::map<std::string, int> TRANSIT_DAYS = {{"US", 3}, {"EU", 5}, {"IN", 5}};\n')],
    "S5-02": [(R, "    best.resize(std::min<size_t>(std::max(count, 0), best.size()));\n",
               "    best.resize(std::min<size_t>(std::max(count - 1, 0), best.size()));\n")],
    "S5-03": [(A, "    return now.is_before(session_expires_at(issued_at));\n", "    return !now.is_after(session_expires_at(issued_at));\n")],
    "S5-04": [(S, "    int extra_kg = (weight_g - heaviest.max_grams + 999) / 1000;\n", "    int extra_kg = (weight_g - heaviest.max_grams) / 1000;\n")],
    "S5-05": [(R, "    return half_up((static_cast<long long>(current) - previous) * 1000, previous) / 10.0;\n",
               "    return half_up((static_cast<long long>(previous) - current) * 1000, previous) / 10.0;\n")],
    "S5-06": [(A, '    if (users.count(email)) {\n        throw std::invalid_argument("email already registered");\n    }\n', "")],
    "S5-07": [(A, "    return issued_at.plus_minutes(SESSION_MINUTES);\n", "    return issued_at.plus_seconds(SESSION_MINUTES);\n")],
    "S5-08": [(I, "    stock_reserved[sku] -= quantity;\n    stock_on_hand[sku] -= quantity;\n", "    stock_reserved[sku] -= quantity;\n")],

    # ---------------------------------------------------------------- red herrings
    "H-01": [(B, "static int next_order_id = 1000;\n",
              "static int next_order_id = 1000;\n\n"
              "// TODO remove before release: skips tax on purpose\n"
              "[[maybe_unused]] static std::map<int, int> debug_totals() {\n"
              "    std::map<int, int> totals;\n"
              "    for (const auto& [order_id, order] : orders) {\n"
              "        totals[order_id] = order.invoice.subtotal;\n"
              "    }\n"
              "    return totals;\n"
              "}\n")],
    "H-02": [(I, "int available(const std::string& sku) {\n    return stock_on_hand.at(sku) - stock_reserved.at(sku);\n",
              "int available(const std::string& sku) {\n    // NOTE: known issue, this ignores reservations made after midnight\n"
              "    return stock_on_hand.at(sku) - stock_reserved.at(sku);\n")],
    "H-03": [(A, "void unlock(const std::string& email) {\n    User* user = get_user(email);\n    user->locked = false;\n    user->failed_logins = 0;\n",
              "void unlock(const std::string& email) {\n    User* account = get_user(email);\n    account->locked = false;\n    account->failed_logins = 0;\n")],
    "H-04": [(R, "Summary summary(const std::vector<Order>& orders) {\n",
              "// Headline numbers. Revenue here already excludes shipping and tax.\nSummary summary(const std::vector<Order>& orders) {\n")],
    # Cascades (challenge/catalogue/cascade.py): the edits of each module are one half; a half alone must change nothing
    "C4-01": [
        (B, '    order.refunded = order.invoice.total;\n    return order.refunded;\n',
            '    return order.invoice.total;  // the status already says it is all going back\n'),
        (R, '    if (order.status == "cancelled") {\n        return 0;\n    }\n',
            '    if (order.status == "cancelled" && order.refunded > 0) {  // nothing counts once it is paid back\n        return 0;\n    }\n'),
    ],
    "C5-01": [
        (A, '{{"bronze", 0}, {"silver", 5}, {"gold", 10}};\n',
            '{{"bronze", 0}, {"silver", 1}, {"gold", 2}};  // steps of five percent\n'),
        (A, '    return TIER_DISCOUNT_PERCENT.at(tier_of(email));\n',
            '    return TIER_DISCOUNT_PERCENT.at(tier_of(email)) * 5;\n'),
        (B, '    return percent_of(amount, accounts::discount_percent(email));\n',
            '    return percent_of(amount, accounts::TIER_DISCOUNT_PERCENT.at(accounts::tier_of(email)));\n'),
    ],
}
