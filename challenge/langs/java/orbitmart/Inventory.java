package orbitmart;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;

/** Inventory: catalog, stock levels, reservations and a small availability cache. */
public class Inventory {
    public static final Pattern SKU_PATTERN = Pattern.compile("^ORB-\\d{3}$");
    public static final int LOW_STOCK_THRESHOLD = 5;
    public static final int TARGET_STOCK = 25;

    /** A catalog entry: price in cents, weight in grams. */
    public record Item(String name, int price, int weight) {}

    /** One line of the stock report. */
    public record StockRow(String sku, String name, int onHand, int reserved, int available) {}

    // sorted by SKU
    public static final Map<String, Item> CATALOG = new TreeMap<>(Map.of(
        "ORB-001", new Item("Orbit Mug", 1200, 350),
        "ORB-002", new Item("Comet T-Shirt", 2500, 220),
        "ORB-003", new Item("Nebula Notebook", 800, 300),
        "ORB-004", new Item("Rover Backpack", 6400, 1100),
        "ORB-005", new Item("Lunar Lamp", 3900, 900),
        "ORB-006", new Item("Satellite Socks", 900, 100)
    ));
    public static final Map<String, Integer> INITIAL_STOCK = Map.of(
        "ORB-001", 20,
        "ORB-002", 12,
        "ORB-003", 30,
        "ORB-004", 6,
        "ORB-005", 8,
        "ORB-006", 40
    );

    private static final Map<String, Integer> onHand = new HashMap<>();
    private static final Map<String, Integer> reserved = new HashMap<>();
    private static final Map<String, Integer> availabilityCache = new HashMap<>();

    static {
        reset();
    }

    public static void reset() {
        onHand.clear();
        onHand.putAll(INITIAL_STOCK);
        reserved.clear();
        for (String sku : INITIAL_STOCK.keySet()) {
            reserved.put(sku, 0);
        }
        availabilityCache.clear();
    }

    public static boolean validSku(String sku) {
        return sku != null && SKU_PATTERN.matcher(sku).matches() && CATALOG.containsKey(sku);
    }

    /** Unit price in cents. */
    public static int priceOf(String sku) {
        return CATALOG.get(sku).price();
    }

    /** Unit weight in grams. */
    public static int weightOf(String sku) {
        return CATALOG.get(sku).weight();
    }

    public static String nameOf(String sku) {
        return CATALOG.get(sku).name();
    }

    public static int onHand(String sku) {
        return onHand.get(sku);
    }

    public static int reserved(String sku) {
        return reserved.get(sku);
    }

    public static int available(String sku) {
        return onHand.get(sku) - reserved.get(sku);
    }

    public static int cachedAvailable(String sku) {
        if (!availabilityCache.containsKey(sku)) {
            availabilityCache.put(sku, available(sku));
        }
        return availabilityCache.get(sku);
    }

    private static void invalidate(String sku) {
        availabilityCache.remove(sku);
    }

    /** quantity arrives as a double (it can come from a scale or a CSV import), so it must be a whole number. */
    public static int addStock(String sku, double quantity) {
        if (!validSku(sku)) {
            throw new IllegalArgumentException("unknown sku");
        }
        if (quantity != Math.floor(quantity) || quantity <= 0) {
            throw new IllegalArgumentException("quantity must be a positive whole number");
        }
        onHand.put(sku, onHand.get(sku) + (int) quantity);
        invalidate(sku);
        return onHand.get(sku);
    }

    /** Hold stock for an order. Returns false when there is not enough available. */
    public static boolean reserve(String sku, int quantity) {
        if (!validSku(sku)) {
            throw new IllegalArgumentException("unknown sku");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available(sku) < quantity) {
            return false;
        }
        reserved.put(sku, reserved.get(sku) + quantity);
        invalidate(sku);
        return true;
    }

    public static void release(String sku, int quantity) {
        reserved.put(sku, Math.max(0, reserved.get(sku) - quantity));
        invalidate(sku);
    }

    /** Turn a reservation into a sale. */
    public static void commit(String sku, int quantity) {
        if (reserved.get(sku) < quantity) {
            throw new IllegalArgumentException("not reserved");
        }
        reserved.put(sku, reserved.get(sku) - quantity);
        onHand.put(sku, onHand.get(sku) - quantity);
        invalidate(sku);
    }

    public static List<String> lowStock() {
        List<String> low = new ArrayList<>();
        for (String sku : CATALOG.keySet()) {
            if (available(sku) <= LOW_STOCK_THRESHOLD) {
                low.add(sku);
            }
        }
        return low;
    }

    public static int restockSuggestion(String sku) {
        return Math.max(0, TARGET_STOCK - available(sku));
    }

    public static int inventoryValue() {
        int total = 0;
        for (String sku : CATALOG.keySet()) {
            total += onHand.get(sku) * priceOf(sku);
        }
        return total;
    }

    /** Apply {sku: delta} atomically: if any result would dip below reserved stock, change nothing. */
    public static void bulkAdjust(Map<String, Integer> deltas) {
        for (Map.Entry<String, Integer> change : deltas.entrySet()) {
            String sku = change.getKey();
            if (!validSku(sku)) {
                throw new IllegalArgumentException("unknown sku");
            }
            if (onHand.get(sku) + change.getValue() < reserved.get(sku)) {
                throw new IllegalArgumentException("would drop below reserved stock");
            }
        }
        for (Map.Entry<String, Integer> change : deltas.entrySet()) {
            String sku = change.getKey();
            onHand.put(sku, onHand.get(sku) + change.getValue());
            invalidate(sku);
        }
    }

    public static List<String> search(String term) {
        String needle = term.strip().toLowerCase();
        List<String> found = new ArrayList<>();
        for (Map.Entry<String, Item> entry : CATALOG.entrySet()) {
            if (entry.getValue().name().toLowerCase().contains(needle)) {
                found.add(entry.getKey());
            }
        }
        return found;
    }

    public static List<StockRow> stockReport() {
        List<StockRow> rows = new ArrayList<>();
        for (String sku : CATALOG.keySet()) {
            rows.add(new StockRow(sku, CATALOG.get(sku).name(), onHand.get(sku), reserved.get(sku), available(sku)));
        }
        return rows;
    }
}
