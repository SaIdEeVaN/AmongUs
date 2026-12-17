package testkit;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

/** Assertions and small helpers for the Orbit Mart tests. Part of the test kit: it is not yours to edit. */
public final class Check {
    private Check() {}

    /** Code that may throw, for assertThrows. */
    @FunctionalInterface
    public interface Action {
        void run() throws Throwable;
    }

    public static void fail(String message) {
        throw new AssertionError(message);
    }

    public static void assertTrue(boolean value) {
        if (!value) {
            fail("expected true but was false");
        }
    }

    public static void assertTrue(String message, boolean value) {
        if (!value) {
            fail(message);
        }
    }

    public static void assertFalse(boolean value) {
        if (value) {
            fail("expected false but was true");
        }
    }

    public static void assertNull(Object value) {
        if (value != null) {
            fail("expected null but was " + show(value));
        }
    }

    public static void assertEquals(Object expected, Object actual) {
        if (expected instanceof Number && actual instanceof Number && !(expected instanceof BigDecimal)) {
            Number e = (Number) expected;
            Number a = (Number) actual;
            boolean same = (e instanceof Double || e instanceof Float || a instanceof Double || a instanceof Float)
                    ? e.doubleValue() == a.doubleValue() : e.longValue() == a.longValue();
            if (!same) {
                fail("expected " + show(expected) + " but was " + show(actual));
            }
            return;
        }
        if (!Objects.equals(expected, actual)) {
            fail("expected " + show(expected) + " but was " + show(actual));
        }
    }

    public static void assertEquals(long expected, long actual) {
        if (expected != actual) {
            fail("expected " + expected + " but was " + actual);
        }
    }

    public static void assertEquals(double expected, double actual) {
        if (expected != actual) {
            fail("expected " + expected + " but was " + actual);
        }
    }

    public static void assertThrows(Class<? extends Throwable> expected, Action action) {
        try {
            action.run();
        } catch (Throwable error) {
            if (expected.isInstance(error)) {
                return;
            }
            fail("expected " + expected.getSimpleName() + " but got " + error.getClass().getSimpleName()
                    + (error.getMessage() == null ? "" : ": " + error.getMessage()));
        }
        fail("expected " + expected.getSimpleName() + " but nothing was thrown");
    }

    private static String show(Object value) {
        return value instanceof String ? "\"" + value + "\"" : String.valueOf(value);
    }

    /** cart("ORB-001", 2, "ORB-003", 1): a map that keeps the order you wrote. */
    public static Map<String, Integer> cart(Object... pairs) {
        Map<String, Integer> map = new LinkedHashMap<>();
        for (int index = 0; index < pairs.length; index += 2) {
            map.put((String) pairs[index], (Integer) pairs[index + 1]);
        }
        return map;
    }

    public static OffsetDateTime utc(int year, int month, int day, int hour, int minute) {
        return OffsetDateTime.of(year, month, day, hour, minute, 0, 0, ZoneOffset.UTC);
    }

    public static OffsetDateTime at(int year, int month, int day, int hour, int minute, ZoneOffset offset) {
        return OffsetDateTime.of(year, month, day, hour, minute, 0, 0, offset);
    }

    public static ZoneOffset offset(int hours, int minutes) {
        return ZoneOffset.ofHoursMinutes(hours, minutes);
    }

    public static LocalDate date(int year, int month, int day) {
        return LocalDate.of(year, month, day);
    }

    public static LocalDateTime local(int year, int month, int day, int hour, int minute) {
        return LocalDateTime.of(year, month, day, hour, minute);
    }
}
