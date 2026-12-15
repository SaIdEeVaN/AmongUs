// Accounts: registration, login, loyalty tiers and sessions.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "testkit/calendar.hpp"

namespace orbitmart::accounts {

using calendar::DateTime;
using calendar::LocalDateTime;

// A loyalty tier and the lifetime points it starts at.
struct Tier {
    int minimum;
    std::string name;
};

struct User {
    std::string email;
    std::string name;
    std::string password_hash;
    int points = 0;
    int failed_logins = 0;
    bool locked = false;
};

extern const int MIN_PASSWORD_LENGTH;
extern const int MAX_FAILED_LOGINS;
extern const int SESSION_MINUTES;
extern const std::string SALT;
extern const std::vector<Tier> TIERS;  // lowest first
extern const std::map<std::string, int> TIER_DISCOUNT_PERCENT;

std::string normalize_email(const std::string& email);
bool valid_email(const std::string& email);
bool valid_password(const std::string& password);
std::string hash_password(const std::string& password);
std::string register_user(std::string email, const std::string& password, const std::string& name);
User* get_user(const std::string& email);  // nullptr when there is no such user
bool login(const std::string& email, const std::string& password);
void unlock(const std::string& email);
std::string tier_for_points(int points);
int add_points(const std::string& email, int points);
std::string tier_of(const std::string& email);
int discount_percent(const std::string& email);
int points_to_next_tier(int points);
DateTime session_expires_at(const DateTime& issued_at);
bool session_valid(const DateTime& issued_at, const DateTime& now);
DateTime to_utc(const DateTime& moment);
DateTime to_utc(const LocalDateTime& moment);
std::string display_name(const std::string& email);
std::string mask_email(const std::string& email);
std::string initials(const std::string& email);

}  // namespace orbitmart::accounts
