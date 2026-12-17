/* Dates and times for Orbit Mart: a calendar date, a moment with a UTC offset, and a local time with no offset.
 * Part of the test kit: it is not yours to edit. */
#ifndef ORBIT_CALENDAR_H
#define ORBIT_CALENDAR_H

#include <stdbool.h>
#include <stdio.h>

typedef struct {
    int year, month, day;
} Date;

/* A moment with its offset from UTC in minutes (India is +330, New York in winter -300). */
typedef struct {
    Date date;
    int hour, minute, second;
    int offset_minutes;
} DateTime;

/* A wall-clock time with no offset: nobody can say which instant it means. */
typedef struct {
    Date date;
    int hour, minute, second;
} LocalDateTime;

/* Days since 1970-01-01 in the proleptic Gregorian calendar. */
static inline long long days_from_civil(int year, int month, int day) {
    year -= month <= 2;
    long long era = (year >= 0 ? year : year - 399) / 400;
    unsigned yoe = (unsigned)(year - era * 400);
    unsigned doy = (153 * (unsigned)(month + (month > 2 ? -3 : 9)) + 2) / 5 + (unsigned)day - 1;
    unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + (long long)doe - 719468;
}

static inline Date date_from_days(long long z) {
    z += 719468;
    long long era = (z >= 0 ? z : z - 146096) / 146097;
    unsigned doe = (unsigned)(z - era * 146097);
    unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    unsigned mp = (5 * doy + 2) / 153;
    Date d;
    d.day = (int)(doy - (153 * mp + 2) / 5 + 1);
    d.month = (int)(mp < 10 ? mp + 3 : mp - 9);
    d.year = (int)(yoe + era * 400) + (d.month <= 2);
    return d;
}

static inline Date date(int year, int month, int day) { Date d = {year, month, day}; return d; }
static inline long long date_days(Date d) { return days_from_civil(d.year, d.month, d.day); }
static inline Date date_plus_days(Date d, long long count) { return date_from_days(date_days(d) + count); }
/* 1 for Monday up to 7 for Sunday */
static inline int date_weekday(Date d) { return (int)(((date_days(d) % 7) + 7 + 3) % 7) + 1; }
static inline bool date_before(Date a, Date b) { return date_days(a) < date_days(b); }
static inline bool date_equal(Date a, Date b) { return a.year == b.year && a.month == b.month && a.day == b.day; }
/* ISO 8601 into out, which holds at least 11 characters: 2026-03-02 */
static inline void date_iso(Date d, char* out) { snprintf(out, 11, "%04u-%02u-%02u", (unsigned)d.year % 10000u, (unsigned)d.month % 100u, (unsigned)d.day % 100u); }

static inline long long datetime_epoch(DateTime t) {
    return date_days(t.date) * 86400LL + t.hour * 3600LL + t.minute * 60LL + t.second - t.offset_minutes * 60LL;
}
static inline DateTime datetime_from_epoch(long long seconds, int offset_minutes) {
    long long local = seconds + offset_minutes * 60LL;
    long long days = local >= 0 ? local / 86400 : (local - 86399) / 86400;
    long long rest = local - days * 86400;
    DateTime t = {date_from_days(days), (int)(rest / 3600), (int)(rest % 3600 / 60), (int)(rest % 60), offset_minutes};
    return t;
}
static inline DateTime datetime_plus_seconds(DateTime t, long long count) { return datetime_from_epoch(datetime_epoch(t) + count, t.offset_minutes); }
static inline DateTime datetime_plus_minutes(DateTime t, long long count) { return datetime_plus_seconds(t, count * 60); }
/* The same instant, seen at another offset. */
static inline DateTime with_offset_same_instant(DateTime t, int offset) { return datetime_from_epoch(datetime_epoch(t), offset); }
/* The same wall-clock time with another offset: a DIFFERENT instant. */
static inline DateTime with_offset_same_local(DateTime t, int offset) { t.offset_minutes = offset; return t; }
static inline bool datetime_before(DateTime a, DateTime b) { return datetime_epoch(a) < datetime_epoch(b); }
static inline bool datetime_after(DateTime a, DateTime b) { return datetime_epoch(a) > datetime_epoch(b); }
/* the same instant at the same offset */
static inline bool datetime_equal(DateTime a, DateTime b) {
    return date_equal(a.date, b.date) && a.hour == b.hour && a.minute == b.minute && a.second == b.second && a.offset_minutes == b.offset_minutes;
}

static inline int offset(int hours, int minutes) { return hours * 60 + (hours < 0 ? -minutes : minutes); }
static inline DateTime utc(int year, int month, int day, int hour, int minute) { DateTime t = {{year, month, day}, hour, minute, 0, 0}; return t; }
static inline DateTime at(int year, int month, int day, int hour, int minute, int offset_minutes) {
    DateTime t = {{year, month, day}, hour, minute, 0, offset_minutes};
    return t;
}
static inline LocalDateTime local(int year, int month, int day, int hour, int minute) {
    LocalDateTime t = {{year, month, day}, hour, minute, 0};
    return t;
}

#endif
