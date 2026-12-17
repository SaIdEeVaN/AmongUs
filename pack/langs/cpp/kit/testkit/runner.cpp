// Runs the Orbit Mart tests: each test in its own child process with a time limit, so an endless loop or a crash only fails
// that test, and every test starts from a freshly started shop. Part of the test kit: it is not yours to edit.
//
//   runner --out FILE [--only id,id] [--repeat 3] [--timeout-ms 3000] [--budget-ms 30000] [--broken billing,reports]
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>

#include "testkit/check.hpp"

namespace {

long long now_ms() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}

std::vector<std::string> split(const std::string& text, char by) {
    std::vector<std::string> parts;
    std::string current;
    for (char c : text) {
        if (c == by) {
            if (!current.empty()) parts.push_back(current);
            current.clear();
        } else {
            current += c;
        }
    }
    if (!current.empty()) parts.push_back(current);
    return parts;
}

std::string clean(std::string text) {
    for (char& c : text) {
        if (c == '\t' || c == '\n' || c == '\r') c = ' ';
    }
    if (text.size() > 400) text = text.substr(0, 400) + "...";
    return text;
}

std::string json(const std::string& text) {
    std::string out = "\"";
    for (unsigned char c : text) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char code[8];
                    std::snprintf(code, sizeof code, "\\u%04x", c);
                    out += code;
                } else {
                    out += static_cast<char>(c);
                }
        }
    }
    return out + "\"";
}

std::string signal_text(int sig) {
    switch (sig) {
        case SIGSEGV: return "crashed: segmentation fault (a null pointer, a missing function, or reading past the end of a container)";
        case SIGFPE: return "crashed: arithmetic error (division by zero?)";
        case SIGABRT: return "crashed: aborted (an exception nobody caught, or a failed check in the standard library)";
        case SIGKILL: return "killed: it used too much memory or CPU";
        case SIGXCPU: return "killed: it used too much CPU time";
        case SIGBUS: return "crashed: bus error";
        case SIGILL: return "crashed: illegal instruction";
        default: return "crashed: signal " + std::to_string(sig);
    }
}

// In the child: run one test and write one line "outcome<TAB>message<TAB>where" to the pipe.
[[noreturn]] void run_child(const check::Test& test, int pipe_out, int timeout_ms) {
    setpgid(0, 0);
    int quiet = open("/dev/null", O_WRONLY);
    if (quiet >= 0) {
        dup2(quiet, STDOUT_FILENO);
        dup2(quiet, STDERR_FILENO);
    }
    struct rlimit memory = {512L * 1024 * 1024, 512L * 1024 * 1024};
    setrlimit(RLIMIT_AS, &memory);
    rlim_t seconds = static_cast<rlim_t>(timeout_ms / 1000 + 2);
    struct rlimit cpu = {seconds, seconds};
    setrlimit(RLIMIT_CPU, &cpu);
    struct rlimit files = {1024 * 1024, 1024 * 1024};
    setrlimit(RLIMIT_FSIZE, &files);
    std::string line;
    try {
        test.run();
        line = "passed\t\t";
    } catch (const check::Failure& failure) {
        line = "failed\t" + clean(failure.message) + "\t" + failure.where;
    } catch (const std::exception& error) {
        line = "failed\t" + clean(check::error_name(error) + ": " + error.what()) + "\t";
    } catch (...) {
        line = "failed\tthrew something that is not a std::exception\t";
    }
    line += "\n";
    ssize_t ignored = write(pipe_out, line.data(), line.size());
    (void)ignored;
    _exit(0);
}

struct Result {
    std::string outcome;
    std::string message;
    std::string where;
    long long ms;
};

Result run_one(const check::Test& test, int timeout_ms) {
    int channel[2];
    if (pipe(channel) != 0) return Result{"failed", "could not start the test", "", 0};
    long long started = now_ms();
    fflush(nullptr);
    pid_t child = fork();
    if (child < 0) {
        close(channel[0]);
        close(channel[1]);
        return Result{"failed", "could not start the test", "", 0};
    }
    if (child == 0) {
        close(channel[0]);
        run_child(test, channel[1], timeout_ms);
    }
    setpgid(child, child);
    close(channel[1]);
    std::string received;
    bool timed_out = false;
    char buffer[1024];
    for (;;) {
        long long left = timeout_ms - (now_ms() - started);
        if (left <= 0) {
            timed_out = true;
            break;
        }
        struct pollfd wait_for = {channel[0], POLLIN, 0};
        int ready = poll(&wait_for, 1, static_cast<int>(left));
        if (ready == 0) {
            timed_out = true;
            break;
        }
        if (ready < 0) continue;
        ssize_t got = read(channel[0], buffer, sizeof buffer);
        if (got <= 0) break;
        received.append(buffer, static_cast<size_t>(got));
        if (received.size() > 8192) break;
    }
    close(channel[0]);
    if (timed_out) {
        kill(-child, SIGKILL);
        kill(child, SIGKILL);
    }
    int status = 0;
    waitpid(child, &status, 0);
    long long ms = now_ms() - started;
    if (timed_out) {
        return Result{"failed", "timed out after " + std::to_string(timeout_ms / 1000) + " s (an endless loop?)", "", ms};
    }
    auto end = received.find('\n');
    if (end != std::string::npos) {
        std::vector<std::string> parts;
        std::string line = received.substr(0, end);
        size_t first = line.find('\t');
        size_t second = first == std::string::npos ? std::string::npos : line.find('\t', first + 1);
        if (second != std::string::npos) {
            std::string outcome = line.substr(0, first);
            if (outcome == "passed" || outcome == "failed") {
                return Result{outcome, line.substr(first + 1, second - first - 1), line.substr(second + 1), ms};
            }
        }
    }
    if (WIFSIGNALED(status)) return Result{"failed", signal_text(WTERMSIG(status)), "", ms};
    return Result{"failed", "the test ended without a result (did the code call exit?)", "", ms};
}

}  // namespace

int main(int argc, char** argv) {
    std::string out_path;
    std::set<std::string> only;
    int repeat = 1;
    int timeout_ms = 3000;
    long long budget_ms = 60000;
    for (int index = 1; index + 1 < argc; index += 2) {
        std::string key = argv[index];
        std::string value = argv[index + 1];
        if (key == "--out") out_path = value;
        else if (key == "--only") for (auto& id : split(value, ',')) only.insert(id);
        else if (key == "--repeat") repeat = std::max(1, std::atoi(value.c_str()));
        else if (key == "--timeout-ms") timeout_ms = std::max(100, std::atoi(value.c_str()));
        else if (key == "--budget-ms") budget_ms = std::atoll(value.c_str());
        else if (key == "--broken") check::broken_modules() = split(value, ',');
    }
    signal(SIGPIPE, SIG_IGN);
    long long deadline = now_ms() + budget_ms;
    std::vector<check::Test> tests = check::registry();
    std::stable_sort(tests.begin(), tests.end(), [](const check::Test& a, const check::Test& b) {
        return a.file != b.file ? a.file < b.file : a.name < b.name;
    });
    FILE* out = out_path.empty() ? stdout : std::fopen(out_path.c_str(), "w");
    if (out == nullptr) return 2;
    for (int round = 0; round < repeat; round++) {
        for (const check::Test& test : tests) {
            std::string id = test.file + "::" + test.name;
            if (!only.empty() && !only.count(id) && !only.count(test.file)) continue;
            Result result = now_ms() < deadline ? run_one(test, timeout_ms)
                                                 : Result{"failed", "not run: the time limit for the whole run was used up", "", 0};
            std::fprintf(out, "{\"id\": %s, \"outcome\": %s, \"message\": %s, \"where\": %s, \"ms\": %lld, \"round\": %d}\n",
                         json(id).c_str(), json(result.outcome).c_str(), json(result.message).c_str(), json(result.where).c_str(),
                         result.ms, round);
            std::fflush(out);
        }
    }
    if (out != stdout) std::fclose(out);
    return 0;
}
