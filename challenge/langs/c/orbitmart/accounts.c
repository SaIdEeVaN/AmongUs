#include "orbitmart/accounts.h"

#include <ctype.h>
#include <stdio.h>
#include <string.h>

const int MIN_PASSWORD_LENGTH = 8;
const int MAX_FAILED_LOGINS = 3;
const int SESSION_MINUTES = 30;
const char* const SALT = "orbit-mart";
const Tier TIERS[3] = {{0, "bronze"}, {500, "silver"}, {2000, "gold"}};
static const int TIER_DISCOUNT_PERCENT[3] = {0, 5, 10};

#define MAX_USERS 64

static User users[MAX_USERS];
static int user_count;
static char tier_cache[MAX_USERS][16];  /* "" means not cached */

static const char* strip(const char* text) {
    char* out = orbit_text();
    while (*text && isspace((unsigned char)*text)) text++;
    snprintf(out, ORBIT_TEXT_SIZE, "%s", text);
    size_t length = strlen(out);
    while (length > 0 && isspace((unsigned char)out[length - 1])) out[--length] = '\0';
    return out;
}

const char* normalize_email(const char* email) {
    char* clean = (char*)strip(email);
    for (char* c = clean; *c; c++) *c = (char)tolower((unsigned char)*c);
    return clean;
}

static bool local_part_ok(const char* local, size_t length) {
    if (length == 0) return false;
    for (size_t i = 0; i < length; i++) {
        if (!isalnum((unsigned char)local[i]) && !strchr("._%+-", local[i])) return false;
    }
    return true;
}

/* at least two labels of letters, digits and hyphens; the last is two or more letters */
static bool domain_ok(const char* domain) {
    int labels = 0;
    const char* label = domain;
    for (;;) {
        const char* end = strchr(label, '.');
        size_t length = end ? (size_t)(end - label) : strlen(label);
        if (length == 0) return false;
        for (size_t i = 0; i < length; i++) {
            if (!isalnum((unsigned char)label[i]) && label[i] != '-') return false;
        }
        labels++;
        if (!end) {
            if (labels < 2 || length < 2) return false;
            for (size_t i = 0; i < length; i++) {
                if (!isalpha((unsigned char)label[i])) return false;
            }
            return true;
        }
        label = end + 1;
    }
}

bool valid_email(const char* email) {
    const char* at = strchr(email, '@');
    if (at == NULL || strchr(at + 1, '@') != NULL) return false;
    return local_part_ok(email, (size_t)(at - email)) && domain_ok(at + 1);
}

bool valid_password(const char* password) {
    bool has_digit = false;
    for (const char* c = password; *c; c++) has_digit = has_digit || isdigit((unsigned char)*c);
    return (int)strlen(password) >= MIN_PASSWORD_LENGTH && has_digit;
}

/* FNV-1a, 64 bits, as 16 hex digits (a demo shop, not a real password store) */
const char* hash_password(const char* password) {
    unsigned long long hash = 14695981039346656037ULL;
    for (const char* parts[2] = {SALT, password}, **part = parts; part < parts + 2; part++) {
        for (const unsigned char* c = (const unsigned char*)*part; *c; c++) {
            hash ^= *c;
            hash *= 1099511628211ULL;
        }
    }
    char* text = orbit_text();
    snprintf(text, ORBIT_TEXT_SIZE, "%016llx", hash);
    return text;
}

static int find_user(const char* email) {
    const char* key = normalize_email(email);
    for (int i = 0; i < user_count; i++) {
        if (strcmp(users[i].email, key) == 0) return i;
    }
    return -1;
}

const char* register_user(const char* email, const char* password, const char* name) {
    email = normalize_email(email);
    if (!valid_email(email)) {
        orbit_fail("invalid email");
        return NULL;
    }
    if (!valid_password(password)) {
        orbit_fail("weak password");
        return NULL;
    }
    if (find_user(email) >= 0) {
        orbit_fail("email already registered");
        return NULL;
    }
    if (user_count >= MAX_USERS) {
        orbit_fail("too many users");
        return NULL;
    }
    User* user = &users[user_count++];
    snprintf(user->email, sizeof user->email, "%s", email);
    snprintf(user->name, sizeof user->name, "%s", strip(name));
    snprintf(user->password_hash, sizeof user->password_hash, "%s", hash_password(password));
    user->points = 0;
    user->failed_logins = 0;
    user->locked = false;
    return user->email;
}

User* get_user(const char* email) {
    int index = find_user(email);
    return index < 0 ? NULL : &users[index];
}

bool login(const char* email, const char* password) {
    User* user = get_user(email);
    if (user == NULL || user->locked) {
        return false;
    }
    if (strcmp(user->password_hash, hash_password(password)) == 0) {
        user->failed_logins = 0;
        return true;
    }
    user->failed_logins += 1;
    if (user->failed_logins >= MAX_FAILED_LOGINS) {
        user->locked = true;
    }
    return false;
}

void unlock(const char* email) {
    User* user = get_user(email);
    user->locked = false;
    user->failed_logins = 0;
}

const char* tier_for_points(int points) {
    const char* tier = TIERS[0].name;
    for (int i = 0; i < 3; i++) {
        if (points >= TIERS[i].minimum) {
            tier = TIERS[i].name;
        }
    }
    return tier;
}

int add_points(const char* email, int points) {
    User* user = get_user(email);
    if (points < 0) {
        orbit_fail("points must not be negative");
        return -1;
    }
    user->points += points;
    tier_cache[user - users][0] = '\0';
    return user->points;
}

const char* tier_of(const char* email) {
    int index = find_user(email);
    if (tier_cache[index][0] == '\0') {
        snprintf(tier_cache[index], sizeof tier_cache[index], "%s", tier_for_points(users[index].points));
    }
    return tier_cache[index];
}

int discount_percent(const char* email) {
    const char* tier = tier_of(email);
    for (int i = 0; i < 3; i++) {
        if (strcmp(TIERS[i].name, tier) == 0) return TIER_DISCOUNT_PERCENT[i];
    }
    return 0;
}

int points_to_next_tier(int points) {
    for (int i = 0; i < 3; i++) {
        if (TIERS[i].minimum > points) {
            return TIERS[i].minimum - points;
        }
    }
    return 0;
}

/* issued_at carries its offset; a session lasts SESSION_MINUTES. */
DateTime session_expires_at(DateTime issued_at) {
    return datetime_plus_minutes(issued_at, SESSION_MINUTES);
}

bool session_valid(DateTime issued_at, DateTime now) {
    return datetime_before(now, session_expires_at(issued_at));
}

/* A moment at any offset becomes the same instant in UTC. */
DateTime to_utc(DateTime moment) {
    return with_offset_same_instant(moment, 0);
}

DateTime to_utc_local(LocalDateTime moment) {
    orbit_fail("naive datetime");
    DateTime nothing = {moment.date, moment.hour, moment.minute, moment.second, 0};
    return nothing;
}

const char* display_name(const char* email) {
    User* user = get_user(email);
    char* shown = orbit_text();
    bool start = true;
    size_t length = 0;
    for (const char* c = user->name; *c && length + 2 < ORBIT_TEXT_SIZE; c++) {
        if (isspace((unsigned char)*c)) {
            start = true;
            continue;
        }
        if (start && length > 0) shown[length++] = ' ';
        shown[length++] = (char)(start ? toupper((unsigned char)*c) : tolower((unsigned char)*c));
        start = false;
    }
    shown[length] = '\0';
    return shown;
}

const char* mask_email(const char* email) {
    const char* normalized = normalize_email(email);
    const char* at = strchr(normalized, '@');
    size_t local = (size_t)(at - normalized);
    char* masked = orbit_text();
    masked[0] = normalized[0];
    size_t stars = local - 1;
    memset(masked + 1, '*', stars);
    snprintf(masked + 1 + stars, ORBIT_TEXT_SIZE - 1 - stars, "%s", at);
    return masked;
}

const char* initials(const char* email) {
    User* user = get_user(email);
    char* letters = orbit_text();
    size_t length = 0;
    bool start = true;
    for (const char* c = user->name; *c; c++) {
        if (isspace((unsigned char)*c)) {
            start = true;
        } else if (start) {
            letters[length++] = (char)toupper((unsigned char)*c);
            start = false;
        }
    }
    letters[length] = '\0';
    return letters;
}
