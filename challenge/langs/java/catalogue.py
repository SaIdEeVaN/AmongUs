"""Orbit Mart in Java: every organic bug, sabotage patch and red herring of challenge/catalogue, as an edit of the Java app.

Ids, rounds, modules, tiers, detectors and visible hints come from the Python catalogue; only the text edit (and, where Java says
it differently, the title) lives here. challenge.build_lang proves each one against the Java tests the same way challenge.build
proves the Python ones.
"""

MODULE_FILES = {
    "accounts": "orbitmart/Accounts.java",
    "inventory": "orbitmart/Inventory.java",
    "shipping": "orbitmart/Shipping.java",
    "billing": "orbitmart/Billing.java",
    "reports": "orbitmart/Reports.java",
}

# Java names a few bugs differently (camelCase methods, or a bug that has to be written another way to stay a runtime bug).
TITLES = {
    "O1-01": "validEmail is missing a closing parenthesis",
    "O1-02": "validZip is missing its opening brace",
    "O1-03": "lowStock compares with the wrong constant",
    "O1-04": "formatMoney drops the zero padding on cents",
    "O1-05": "topProducts lists the worst sellers first",
    "O2-05": "averageOrderValue divides by every order, cancelled or not",
    "O2-06": "unitsSold counts cancelled orders",
    "O2-04": "cartWeight ignores quantities",
    "O3-03": "addStock accepts fractional quantities",
    "O3-07": "growthPercent divides by zero when there was no previous value",
    "O4-04": "inventoryValuation reports dollars instead of cents",
    "O5-01": "toUtc relabels the offset instead of converting it",
    "O5-04": "splitPayment hands the remainder to one share too many",
    "O5-05": "bulkAdjust is not all-or-nothing",
    "O5-06": "monthRange breaks in December",
    "O5-07": "ordersInMonth uses the local calendar day, not UTC",
    "S1-02": "pointsToNextTier is off by one at a tier edge",
    "S1-03": "tierForPoints needs strictly more than the threshold",
    "S1-08": "revenueByDay groups by the local date instead of UTC",
    "S2-02": "maskEmail hides one character too many",
    "S2-03": "pickCarrier sends exactly 2 kg by freight",
    "S2-05": "addPoints accepts negative points",
    "S2-06": "refundRate swaps part and whole",
    "S2-07": "addStock forgets to refresh the availability cache",
    "S3-02": "splitPayment gives the remainder to one share too many",
    "S3-04": "toUtc relabels the offset instead of converting it",
    "S3-05": "roundHalfUp switches to banker's rounding",
    "S3-06": "parseAddress accepts an empty part",
    "S3-07": "growthPercent subtracts the wrong way round",
    "S4-02": "refundRate divides by one order too few",
    "S4-04": "addPoints forgets to refresh the cached tier",
    "S4-06": "splitPayment divides the number of parts by the total",
    "S4-07": "validSku accepts SKUs that are not in the catalog",
    "S4-08": "cartWeight stops counting quantities",
    "S5-02": "topProducts returns one product too few",
    "S5-05": "growthPercent subtracts the wrong way round",
    "S1-05": "prorate subtracts the days the wrong way round",
    "S1-07": "reserve forgets to refresh the availability cache",
    "C5-01": "tier discounts are stored as steps of five percent, and billing now reads the table itself",
}

A, I, S, B, R = "accounts", "inventory", "shipping", "billing", "reports"

EDITS = {
    # ---------------------------------------------------------------- R1 organic
    "O1-01": [(A, '        return EMAIL_PATTERN.matcher(email == null ? "" : email).matches();\n',
               '        return EMAIL_PATTERN.matcher(email == null ? "" : email.matches();\n')],
    "O1-02": [(S, "    public static boolean validZip(String zipCode, String region) {\n",
               "    public static boolean validZip(String zipCode, String region)\n")],
    "O1-03": [(I, "            if (available(sku) <= LOW_STOCK_THRESHOLD) {\n", "            if (available(sku) <= TARGET_STOCK) {\n")],
    "O1-04": [(B, '        return String.format("%s$%d.%02d", sign, amount / 100, amount % 100);\n',
               '        return String.format("%s$%d.%d", sign, amount / 100, amount % 100);\n')],
    "O1-05": [(R, "        best.sort(Comparator.comparing((Ranked item) -> -item.amount()).thenComparing(Ranked::key));\n",
               "        best.sort(Comparator.comparing((Ranked item) -> item.amount()).thenComparing(Ranked::key));\n")],
    "O1-06": [(S, "            if (weightG <= band.maxGrams()) {\n", "            if (weightG < band.maxGrams()) {\n")],
    # ---------------------------------------------------------------- R2 organic
    "O2-01": [(A, "            user.failedLogins = 0;\n            return true;\n", "            return true;\n")],
    "O2-02": [(I, "        reserved.put(sku, reserved.get(sku) - quantity);\n        onHand.put(sku, onHand.get(sku) - quantity);\n",
               "        reserved.put(sku, reserved.get(sku) - quantity);\n")],
    "O2-03": [(B, "        Accounts.addPoints(email, pointsForTotal(bill.total()));\n", "        Accounts.addPoints(email, pointsForTotal(bill.subtotal()));\n")],
    "O2-04": [(S, "            grams += Inventory.weightOf(line.getKey()) * line.getValue();\n", "            grams += Inventory.weightOf(line.getKey());\n")],
    "O2-05": [(R, "        return Billing.roundHalfUp(BigDecimal.valueOf(revenueTotal(live)).divide(BigDecimal.valueOf(live.size()), MathContext.DECIMAL128));\n",
               "        return Billing.roundHalfUp(BigDecimal.valueOf(revenueTotal(live)).divide(BigDecimal.valueOf(orders.size()), MathContext.DECIMAL128));\n")],
    "O2-06": [(R, '            if (order.status.equals("cancelled")) {\n                continue;\n            }\n', "")],
    # ---------------------------------------------------------------- R3 organic
    "O3-01": [(A, "        return password.length() >= MIN_PASSWORD_LENGTH && password.chars().anyMatch(Character::isDigit);\n",
               "        return password.length() >= MIN_PASSWORD_LENGTH;\n")],
    "O3-02": [(A, '        if (users.containsKey(email)) {\n            throw new IllegalArgumentException("email already registered");\n        }\n', "")],
    "O3-03": [(I, "        if (quantity != Math.floor(quantity) || quantity <= 0) {\n", "        if (quantity <= 0) {\n")],
    "O3-04": [(I, "        reserved.put(sku, Math.max(0, reserved.get(sku) - quantity));\n", "        reserved.put(sku, reserved.get(sku) - quantity);\n")],
    "O3-05": [(B, '            if (!Inventory.validSku(sku)) {\n                throw new IllegalArgumentException("unknown sku");\n            }\n', "")],
    "O3-06": [(S, "        if (weightG <= 0) {\n            return 0;\n        }\n        for (Band band : WEIGHT_BANDS) {\n",
               "        for (Band band : WEIGHT_BANDS) {\n")],
    "O3-07": [(R, "        if (previous == 0) {\n            return null;\n        }\n", "")],
    # ---------------------------------------------------------------- R4 organic
    "O4-01": [(B, "        int ship = Shipping.quote(cart, region, net);\n", "        int ship = Shipping.quote(cart, region, sub);\n")],
    "O4-02": [(B, "        for (Line line : held) {\n            Inventory.commit(line.sku(), line.quantity());\n        }\n", "")],
    "O4-03": [(B, "        for (Map.Entry<String, Integer> line : order.cart.entrySet()) {\n            Inventory.addStock(line.getKey(), line.getValue());\n        }\n", "")],
    "O4-04": [(R, "        return Inventory.inventoryValue();\n", "        return Inventory.inventoryValue() / 100;\n")],
    "O4-05": [(I, '        "ORB-004", new Item("Rover Backpack", 6400, 1100),\n', '        "ORB-004", new Item("Rover Backpack", 6400, 110),\n')],
    "O4-06": [(R, "        return order.invoice.total() - order.refunded;\n", "        return order.invoice.total();\n")],
    "O4-07": [(B, "                for (Line heldLine : held) {\n                    Inventory.release(heldLine.sku(), heldLine.quantity());\n                }\n", "")],
    # ---------------------------------------------------------------- R5 organic
    "O5-01": [(A, "        return moment.withOffsetSameInstant(ZoneOffset.UTC);\n", "        return moment.withOffsetSameLocal(ZoneOffset.UTC);\n")],
    "O5-02": [(S, "            if (current.getDayOfWeek().getValue() <= 5) {\n", "            if (current.getDayOfWeek().getValue() <= 6) {\n")],
    "O5-03": [(B, "        return Math.min(coupon.value(), amount);\n", "        return coupon.value();\n")],
    "O5-04": [(B, "            shares.add(index < extra ? base + 1 : base);\n", "            shares.add(index <= extra ? base + 1 : base);\n")],
    "O5-05": [(I, "        }\n        for (Map.Entry<String, Integer> change : deltas.entrySet()) {\n            String sku = change.getKey();\n            onHand.put",
               "            onHand.put")],
    "O5-06": [(R, "        LocalDate end;\n        if (month == 12) {\n            end = LocalDate.of(year + 1, 1, 1);\n        } else {\n            end = LocalDate.of(year, month + 1, 1);\n        }\n",
               "        LocalDate end = LocalDate.of(year, month + 1, 1);\n")],
    "O5-07": [(R, "            LocalDate placed = order.placedAt.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate();\n",
               "            LocalDate placed = order.placedAt.toLocalDate();\n")],
    "O5-08": [(B, '    public static final String ROUNDING = "half_up";\n', '    public static final String ROUNDING = "half_even";\n')],

    # ---------------------------------------------------------------- R1 sabotage
    "S1-01": [(B, '    public static final Map<String, BigDecimal> TAX_RATES = Map.of("US", new BigDecimal("0.07"), ',
               '    public static final Map<String, BigDecimal> TAX_RATES = Map.of("US", new BigDecimal("0.08"), ')],
    "S1-02": [(A, "            if (tier.minimum() > points) {\n", "            if (tier.minimum() >= points) {\n")],
    "S1-03": [(A, "            if (points >= candidate.minimum()) {\n", "            if (points > candidate.minimum()) {\n")],
    "S1-04": [(S, "        BigDecimal scaled = BigDecimal.valueOf(base).multiply(REGION_MULTIPLIER.get(region));\n",
               "        BigDecimal scaled = BigDecimal.valueOf(BigDecimal.valueOf(base).multiply(REGION_MULTIPLIER.get(region)).intValue());\n")],
    "S1-05": [(B, "        int remaining = daysTotal - daysUsed;\n", "        int remaining = daysUsed - daysTotal;\n")],
    "S1-06": [(I, '        if (quantity <= 0) {\n            throw new IllegalArgumentException("quantity must be positive");\n        }\n', "")],
    "S1-07": [(I, "        reserved.put(sku, reserved.get(sku) + quantity);\n        invalidate(sku);\n        return true;\n",
               "        reserved.put(sku, reserved.get(sku) + quantity);\n        return true;\n")],
    "S1-08": [(R, "            String day = order.placedAt.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate().toString();\n",
               "            String day = order.placedAt.toLocalDate().toString();\n")],
    # ---------------------------------------------------------------- R2 sabotage
    "S2-01": [(S, "    public static final int FREE_SHIPPING_THRESHOLD = 7500; // cents, compared with the discounted subtotal\n",
               "    public static final int FREE_SHIPPING_THRESHOLD = 8500; // cents, compared with the discounted subtotal\n")],
    "S2-02": [(A, '        return local.charAt(0) + "*".repeat(local.length() - 1) + "@" + domain;\n',
               '        return local.charAt(0) + "*".repeat(local.length()) + "@" + domain;\n')],
    "S2-03": [(S, '        return weightG <= 2000 ? "speedy" : "freight";\n', '        return weightG < 2000 ? "speedy" : "freight";\n')],
    "S2-04": [(B, "        return roundHalfUp(BigDecimal.valueOf(amount).multiply(TAX_RATES.get(region)));\n",
               "        return BigDecimal.valueOf(amount).multiply(TAX_RATES.get(region)).intValue();\n")],
    "S2-05": [(A, '        if (points < 0) {\n            throw new IllegalArgumentException("points must not be negative");\n        }\n', "")],
    "S2-06": [(R, "        return percentOneDecimal(hit, orders.size());\n", "        return percentOneDecimal(orders.size(), hit);\n")],
    "S2-07": [(I, "        onHand.put(sku, onHand.get(sku) + (int) quantity);\n        invalidate(sku);\n",
               "        onHand.put(sku, onHand.get(sku) + (int) quantity);\n")],
    "S2-08": [(S, "        if (placedAt.getHour() < SAME_DAY_CUTOFF_HOUR && day.getDayOfWeek().getValue() <= 5) {\n",
               "        if ((placedAt.getHour() + 5) % 24 < SAME_DAY_CUTOFF_HOUR && day.getDayOfWeek().getValue() <= 5) {\n")],
    # ---------------------------------------------------------------- R3 sabotage
    "S3-01": [(A, "    public static final int MIN_PASSWORD_LENGTH = 8;\n", "    public static final int MIN_PASSWORD_LENGTH = 6;\n")],
    "S3-02": [(B, "            shares.add(index < extra ? base + 1 : base);\n", "            shares.add(index <= extra ? base + 1 : base);\n")],
    "S3-03": [(I, "        if (available(sku) < quantity) {\n", "        if (available(sku) <= quantity) {\n")],
    "S3-04": [(A, "        return moment.withOffsetSameInstant(ZoneOffset.UTC);\n", "        return moment.withOffsetSameLocal(ZoneOffset.UTC);\n")],
    "S3-05": [(B, '    public static final String ROUNDING = "half_up";\n', '    public static final String ROUNDING = "half_even";\n')],
    "S3-06": [(S, '        if (parts.length != 3 || List.of(parts).contains("")) {\n', "        if (parts.length != 3) {\n")],
    "S3-07": [(R, "        return BigDecimal.valueOf(current).subtract(BigDecimal.valueOf(previous)).multiply(BigDecimal.valueOf(100))\n",
               "        return BigDecimal.valueOf(previous).subtract(BigDecimal.valueOf(current)).multiply(BigDecimal.valueOf(100))\n")],
    "S3-08": [(B, "        int tax = taxFor(net, region); // tax applies to goods only, not shipping\n", "        int tax = taxFor(net + ship, region);\n")],
    # ---------------------------------------------------------------- R4 sabotage
    "S4-01": [(B, '        "WELCOME10", new Coupon("percent", 10),\n', '        "WELCOME10", new Coupon("percent", 15),\n')],
    "S4-02": [(R, "        return percentOneDecimal(hit, orders.size());\n", "        return percentOneDecimal(hit, orders.size() - 1);\n")],
    "S4-03": [(S, "        if (placedAt.getHour() < SAME_DAY_CUTOFF_HOUR && day.getDayOfWeek().getValue() <= 5) {\n",
               "        if (placedAt.getHour() <= SAME_DAY_CUTOFF_HOUR && day.getDayOfWeek().getValue() <= 5) {\n")],
    "S4-04": [(A, "        tierCache.remove(user.email);\n", "")],
    "S4-05": [(S, "        BigDecimal scaled = BigDecimal.valueOf(base).multiply(REGION_MULTIPLIER.get(region));\n",
               "        BigDecimal scaled = BigDecimal.valueOf(BigDecimal.valueOf(base).multiply(REGION_MULTIPLIER.get(region)).intValue());\n")],
    "S4-06": [(B, "        int base = total / parts;\n        int extra = total % parts;\n", "        int base = parts / total;\n        int extra = parts % total;\n")],
    "S4-07": [(I, "        return sku != null && SKU_PATTERN.matcher(sku).matches() && CATALOG.containsKey(sku);\n",
               "        return sku != null && SKU_PATTERN.matcher(sku).matches();\n")],
    "S4-08": [(S, "            grams += Inventory.weightOf(line.getKey()) * line.getValue();\n", "            grams += Inventory.weightOf(line.getKey());\n")],
    # ---------------------------------------------------------------- R5 sabotage
    "S5-01": [(S, '    public static final Map<String, Integer> TRANSIT_DAYS = Map.of("US", 3, "EU", 6, "IN", 5);\n',
               '    public static final Map<String, Integer> TRANSIT_DAYS = Map.of("US", 3, "EU", 5, "IN", 5);\n')],
    "S5-02": [(R, "        return best.subList(0, Math.min(count, best.size()));\n", "        return best.subList(0, Math.min(count - 1, best.size()));\n")],
    "S5-03": [(A, "        return now.isBefore(sessionExpiresAt(issuedAt));\n", "        return !now.isAfter(sessionExpiresAt(issuedAt));\n")],
    "S5-04": [(S, "        int extraKg = (int) Math.ceil((weightG - heaviest.maxGrams()) / 1000.0);\n",
               "        int extraKg = (int) Math.floor((weightG - heaviest.maxGrams()) / 1000.0);\n")],
    "S5-05": [(R, "        return BigDecimal.valueOf(current).subtract(BigDecimal.valueOf(previous)).multiply(BigDecimal.valueOf(100))\n",
               "        return BigDecimal.valueOf(previous).subtract(BigDecimal.valueOf(current)).multiply(BigDecimal.valueOf(100))\n")],
    "S5-06": [(A, '        if (users.containsKey(email)) {\n            throw new IllegalArgumentException("email already registered");\n        }\n', "")],
    "S5-07": [(A, "        return issuedAt.plusMinutes(SESSION_MINUTES);\n", "        return issuedAt.plusSeconds(SESSION_MINUTES);\n")],
    "S5-08": [(I, "        reserved.put(sku, reserved.get(sku) - quantity);\n        onHand.put(sku, onHand.get(sku) - quantity);\n",
               "        reserved.put(sku, reserved.get(sku) - quantity);\n")],

    # ---------------------------------------------------------------- red herrings
    "H-01": [(B, "    public static void reset() {\n        orders.clear();\n        nextOrderId = 1000;\n    }\n",
              "    public static void reset() {\n        orders.clear();\n        nextOrderId = 1000;\n    }\n\n"
              "    // TODO remove before release: skips tax on purpose\n"
              "    static Map<Integer, Integer> debugTotals() {\n"
              "        Map<Integer, Integer> totals = new TreeMap<>();\n"
              "        orders.forEach((key, order) -> totals.put(key, order.invoice.subtotal()));\n"
              "        return totals;\n"
              "    }\n")],
    "H-02": [(I, "    public static int available(String sku) {\n        return onHand.get(sku) - reserved.get(sku);\n",
              "    public static int available(String sku) {\n        // NOTE: known issue, this ignores reservations made after midnight\n"
              "        return onHand.get(sku) - reserved.get(sku);\n")],
    "H-03": [(A, "    public static void unlock(String email) {\n        User user = getUser(email);\n        user.locked = false;\n        user.failedLogins = 0;\n",
              "    public static void unlock(String email) {\n        User account = getUser(email);\n        account.locked = false;\n        account.failedLogins = 0;\n")],
    "H-04": [(R, "    public static Summary summary(List<Billing.Order> orders) {\n",
              "    /** Headline numbers. Revenue here already excludes shipping and tax. */\n    public static Summary summary(List<Billing.Order> orders) {\n")],
    # Cascades (challenge/catalogue/cascade.py): the edits of each module are one half; a half alone must change nothing
    "C4-01": [
        (B, '        order.refunded = order.invoice.total();\n        return order.refunded;\n',
            '        return order.invoice.total(); // the status already says it is all going back\n'),
        (R, '        if (order.status.equals("cancelled")) {\n            return 0;\n        }\n',
            '        if (order.status.equals("cancelled") && order.refunded > 0) { // nothing counts once it is paid back\n            return 0;\n        }\n'),
    ],
    "C5-01": [
        (A, 'Map.of("bronze", 0, "silver", 5, "gold", 10);\n',
            'Map.of("bronze", 0, "silver", 1, "gold", 2); // steps of five percent\n'),
        (A, '        return TIER_DISCOUNT_PERCENT.get(tierOf(email));\n',
            '        return TIER_DISCOUNT_PERCENT.get(tierOf(email)) * 5;\n'),
        (B, '        return percentOf(amount, Accounts.discountPercent(email));\n',
            '        return percentOf(amount, Accounts.TIER_DISCOUNT_PERCENT.get(Accounts.tierOf(email)));\n'),
    ],
}
