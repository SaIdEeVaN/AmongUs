package orbitmart;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Billing: pricing, discounts, tax, orders and refunds. All money is integer cents. */
public class Billing {
    /** A coupon is "percent" (value is a percent) or "fixed" (value is cents). */
    public record Coupon(String kind, int value) {}

    /** One cart line: unit price and line total in cents. */
    public record Line(String sku, int quantity, int unit, int total) {}

    public record Invoice(List<Line> lines, int subtotal, int discounted, int shipping, int tax, int total) {}

    public static class Order {
        public int id;
        public String email;
        public Map<String, Integer> cart;
        public String region;
        public Invoice invoice;
        public String status;
        public int refunded;
        public OffsetDateTime placedAt;

        public Order(int id, String email, Map<String, Integer> cart, String region, Invoice invoice, String status, int refunded, OffsetDateTime placedAt) {
            this.id = id;
            this.email = email;
            this.cart = cart;
            this.region = region;
            this.invoice = invoice;
            this.status = status;
            this.refunded = refunded;
            this.placedAt = placedAt;
        }
    }

    public static final Map<String, BigDecimal> TAX_RATES = Map.of("US", new BigDecimal("0.07"), "EU", new BigDecimal("0.20"), "IN", new BigDecimal("0.18"));
    public static final Map<String, Coupon> COUPONS = Map.of(
        "WELCOME10", new Coupon("percent", 10),
        "FIVEOFF", new Coupon("fixed", 500)
    );
    public static final int MAX_COUPON_PERCENT = 50;
    public static final Map<String, RoundingMode> ROUNDING_MODES = Map.of("half_up", RoundingMode.HALF_UP, "half_even", RoundingMode.HALF_EVEN);
    public static final String ROUNDING = "half_up";
    public static final int CENTS_PER_POINT = 100; // one loyalty point per whole dollar of the final total

    private static final Map<Integer, Order> orders = new TreeMap<>();
    private static int nextOrderId = 1000;

    public static void reset() {
        orders.clear();
        nextOrderId = 1000;
    }

    public static int roundHalfUp(BigDecimal value) {
        return value.setScale(0, ROUNDING_MODES.get(ROUNDING)).intValueExact();
    }

    public static int lineTotal(int unitCents, int quantity) {
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be at least 1");
        }
        return unitCents * quantity;
    }

    /** One Line per sku, sorted by sku. */
    public static List<Line> cartLines(Map<String, Integer> cart) {
        List<Line> lines = new ArrayList<>();
        for (String sku : new TreeMap<>(cart).keySet()) {
            if (!Inventory.validSku(sku)) {
                throw new IllegalArgumentException("unknown sku");
            }
            int unit = Inventory.priceOf(sku);
            lines.add(new Line(sku, cart.get(sku), unit, lineTotal(unit, cart.get(sku))));
        }
        return lines;
    }

    public static int subtotal(List<Line> lines) {
        int sum = 0;
        for (Line line : lines) {
            sum += line.total();
        }
        return sum;
    }

    public static int percentOf(int amount, int percent) {
        return roundHalfUp(BigDecimal.valueOf(amount).multiply(BigDecimal.valueOf(percent)).divide(BigDecimal.valueOf(100)));
    }

    public static int couponDiscount(int amount, String code) {
        if (code == null) {
            return 0;
        }
        if (!COUPONS.containsKey(code)) {
            throw new IllegalArgumentException("unknown coupon");
        }
        Coupon coupon = COUPONS.get(code);
        if (coupon.kind().equals("percent")) {
            return percentOf(amount, Math.min(coupon.value(), MAX_COUPON_PERCENT));
        }
        return Math.min(coupon.value(), amount);
    }

    public static int loyaltyDiscount(String email, int amount) {
        return percentOf(amount, Accounts.discountPercent(email));
    }

    /** Coupon first, then the loyalty discount on what is left. */
    public static int discountedSubtotal(String email, int linesSubtotal, String code) {
        int afterCoupon = linesSubtotal - couponDiscount(linesSubtotal, code);
        return afterCoupon - loyaltyDiscount(email, afterCoupon);
    }

    public static int taxFor(int amount, String region) {
        if (!TAX_RATES.containsKey(region)) {
            throw new IllegalArgumentException("unsupported region");
        }
        return roundHalfUp(BigDecimal.valueOf(amount).multiply(TAX_RATES.get(region)));
    }

    public static Invoice invoice(String email, Map<String, Integer> cart, String region, String code) {
        List<Line> lines = cartLines(cart);
        int sub = subtotal(lines);
        int net = discountedSubtotal(email, sub, code);
        int ship = Shipping.quote(cart, region, net);
        int tax = taxFor(net, region); // tax applies to goods only, not shipping
        return new Invoice(lines, sub, net, ship, tax, net + ship + tax);
    }

    public static Invoice invoice(String email, Map<String, Integer> cart, String region) {
        return invoice(email, cart, region, null);
    }

    public static int pointsForTotal(int total) {
        return total / CENTS_PER_POINT;
    }

    /** Reserve stock, price the cart, record the order and award loyalty points. */
    public static int placeOrder(String email, Map<String, Integer> cart, String region, String code, OffsetDateTime placedAt) {
        Invoice bill = invoice(email, cart, region, code);
        List<Line> held = new ArrayList<>();
        for (Line line : bill.lines()) {
            if (!Inventory.reserve(line.sku(), line.quantity())) {
                for (Line heldLine : held) {
                    Inventory.release(heldLine.sku(), heldLine.quantity());
                }
                throw new IllegalArgumentException("insufficient stock for " + line.sku());
            }
            held.add(line);
        }
        int orderId = nextOrderId;
        nextOrderId += 1;
        orders.put(orderId, new Order(orderId, Accounts.normalizeEmail(email), new LinkedHashMap<>(cart), region, bill, "paid", 0, placedAt));
        for (Line line : held) {
            Inventory.commit(line.sku(), line.quantity());
        }
        Accounts.addPoints(email, pointsForTotal(bill.total()));
        return orderId;
    }

    public static int placeOrder(String email, Map<String, Integer> cart, String region) {
        return placeOrder(email, cart, region, null, null);
    }

    public static Order getOrder(int orderId) {
        return orders.get(orderId);
    }

    public static List<Order> allOrders() {
        return new ArrayList<>(orders.values());
    }

    /** Cancel a paid order: goods go back on the shelf and the whole total is refunded. */
    public static int cancelOrder(int orderId) {
        Order order = orders.get(orderId);
        if (!order.status.equals("paid")) {
            throw new IllegalArgumentException("only paid orders can be cancelled");
        }
        for (Map.Entry<String, Integer> line : order.cart.entrySet()) {
            Inventory.addStock(line.getKey(), line.getValue());
        }
        order.status = "cancelled";
        order.refunded = order.invoice.total();
        return order.refunded;
    }

    public static int refund(int orderId, int amount) {
        Order order = orders.get(orderId);
        if (amount <= 0) {
            throw new IllegalArgumentException("refund must be positive");
        }
        if (order.status.equals("cancelled")) {
            throw new IllegalArgumentException("order already cancelled");
        }
        if (order.refunded + amount > order.invoice.total()) {
            throw new IllegalArgumentException("refund exceeds amount paid");
        }
        order.refunded += amount;
        if (order.refunded == order.invoice.total()) {
            order.status = "refunded";
        }
        return order.refunded;
    }

    /** Split cents into parts shares; the first shares absorb the remainder. */
    public static List<Integer> splitPayment(int total, int parts) {
        if (parts < 1) {
            throw new IllegalArgumentException("need at least one part");
        }
        int base = total / parts;
        int extra = total % parts;
        List<Integer> shares = new ArrayList<>();
        for (int index = 0; index < parts; index++) {
            shares.add(index < extra ? base + 1 : base);
        }
        return shares;
    }

    public static String formatMoney(int cents) {
        String sign = cents < 0 ? "-" : "";
        int amount = Math.abs(cents);
        return String.format("%s$%d.%02d", sign, amount / 100, amount % 100);
    }

    /** Charge for the unused part of a period. */
    public static int prorate(int amount, int daysUsed, int daysTotal) {
        if (daysTotal <= 0 || daysUsed < 0 || daysUsed > daysTotal) {
            throw new IllegalArgumentException("bad period");
        }
        int remaining = daysTotal - daysUsed;
        return roundHalfUp(BigDecimal.valueOf(amount).multiply(BigDecimal.valueOf(remaining)).divide(BigDecimal.valueOf(daysTotal), MathContext.DECIMAL128));
    }
}
