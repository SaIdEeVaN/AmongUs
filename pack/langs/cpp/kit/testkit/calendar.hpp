// Dates and times for Orbit Mart: a calendar date, a moment with a UTC offset, and a local time with no offset.
// Part of the test kit: it is not yours to edit.
#pragma once

#include <cstdio>
#include <string>

namespace calendar {

// Days since 1970-01-01 for a date in the proleptic Gregorian calendar.
inline long long days_from_civil(int year, int month, int day) {
    year -= month <= 2;
    const long long era = (year >= 0 ? year : year - 399) / 400;
    const unsigned yoe = static_cast<unsigned>(year - era * 400);
    const unsigned doy = (153 * (month + (month > 2 ? -3 : 9)) + 2) / 5 + day - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + static_cast<long long>(doe) - 719468;
}

struct Date {
    int year = 1970;
    int month = 1;
    int day = 1;

    static Date from_days(long long z) {
        z += 719468;
        const long long era = (z >= 0 ? z : z - 146096) / 146097;
        const unsigned doe = static_cast<unsigned>(z - era * 146097);
        const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
        const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
        const unsigned mp = (5 * doy + 2) / 153;
        const int day = static_cast<int>(doy - (153 * mp + 2) / 5 + 1);
        const int month = static_cast<int>(mp < 10 ? mp + 3 : mp - 9);
        const int year = static_cast<int>(yoe + era * 400) + (month <= 2);
        return Date{year, month, day};
    }

    long long days() const { return days_from_civil(year, month, day); }
    Date plus_days(long long count) const { return from_days(days() + count); }
    // 1 for Monday up to 7 for Sunday
    int weekday() const {
        long long z = days();
        int w = static_cast<int>(((z % 7) + 7 + 3) % 7);  // 1970-01-01 was a Thursday (3 counting Monday as 0)
        return w + 1;
    }
    bool is_before(const Date& other) const { return days() < other.days(); }
    bool is_after(const Date& other) const { return days() > other.days(); }
    // ISO 8601: 2026-03-02
    std::string to_string() const {
        char text[16];
        std::snprintf(text, sizeof text, "%04d-%02d-%02d", year, month, day);
        return text;
    }
    bool operator==(const Date&) const = default;
};

// A moment with its offset from UTC in minutes (India is +330, New York in winter -300).
struct DateTime {
    Date date;
    int hour = 0;
    int minute = 0;
    int second = 0;
    int offset_minutes = 0;

    long long epoch_seconds() const {
        return date.days() * 86400LL + hour * 3600LL + minute * 60LL + second - offset_minutes * 60LL;
    }
    static DateTime from_epoch(long long seconds, int offset_minutes) {
        long long local = seconds + offset_minutes * 60LL;
        long long days = local >= 0 ? local / 86400 : (local - 86399) / 86400;
        long long rest = local - days * 86400;
        return DateTime{Date::from_days(days), static_cast<int>(rest / 3600), static_cast<int>(rest % 3600 / 60),
                        static_cast<int>(rest % 60), offset_minutes};
    }
    DateTime plus_seconds(long long count) const { return from_epoch(epoch_seconds() + count, offset_minutes); }
    DateTime plus_minutes(long long count) const { return plus_seconds(count * 60); }
    // The same instant, seen at another offset.
    DateTime with_offset_same_instant(int offset) const { return from_epoch(epoch_seconds(), offset); }
    // The same wall-clock time with another offset: a DIFFERENT instant.
    DateTime with_offset_same_local(int offset) const { return DateTime{date, hour, minute, second, offset}; }
    Date to_local_date() const { return date; }
    bool is_before(const DateTime& other) const { return epoch_seconds() < other.epoch_seconds(); }
    bool is_after(const DateTime& other) const { return epoch_seconds() > other.epoch_seconds(); }
    // Two moments are equal when they are the same instant at the same offset.
    bool operator==(const DateTime&) const = default;
    std::string to_string() const {
        char text[40];
        int offset = offset_minutes < 0 ? -offset_minutes : offset_minutes;
        std::snprintf(text, sizeof text, "%sT%02d:%02d:%02d%c%02d:%02d", date.to_string().c_str(), hour, minute, second,
                      offset_minutes < 0 ? '-' : '+', offset / 60, offset % 60);
        return text;
    }
};

// A wall-clock time with no offset: nobody can say which instant it means.
struct LocalDateTime {
    Date date;
    int hour = 0;
    int minute = 0;
    int second = 0;
    bool operator==(const LocalDateTime&) const = default;
};

inline int offset(int hours, int minutes) { return hours * 60 + (hours < 0 ? -minutes : minutes); }
inline Date date(int year, int month, int day) { return Date{year, month, day}; }
inline DateTime utc(int year, int month, int day, int hour, int minute) { return DateTime{Date{year, month, day}, hour, minute, 0, 0}; }
inline DateTime at(int year, int month, int day, int hour, int minute, int offset_minutes) {
    return DateTime{Date{year, month, day}, hour, minute, 0, offset_minutes};
}
inline LocalDateTime local(int year, int month, int day, int hour, int minute) { return LocalDateTime{Date{year, month, day}, hour, minute, 0}; }

}  // namespace calendar
