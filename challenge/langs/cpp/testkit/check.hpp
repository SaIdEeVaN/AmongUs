// Assertions and the test registry for the Orbit Mart tests. Part of the test kit: it is not yours to edit.
//
//   TEST(test_line_total) {
//       assert_equal(3600, billing::line_total(1200, 3));
//   }
#pragma once

#include <cmath>
#include <functional>
#include <map>
#include <optional>
#include <source_location>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "testkit/calendar.hpp"

namespace check {

using calendar::at;
using calendar::date;
using calendar::local;
using calendar::offset;
using calendar::utc;

struct Failure {
    std::string message;
    std::string where;
};

struct Test {
    std::string file;  // "tests/test_smoke"
    std::string name;  // "test_all_modules_import"
    void (*run)();
};

inline std::vector<Test>& registry() {
    static std::vector<Test> tests;
    return tests;
}

// "/work/tests/test_smoke.cpp" -> "tests/test_smoke"
inline std::string file_key(const std::string& path) {
    std::string clean = path;
    for (char& c : clean) {
        if (c == '\\') c = '/';
    }
    if (clean.size() > 4 && clean.compare(clean.size() - 4, 4, ".cpp") == 0) clean.resize(clean.size() - 4);
    auto last = clean.rfind('/');
    if (last == std::string::npos) return clean;
    auto before = clean.rfind('/', last - 1);
    return before == std::string::npos ? clean : clean.substr(before + 1);
}

inline std::string where(const std::source_location& loc) {
    return file_key(loc.file_name()) + ".cpp:" + std::to_string(loc.line());
}

struct Registrar {
    Registrar(const char* file, const char* name, void (*run)()) { registry().push_back(Test{file_key(file), name, run}); }
};

// The modules that compiled, filled in by the runner from the judge.
inline std::vector<std::string>& broken_modules() {
    static std::vector<std::string> names;
    return names;
}

inline bool module_loads(const std::string& name) {
    for (const auto& broken : broken_modules()) {
        if (broken == name) return false;
    }
    return true;
}

// ------------------------------------------------------------------ showing values in a failure message
template <typename T, typename = void>
struct printable : std::false_type {};
template <typename T>
struct printable<T, std::void_t<decltype(std::declval<std::ostream&>() << std::declval<const T&>())>> : std::true_type {};

template <typename T>
std::string show(const T& value);

inline std::string show_text(const std::string& text) { return "\"" + text + "\""; }

template <typename T>
std::string show(const T& value) {
    if constexpr (std::is_same_v<T, std::string>) {
        return show_text(value);
    } else if constexpr (std::is_same_v<std::decay_t<T>, const char*> || std::is_same_v<std::decay_t<T>, char*>) {
        return show_text(value);
    } else if constexpr (std::is_array_v<T>) {
        return show_text(std::string(value));
    } else if constexpr (std::is_same_v<T, bool>) {
        return value ? "true" : "false";
    } else if constexpr (std::is_same_v<T, std::nullopt_t>) {
        return "nothing";
    } else if constexpr (requires { value.has_value(); *value; }) {
        return value.has_value() ? show(*value) : "nothing";
    } else if constexpr (requires { value.first; value.second; }) {
        return show(value.first) + ": " + show(value.second);
    } else if constexpr (requires { value.to_string(); }) {
        return value.to_string();
    } else if constexpr (std::is_arithmetic_v<T>) {
        std::ostringstream out;
        out << value;
        return out.str();
    } else if constexpr (requires { value.begin(); value.end(); }) {
        std::string text = "[";
        bool first = true;
        for (const auto& item : value) {
            text += (first ? "" : ", ") + show(item);
            first = false;
        }
        return text + "]";
    } else if constexpr (printable<T>::value) {
        std::ostringstream out;
        out << value;
        return out.str();
    } else {
        return "(a value)";
    }
}

[[noreturn]] inline void fail(const std::string& message, const std::source_location& loc = std::source_location::current()) {
    throw Failure{message, where(loc)};
}

inline void assert_true(bool value, const std::source_location& loc = std::source_location::current()) {
    if (!value) fail("expected true but was false", loc);
}

inline void assert_true(bool value, const std::string& message, const std::source_location& loc = std::source_location::current()) {
    if (!value) fail(message, loc);
}

inline void assert_false(bool value, const std::source_location& loc = std::source_location::current()) {
    if (value) fail("expected false but was true", loc);
}

template <typename E, typename A>
bool same(const E& expected, const A& actual) {
    if constexpr (std::is_arithmetic_v<E> && std::is_arithmetic_v<A>) {
        if constexpr (std::is_floating_point_v<E> || std::is_floating_point_v<A>) {
            return static_cast<double>(expected) == static_cast<double>(actual);
        } else {
            return static_cast<long long>(expected) == static_cast<long long>(actual);
        }
    } else if constexpr ((std::is_same_v<std::decay_t<E>, const char*> || std::is_array_v<E>) && std::is_same_v<A, std::string>) {
        return std::string(expected) == actual;
    } else {
        return expected == actual;
    }
}

template <typename E, typename A>
void assert_equal(const E& expected, const A& actual, const std::source_location& loc = std::source_location::current()) {
    if (!same(expected, actual)) fail("expected " + show(expected) + " but was " + show(actual), loc);
}

// assert_equal({34, 33, 33}, billing::split_payment(100, 3))
template <typename T, typename A>
void assert_equal(std::initializer_list<T> expected, const A& actual, const std::source_location& loc = std::source_location::current()) {
    std::vector<T> wanted(expected);
    bool ok = wanted.size() == static_cast<size_t>(std::distance(actual.begin(), actual.end()));
    size_t index = 0;
    for (auto it = actual.begin(); ok && it != actual.end(); ++it, ++index) ok = same(wanted[index], *it);
    if (!ok) fail("expected " + show(wanted) + " but was " + show(actual), loc);
}

template <typename T>
void assert_nothing(const std::optional<T>& actual, const std::source_location& loc = std::source_location::current()) {
    if (actual.has_value()) fail("expected nothing but was " + show(*actual), loc);
}

inline std::string error_name(const std::exception& error) {
    if (dynamic_cast<const std::invalid_argument*>(&error)) return "std::invalid_argument";
    if (dynamic_cast<const std::out_of_range*>(&error)) return "std::out_of_range";
    if (dynamic_cast<const std::domain_error*>(&error)) return "std::domain_error";
    if (dynamic_cast<const std::logic_error*>(&error)) return "std::logic_error";
    if (dynamic_cast<const std::runtime_error*>(&error)) return "std::runtime_error";
    return "std::exception";
}

// assert_throws<std::invalid_argument>([&] { accounts::add_points(email, -5); });
template <typename E>
void assert_throws(const std::function<void()>& action, const std::source_location& loc = std::source_location::current()) {
    try {
        action();
    } catch (const E&) {
        return;
    } catch (const Failure&) {
        throw;
    } catch (const std::exception& error) {
        fail("expected an exception of the right kind but got " + error_name(error) + ": " + error.what(), loc);
    } catch (...) {
        fail("expected an exception of the right kind but got something else", loc);
    }
    fail("expected an exception but nothing was thrown", loc);
}

// The keys of a map, in its order.
template <typename M>
std::vector<typename M::key_type> keys(const M& map) {
    std::vector<typename M::key_type> found;
    for (const auto& entry : map) found.push_back(entry.first);
    return found;
}

template <typename C, typename T>
bool contains(const C& items, const T& wanted) {
    for (const auto& item : items) {
        if (item == wanted) return true;
    }
    return false;
}

// cart("ORB-001", 2, "ORB-003", 1): sku and quantity pairs, in the order you wrote them.
using Cart = std::vector<std::pair<std::string, int>>;
inline void add_lines(Cart&) {}
template <typename... Rest>
void add_lines(Cart& lines, const char* sku, int quantity, Rest... rest) {
    lines.emplace_back(sku, quantity);
    add_lines(lines, rest...);
}
template <typename... Pairs>
Cart cart(Pairs... pairs) {
    Cart lines;
    add_lines(lines, pairs...);
    return lines;
}

}  // namespace check

using namespace check;

#define TEST(name)                                                              \
    static void name();                                                         \
    static ::check::Registrar name##_registered(__FILE__, #name, &name);        \
    static void name()
