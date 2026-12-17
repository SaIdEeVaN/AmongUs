package orbitmart;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Reports: revenue, rankings and CSV exports built on billing and inventory. */
public class Reports {
    /** A ranked key (a SKU or an email) and its amount (units or cents). */
    public record Ranked(String key, int amount) {}

    /** First day (inclusive) and the first day of the next month (exclusive). */
    public record DateRange(LocalDate start, LocalDate end) {}

    public record Summary(int orders, int revenue, int average, List<Ranked> top) {}

    public static int netRevenue(Billing.Order order) {
        if (order.status.equals("cancelled")) {
            return 0;
        }
        return order.invoice.total() - order.refunded;
    }

    public static int revenueTotal(List<Billing.Order> orders) {
        int total = 0;
        for (Billing.Order order : orders) {
            total += netRevenue(order);
        }
        return total;
    }

    /** ISO date to cents, using the UTC calendar day the order was placed. */
    public static Map<String, Integer> revenueByDay(List<Billing.Order> orders) {
        Map<String, Integer> totals = new TreeMap<>();
        for (Billing.Order order : orders) {
            String day = order.placedAt.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate().toString();
            totals.put(day, totals.getOrDefault(day, 0) + netRevenue(order));
        }
        return totals;
    }

    public static Map<String, Integer> unitsSold(List<Billing.Order> orders) {
        Map<String, Integer> sold = new LinkedHashMap<>();
        for (Billing.Order order : orders) {
            if (order.status.equals("cancelled")) {
                continue;
            }
            for (Map.Entry<String, Integer> line : order.cart.entrySet()) {
                sold.put(line.getKey(), sold.getOrDefault(line.getKey(), 0) + line.getValue());
            }
        }
        return sold;
    }

    /** Best sellers first; ties broken by SKU. */
    public static List<Ranked> topProducts(List<Billing.Order> orders, int count) {
        List<Ranked> best = new ArrayList<>();
        for (Map.Entry<String, Integer> entry : unitsSold(orders).entrySet()) {
            best.add(new Ranked(entry.getKey(), entry.getValue()));
        }
        best.sort(Comparator.comparing((Ranked item) -> -item.amount()).thenComparing(Ranked::key));
        return best.subList(0, Math.min(count, best.size()));
    }

    public static List<Ranked> topProducts(List<Billing.Order> orders) {
        return topProducts(orders, 3);
    }

    public static int averageOrderValue(List<Billing.Order> orders) {
        List<Billing.Order> live = new ArrayList<>();
        for (Billing.Order order : orders) {
            if (!order.status.equals("cancelled")) {
                live.add(order);
            }
        }
        if (live.isEmpty()) {
            return 0;
        }
        return Billing.roundHalfUp(BigDecimal.valueOf(revenueTotal(live)).divide(BigDecimal.valueOf(live.size()), MathContext.DECIMAL128));
    }

    public static DateRange monthRange(int year, int month) {
        LocalDate start = LocalDate.of(year, month, 1);
        LocalDate end;
        if (month == 12) {
            end = LocalDate.of(year + 1, 1, 1);
        } else {
            end = LocalDate.of(year, month + 1, 1);
        }
        return new DateRange(start, end);
    }

    public static List<Billing.Order> ordersInMonth(List<Billing.Order> orders, int year, int month) {
        DateRange range = monthRange(year, month);
        List<Billing.Order> found = new ArrayList<>();
        for (Billing.Order order : orders) {
            LocalDate placed = order.placedAt.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate();
            if (!placed.isBefore(range.start()) && placed.isBefore(range.end())) {
                found.add(order);
            }
        }
        return found;
    }

    private static String csvField(Object value) {
        String text = String.valueOf(value);
        if (text.contains(",") || text.contains("\"") || text.contains("\n") || text.contains("\r")) {
            return "\"" + text.replace("\"", "\"\"") + "\"";
        }
        return text;
    }

    public static String toCsv(List<Map<String, Object>> rows, List<String> columns) {
        StringBuilder out = new StringBuilder();
        List<String> header = new ArrayList<>();
        for (String column : columns) {
            header.add(csvField(column));
        }
        out.append(String.join(",", header)).append("\n");
        for (Map<String, Object> row : rows) {
            List<String> cells = new ArrayList<>();
            for (String column : columns) {
                cells.add(csvField(row.get(column)));
            }
            out.append(String.join(",", cells)).append("\n");
        }
        return out.toString();
    }

    public static double percentOneDecimal(int part, int whole) {
        return BigDecimal.valueOf(part).multiply(BigDecimal.valueOf(100)).divide(BigDecimal.valueOf(whole), MathContext.DECIMAL128)
                .setScale(1, RoundingMode.HALF_UP).doubleValue();
    }

    /** Percent of orders that were cancelled or had any refund, one decimal. */
    public static double refundRate(List<Billing.Order> orders) {
        if (orders.isEmpty()) {
            return 0.0;
        }
        int hit = 0;
        for (Billing.Order order : orders) {
            if (order.status.equals("cancelled") || order.refunded > 0) {
                hit += 1;
            }
        }
        return percentOneDecimal(hit, orders.size());
    }

    public static int inventoryValuation() {
        return Inventory.inventoryValue();
    }

    public static List<Ranked> customerRanking(List<Billing.Order> orders, int count) {
        Map<String, Integer> spent = new LinkedHashMap<>();
        for (Billing.Order order : orders) {
            spent.put(order.email, spent.getOrDefault(order.email, 0) + netRevenue(order));
        }
        List<Ranked> ranked = new ArrayList<>();
        for (Map.Entry<String, Integer> entry : spent.entrySet()) {
            ranked.add(new Ranked(entry.getKey(), entry.getValue()));
        }
        ranked.sort(Comparator.comparing((Ranked item) -> -item.amount()).thenComparing(Ranked::key));
        return ranked.subList(0, Math.min(count, ranked.size()));
    }

    /** Change from previous to current as a percent, one decimal; null when previous is 0. */
    public static Double growthPercent(int previous, int current) {
        if (previous == 0) {
            return null;
        }
        return BigDecimal.valueOf(current).subtract(BigDecimal.valueOf(previous)).multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(previous), MathContext.DECIMAL128).setScale(1, RoundingMode.HALF_UP).doubleValue();
    }

    public static Summary summary(List<Billing.Order> orders) {
        return new Summary(orders.size(), revenueTotal(orders), averageOrderValue(orders), topProducts(orders, 1));
    }
}
