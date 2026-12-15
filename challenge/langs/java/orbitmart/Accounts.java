package orbitmart;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** Accounts: registration, login, loyalty tiers and sessions. */
public class Accounts {
    public static final Pattern EMAIL_PATTERN = Pattern.compile("^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)*\\.[A-Za-z]{2,}$");
    public static final int MIN_PASSWORD_LENGTH = 8;
    public static final int MAX_FAILED_LOGINS = 3;
    public static final int SESSION_MINUTES = 30;
    public static final String SALT = "orbit-mart";

    /** A loyalty tier and the lifetime points it starts at. */
    public record Tier(int minimum, String name) {}

    // lowest first
    public static final List<Tier> TIERS = List.of(new Tier(0, "bronze"), new Tier(500, "silver"), new Tier(2000, "gold"));
    public static final Map<String, Integer> TIER_DISCOUNT_PERCENT = Map.of("bronze", 0, "silver", 5, "gold", 10);

    public static class User {
        public String email;
        public String name;
        public String passwordHash;
        public int points;
        public int failedLogins;
        public boolean locked;
    }

    private static final Map<String, User> users = new HashMap<>();
    private static final Map<String, String> tierCache = new HashMap<>();

    public static void reset() {
        users.clear();
        tierCache.clear();
    }

    public static String normalizeEmail(String email) {
        return email.strip().toLowerCase();
    }

    public static boolean validEmail(String email) {
        return EMAIL_PATTERN.matcher(email == null ? "" : email).matches();
    }

    public static boolean validPassword(String password) {
        return password.length() >= MIN_PASSWORD_LENGTH && password.chars().anyMatch(Character::isDigit);
    }

    public static String hashPassword(String password) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest((SALT + password).getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    public static String register(String email, String password, String name) {
        email = normalizeEmail(email);
        if (!validEmail(email)) {
            throw new IllegalArgumentException("invalid email");
        }
        if (!validPassword(password)) {
            throw new IllegalArgumentException("weak password");
        }
        if (users.containsKey(email)) {
            throw new IllegalArgumentException("email already registered");
        }
        User user = new User();
        user.email = email;
        user.name = name.strip();
        user.passwordHash = hashPassword(password);
        user.points = 0;
        user.failedLogins = 0;
        user.locked = false;
        users.put(email, user);
        return email;
    }

    public static User getUser(String email) {
        return users.get(normalizeEmail(email));
    }

    public static boolean login(String email, String password) {
        User user = getUser(email);
        if (user == null || user.locked) {
            return false;
        }
        if (user.passwordHash.equals(hashPassword(password))) {
            user.failedLogins = 0;
            return true;
        }
        user.failedLogins += 1;
        if (user.failedLogins >= MAX_FAILED_LOGINS) {
            user.locked = true;
        }
        return false;
    }

    public static void unlock(String email) {
        User user = getUser(email);
        user.locked = false;
        user.failedLogins = 0;
    }

    public static String tierForPoints(int points) {
        String tier = TIERS.get(0).name();
        for (Tier candidate : TIERS) {
            if (points >= candidate.minimum()) {
                tier = candidate.name();
            }
        }
        return tier;
    }

    public static int addPoints(String email, int points) {
        User user = getUser(email);
        if (points < 0) {
            throw new IllegalArgumentException("points must not be negative");
        }
        user.points += points;
        tierCache.remove(user.email);
        return user.points;
    }

    public static String tierOf(String email) {
        String key = normalizeEmail(email);
        if (!tierCache.containsKey(key)) {
            tierCache.put(key, tierForPoints(getUser(key).points));
        }
        return tierCache.get(key);
    }

    public static int discountPercent(String email) {
        return TIER_DISCOUNT_PERCENT.get(tierOf(email));
    }

    public static int pointsToNextTier(int points) {
        for (Tier tier : TIERS) {
            if (tier.minimum() > points) {
                return tier.minimum() - points;
            }
        }
        return 0;
    }

    /** issuedAt carries its offset; a session lasts SESSION_MINUTES. */
    public static OffsetDateTime sessionExpiresAt(OffsetDateTime issuedAt) {
        return issuedAt.plusMinutes(SESSION_MINUTES);
    }

    public static boolean sessionValid(OffsetDateTime issuedAt, OffsetDateTime now) {
        return now.isBefore(sessionExpiresAt(issuedAt));
    }

    /** A moment at any offset becomes the same instant in UTC. */
    public static OffsetDateTime toUtc(OffsetDateTime moment) {
        return moment.withOffsetSameInstant(ZoneOffset.UTC);
    }

    /** A local time without an offset is rejected: nobody can say which instant it means. */
    public static OffsetDateTime toUtc(LocalDateTime moment) {
        throw new IllegalArgumentException("naive datetime");
    }

    public static String displayName(String email) {
        User user = getUser(email);
        List<String> words = new ArrayList<>();
        for (String part : user.name.split("\\s+")) {
            if (!part.isEmpty()) {
                words.add(part.substring(0, 1).toUpperCase() + part.substring(1).toLowerCase());
            }
        }
        return String.join(" ", words);
    }

    public static String maskEmail(String email) {
        String normalized = normalizeEmail(email);
        int at = normalized.indexOf('@');
        String local = normalized.substring(0, at);
        String domain = normalized.substring(at + 1);
        return local.charAt(0) + "*".repeat(local.length() - 1) + "@" + domain;
    }

    public static String initials(String email) {
        User user = getUser(email);
        StringBuilder letters = new StringBuilder();
        for (String part : user.name.split("\\s+")) {
            if (!part.isEmpty()) {
                letters.append(Character.toUpperCase(part.charAt(0)));
            }
        }
        return letters.toString();
    }
}
