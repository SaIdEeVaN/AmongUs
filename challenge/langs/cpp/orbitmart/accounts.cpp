#include "orbitmart/accounts.hpp"

#include <cctype>
#include <cstdio>
#include <stdexcept>

namespace orbitmart::accounts {

const int MIN_PASSWORD_LENGTH = 8;
const int MAX_FAILED_LOGINS = 3;
const int SESSION_MINUTES = 30;
const std::string SALT = "orbit-mart";
const std::vector<Tier> TIERS = {{0, "bronze"}, {500, "silver"}, {2000, "gold"}};
const std::map<std::string, int> TIER_DISCOUNT_PERCENT = {{"bronze", 0}, {"silver", 5}, {"gold", 10}};

static std::map<std::string, User> users;
static std::map<std::string, std::string> tier_cache;

static std::string strip(const std::string& text) {
    size_t start = 0;
    size_t end = text.size();
    while (start < end && std::isspace(static_cast<unsigned char>(text[start]))) start++;
    while (end > start && std::isspace(static_cast<unsigned char>(text[end - 1]))) end--;
    return text.substr(start, end - start);
}

static std::vector<std::string> words(const std::string& text) {
    std::vector<std::string> found;
    std::string current;
    for (char c : text) {
        if (std::isspace(static_cast<unsigned char>(c))) {
            if (!current.empty()) found.push_back(current);
            current.clear();
        } else {
            current += c;
        }
    }
    if (!current.empty()) found.push_back(current);
    return found;
}

std::string normalize_email(const std::string& email) {
    std::string clean = strip(email);
    for (char& c : clean) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return clean;
}

static bool local_part_ok(const std::string& local) {
    if (local.empty()) return false;
    for (char c : local) {
        if (!std::isalnum(static_cast<unsigned char>(c)) && std::string("._%+-").find(c) == std::string::npos) return false;
    }
    return true;
}

// at least two labels of letters, digits and hyphens; the last is two or more letters
static bool domain_ok(const std::string& domain) {
    std::vector<std::string> labels;
    std::string current;
    for (char c : domain + ".") {
        if (c == '.') {
            labels.push_back(current);
            current.clear();
        } else {
            current += c;
        }
    }
    if (labels.size() < 2) return false;
    for (const std::string& label : labels) {
        if (label.empty()) return false;
        for (char c : label) {
            if (!std::isalnum(static_cast<unsigned char>(c)) && c != '-') return false;
        }
    }
    const std::string& top = labels.back();
    if (top.size() < 2) return false;
    for (char c : top) {
        if (!std::isalpha(static_cast<unsigned char>(c))) return false;
    }
    return true;
}

bool valid_email(const std::string& email) {
    size_t at = email.find('@');
    if (at == std::string::npos || email.find('@', at + 1) != std::string::npos) return false;
    return local_part_ok(email.substr(0, at)) && domain_ok(email.substr(at + 1));
}

bool valid_password(const std::string& password) {
    bool has_digit = false;
    for (char c : password) has_digit = has_digit || std::isdigit(static_cast<unsigned char>(c));
    return static_cast<int>(password.size()) >= MIN_PASSWORD_LENGTH && has_digit;
}

// FNV-1a, 64 bits, as 16 hex digits (a demo shop, not a real password store)
std::string hash_password(const std::string& password) {
    unsigned long long hash = 14695981039346656037ULL;
    for (unsigned char c : SALT + password) {
        hash ^= c;
        hash *= 1099511628211ULL;
    }
    char text[17];
    std::snprintf(text, sizeof text, "%016llx", hash);
    return text;
}

std::string register_user(std::string email, const std::string& password, const std::string& name) {
    email = normalize_email(email);
    if (!valid_email(email)) {
        throw std::invalid_argument("invalid email");
    }
    if (!valid_password(password)) {
        throw std::invalid_argument("weak password");
    }
    if (users.count(email)) {
        throw std::invalid_argument("email already registered");
    }
    User user;
    user.email = email;
    user.name = strip(name);
    user.password_hash = hash_password(password);
    user.points = 0;
    user.failed_logins = 0;
    user.locked = false;
    users[email] = user;
    return email;
}

User* get_user(const std::string& email) {
    auto found = users.find(normalize_email(email));
    return found == users.end() ? nullptr : &found->second;
}

bool login(const std::string& email, const std::string& password) {
    User* user = get_user(email);
    if (user == nullptr || user->locked) {
        return false;
    }
    if (user->password_hash == hash_password(password)) {
        user->failed_logins = 0;
        return true;
    }
    user->failed_logins += 1;
    if (user->failed_logins >= MAX_FAILED_LOGINS) {
        user->locked = true;
    }
    return false;
}

void unlock(const std::string& email) {
    User* user = get_user(email);
    user->locked = false;
    user->failed_logins = 0;
}

std::string tier_for_points(int points) {
    std::string tier = TIERS[0].name;
    for (const Tier& candidate : TIERS) {
        if (points >= candidate.minimum) {
            tier = candidate.name;
        }
    }
    return tier;
}

int add_points(const std::string& email, int points) {
    User* user = get_user(email);
    if (points < 0) {
        throw std::invalid_argument("points must not be negative");
    }
    user->points += points;
    tier_cache.erase(user->email);
    return user->points;
}

std::string tier_of(const std::string& email) {
    std::string key = normalize_email(email);
    if (!tier_cache.count(key)) {
        tier_cache[key] = tier_for_points(get_user(key)->points);
    }
    return tier_cache[key];
}

int discount_percent(const std::string& email) {
    return TIER_DISCOUNT_PERCENT.at(tier_of(email));
}

int points_to_next_tier(int points) {
    for (const Tier& tier : TIERS) {
        if (tier.minimum > points) {
            return tier.minimum - points;
        }
    }
    return 0;
}

// issued_at carries its offset; a session lasts SESSION_MINUTES.
DateTime session_expires_at(const DateTime& issued_at) {
    return issued_at.plus_minutes(SESSION_MINUTES);
}

bool session_valid(const DateTime& issued_at, const DateTime& now) {
    return now.is_before(session_expires_at(issued_at));
}

// A moment at any offset becomes the same instant in UTC.
DateTime to_utc(const DateTime& moment) {
    return moment.with_offset_same_instant(0);
}

// A local time without an offset is rejected: nobody can say which instant it means.
DateTime to_utc(const LocalDateTime&) {
    throw std::invalid_argument("naive datetime");
}

std::string display_name(const std::string& email) {
    User* user = get_user(email);
    std::string shown;
    for (std::string part : words(user->name)) {
        for (char& c : part) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        part[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(part[0])));
        shown += (shown.empty() ? "" : " ") + part;
    }
    return shown;
}

std::string mask_email(const std::string& email) {
    std::string normalized = normalize_email(email);
    size_t at = normalized.find('@');
    std::string local = normalized.substr(0, at);
    std::string domain = normalized.substr(at + 1);
    return local[0] + std::string(local.size() - 1, '*') + "@" + domain;
}

std::string initials(const std::string& email) {
    User* user = get_user(email);
    std::string letters;
    for (const std::string& part : words(user->name)) {
        letters += static_cast<char>(std::toupper(static_cast<unsigned char>(part[0])));
    }
    return letters;
}

}  // namespace orbitmart::accounts
