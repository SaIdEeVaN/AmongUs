package orbitmart;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

/** Shipping: weight bands, regional rates and delivery estimates. */
public class Shipping {
    /** Parcels up to maxGrams (inclusive) cost cents. */
    public record Band(int maxGrams, int cents) {}

    /** A parsed postal address. */
    public record Address(String street, String city, String zip) {}

    public static final List<Band> WEIGHT_BANDS = List.of(new Band(500, 499), new Band(1000, 799), new Band(2000, 1199), new Band(5000, 1999));
    public static final int OVERWEIGHT_CENTS_PER_KG = 400;
    public static final Map<String, BigDecimal> REGION_MULTIPLIER = Map.of("US", new BigDecimal("1.0"), "EU", new BigDecimal("1.5"), "IN", new BigDecimal("1.2"));
    public static final int FREE_SHIPPING_THRESHOLD = 7500; // cents, compared with the discounted subtotal
    public static final Map<String, Integer> TRANSIT_DAYS = Map.of("US", 3, "EU", 6, "IN", 5);
    public static final int SAME_DAY_CUTOFF_HOUR = 14; // UTC
    public static final Map<String, String> ZIP_PATTERNS = Map.of("US", "^\\d{5}$", "EU", "^\\d{4,5}$", "IN", "^\\d{6}$");

    /** cart maps sku to quantity; returns grams. */
    public static int cartWeight(Map<String, Integer> cart) {
        int grams = 0;
        for (Map.Entry<String, Integer> line : cart.entrySet()) {
            grams += Inventory.weightOf(line.getKey()) * line.getValue();
        }
        return grams;
    }

    public static int baseCost(int weightG) {
        if (weightG <= 0) {
            return 0;
        }
        for (Band band : WEIGHT_BANDS) {
            if (weightG <= band.maxGrams()) {
                return band.cents();
            }
        }
        Band heaviest = WEIGHT_BANDS.get(WEIGHT_BANDS.size() - 1);
        int extraKg = (int) Math.ceil((weightG - heaviest.maxGrams()) / 1000.0);
        return heaviest.cents() + extraKg * OVERWEIGHT_CENTS_PER_KG;
    }

    public static int regionCost(int base, String region) {
        BigDecimal scaled = BigDecimal.valueOf(base).multiply(REGION_MULTIPLIER.get(region));
        return scaled.setScale(0, RoundingMode.HALF_UP).intValueExact();
    }

    /** Shipping in cents. Free at or above FREE_SHIPPING_THRESHOLD (after discounts). */
    public static int quote(Map<String, Integer> cart, String region, int discountedSubtotal) {
        if (!REGION_MULTIPLIER.containsKey(region)) {
            throw new IllegalArgumentException("unsupported region");
        }
        int weight = cartWeight(cart);
        if (weight == 0) {
            return 0;
        }
        if (discountedSubtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0;
        }
        return regionCost(baseCost(weight), region);
    }

    public static boolean validZip(String zipCode, String region) {
        String pattern = ZIP_PATTERNS.get(region);
        return pattern != null && zipCode != null && Pattern.matches(pattern, zipCode);
    }

    /** Saturday and Sunday do not count. getValue() is 1 for Monday up to 7 for Sunday. */
    public static LocalDate addBusinessDays(LocalDate start, int days) {
        LocalDate current = start;
        int remaining = days;
        while (remaining > 0) {
            current = current.plusDays(1);
            if (current.getDayOfWeek().getValue() <= 5) {
                remaining -= 1;
            }
        }
        return current;
    }

    /** placedAt is in UTC. Weekday orders before the cutoff hour ship that day. */
    public static LocalDate shipDate(OffsetDateTime placedAt) {
        LocalDate day = placedAt.toLocalDate();
        if (placedAt.getHour() < SAME_DAY_CUTOFF_HOUR && day.getDayOfWeek().getValue() <= 5) {
            return day;
        }
        return addBusinessDays(day, 1);
    }

    public static LocalDate estimateDelivery(OffsetDateTime placedAt, String region) {
        return addBusinessDays(shipDate(placedAt), TRANSIT_DAYS.get(region));
    }

    public static String trackingNumber(int orderId, String carrier) {
        return String.format("ORB-%s-%06d", carrier.toUpperCase(), orderId);
    }

    public static String pickCarrier(int weightG, String region) {
        if (!region.equals("US")) {
            return "globex";
        }
        return weightG <= 2000 ? "speedy" : "freight";
    }

    /** "12 Main St, Springfield, 62704" becomes an Address. Throws when a part is missing. */
    public static Address parseAddress(String raw) {
        String[] parts = raw.split(",", -1);
        for (int index = 0; index < parts.length; index++) {
            parts[index] = parts[index].strip();
        }
        if (parts.length != 3 || List.of(parts).contains("")) {
            throw new IllegalArgumentException("address needs street, city and zip");
        }
        return new Address(parts[0], parts[1], parts[2]);
    }

    public static String formatWeight(int weightG) {
        return String.format(Locale.ROOT, "%.2f kg", weightG / 1000.0);
    }
}
