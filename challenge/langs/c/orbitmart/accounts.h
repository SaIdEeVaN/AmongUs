/* Accounts: registration, login, loyalty tiers and sessions. */
#ifndef ORBITMART_ACCOUNTS_H
#define ORBITMART_ACCOUNTS_H

#include <stdbool.h>

#include "testkit/calendar.h"
#include "testkit/support.h"

/* A loyalty tier and the lifetime points it starts at. */
typedef struct {
    int minimum;
    const char* name;
} Tier;

typedef struct {
    char email[128];
    char name[128];
    char password_hash[17];
    int points;
    int failed_logins;
    bool locked;
} User;

extern const int MIN_PASSWORD_LENGTH;
extern const int MAX_FAILED_LOGINS;
extern const int SESSION_MINUTES;
extern const char* const SALT;
extern const Tier TIERS[3];  /* lowest first */
extern const int TIER_DISCOUNT_PERCENT[3];  /* in the order of TIERS */

const char* normalize_email(const char* email);
bool valid_email(const char* email);
bool valid_password(const char* password);
const char* hash_password(const char* password);
/* The normalized email, or NULL after orbit_fail when the email, the password or a duplicate is refused. */
const char* register_user(const char* email, const char* password, const char* name);
User* get_user(const char* email);  /* NULL when there is no such user */
bool login(const char* email, const char* password);
void unlock(const char* email);
const char* tier_for_points(int points);
int add_points(const char* email, int points);  /* the new total, or -1 after orbit_fail */
const char* tier_of(const char* email);
int discount_percent(const char* email);
int points_to_next_tier(int points);
DateTime session_expires_at(DateTime issued_at);
bool session_valid(DateTime issued_at, DateTime now);
DateTime to_utc(DateTime moment);
/* A local time without an offset is refused (orbit_fail): nobody can say which instant it means. */
DateTime to_utc_local(LocalDateTime moment);
const char* display_name(const char* email);
const char* mask_email(const char* email);
const char* initials(const char* email);

#endif
