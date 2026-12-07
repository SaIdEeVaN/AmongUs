"""Accounts: registration, login, loyalty tiers and sessions."""
import hashlib
import re
from datetime import timedelta, timezone

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
MIN_PASSWORD_LENGTH = 8
MAX_FAILED_LOGINS = 3
SESSION_MINUTES = 30
SALT = "orbit-mart"

# (minimum lifetime points, tier name), lowest first
TIERS = [(0, "bronze"), (500, "silver"), (2000, "gold")]
TIER_DISCOUNT_PERCENT = {"bronze": 0, "silver": 5, "gold": 10}

_users = {}
_tier_cache = {}


def reset():
    _users.clear()
    _tier_cache.clear()


def normalize_email(email):
    return email.strip().lower()


def valid_email(email):
    return bool(EMAIL_PATTERN.match(email or ""))


def valid_password(password):
    return len(password) >= MIN_PASSWORD_LENGTH and any(ch.isdigit() for ch in password)


def hash_password(password):
    return hashlib.sha256((SALT + password).encode("utf-8")).hexdigest()


def register(email, password, name):
    email = normalize_email(email)
    if not valid_email(email):
        raise ValueError("invalid email")
    if not valid_password(password):
        raise ValueError("weak password")
    if email in _users:
        raise ValueError("email already registered")
    _users[email] = {
        "email": email,
        "name": name.strip(),
        "password_hash": hash_password(password),
        "points": 0,
        "failed_logins": 0,
        "locked": False,
    }
    return email


def get_user(email):
    return _users.get(normalize_email(email))


def login(email, password):
    user = get_user(email)
    if user is None or user["locked"]:
        return False
    if user["password_hash"] == hash_password(password):
        user["failed_logins"] = 0
        return True
    user["failed_logins"] += 1
    if user["failed_logins"] >= MAX_FAILED_LOGINS:
        user["locked"] = True
    return False


def unlock(email):
    user = get_user(email)
    user["locked"] = False
    user["failed_logins"] = 0


def tier_for_points(points):
    tier = TIERS[0][1]
    for minimum, name in TIERS:
        if points >= minimum:
            tier = name
    return tier


def add_points(email, points):
    user = get_user(email)
    if points < 0:
        raise ValueError("points must not be negative")
    user["points"] += points
    _tier_cache.pop(user["email"], None)
    return user["points"]


def tier_of(email):
    key = normalize_email(email)
    if key not in _tier_cache:
        _tier_cache[key] = tier_for_points(get_user(key)["points"])
    return _tier_cache[key]


def discount_percent(email):
    return TIER_DISCOUNT_PERCENT[tier_of(email)]


def points_to_next_tier(points):
    for minimum, _name in TIERS:
        if minimum > points:
            return minimum - points
    return 0


def session_expires_at(issued_at):
    """issued_at is an aware datetime; a session lasts SESSION_MINUTES."""
    return issued_at + timedelta(minutes=SESSION_MINUTES)


def session_valid(issued_at, now):
    return now < session_expires_at(issued_at)


def to_utc(moment):
    """Aware datetime in any offset -> the same instant in UTC. Naive values are rejected."""
    if moment.tzinfo is None:
        raise ValueError("naive datetime")
    return moment.astimezone(timezone.utc)


def display_name(email):
    user = get_user(email)
    return " ".join(part.capitalize() for part in user["name"].split())


def mask_email(email):
    local, _, domain = normalize_email(email).partition("@")
    return local[0] + "*" * (len(local) - 1) + "@" + domain


def initials(email):
    user = get_user(email)
    return "".join(part[0].upper() for part in user["name"].split())
