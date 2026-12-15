/* Runs the Orbit Mart tests: each test in its own child process with a time limit, so an endless loop or a crash only fails
 * that test, and every test starts from a freshly started shop. Part of the test kit: it is not yours to edit.
 *
 *   runner --out FILE [--only id,id] [--repeat 3] [--timeout-ms 3000] [--budget-ms 30000] [--broken billing,reports] */
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "testkit/check.h"

/* ------------------------------------------------------------------ what the shop's code uses (support.h) */
char orbit_error[256];

void orbit_fail(const char* message) {
    if (orbit_error[0] == '\0') snprintf(orbit_error, sizeof orbit_error, "%s", message ? message : "error");
}

char* orbit_text(void) {
    static char buffers[64][ORBIT_TEXT_SIZE];
    static int next;
    char* text = buffers[next];
    next = (next + 1) % 64;
    text[0] = '\0';
    return text;
}

/* ------------------------------------------------------------------ the registry */
typedef struct {
    char file[96];
    char name[96];
    void (*run)(void);
} Test;

static Test tests[512];
static int test_count;
static char broken[512];
static int report_fd = -1;

/* "/work/tests/test_smoke.c" -> "tests/test_smoke" */
static void file_key(const char* path, char* out, size_t size) {
    char clean[256];
    snprintf(clean, sizeof clean, "%s", path);
    for (char* c = clean; *c; c++) {
        if (*c == '\\') *c = '/';
    }
    size_t length = strlen(clean);
    if (length > 2 && strcmp(clean + length - 2, ".c") == 0) clean[length - 2] = '\0';
    char* last = strrchr(clean, '/');
    char* start = clean;
    if (last != NULL) {
        *last = '\0';
        char* before = strrchr(clean, '/');
        *last = '/';
        start = before ? before + 1 : clean;
    }
    snprintf(out, size, "%s", start);
}

void check_register(const char* file, const char* name, void (*run)(void)) {
    if (test_count >= 512) return;
    file_key(file, tests[test_count].file, sizeof tests[test_count].file);
    snprintf(tests[test_count].name, sizeof tests[test_count].name, "%s", name);
    tests[test_count].run = run;
    test_count++;
}

bool module_loads(const char* name) {
    char wanted[128];
    snprintf(wanted, sizeof wanted, ",%s,", name);
    return strstr(broken, wanted) == NULL;
}

static void clean_text(char* text) {
    for (; *text; text++) {
        if (*text == '\t' || *text == '\n' || *text == '\r') *text = ' ';
    }
}

static void report(const char* outcome, const char* message, const char* where) {
    char line[700];
    char text[420];
    snprintf(text, sizeof text, "%s", message);
    clean_text(text);
    int length = snprintf(line, sizeof line, "%s\t%s\t%s\n", outcome, text, where);
    if (report_fd >= 0 && length > 0) {
        ssize_t ignored = write(report_fd, line, (size_t)length < sizeof line ? (size_t)length : sizeof line - 1);
        (void)ignored;
    }
    _exit(0);
}

void check_report_failure(const char* message, const char* file, int line) {
    char key[128], where[160];
    file_key(file, key, sizeof key);
    snprintf(where, sizeof where, "%s.c:%d", key, line);
    report("failed", message, where);
}

/* ------------------------------------------------------------------ running */
static long long now_ms(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return now.tv_sec * 1000LL + now.tv_nsec / 1000000;
}

static const char* signal_text(int sig) {
    switch (sig) {
        case SIGSEGV: return "crashed: segmentation fault (a NULL pointer, a missing function, or reading past the end of an array)";
        case SIGFPE: return "crashed: arithmetic error (division by zero?)";
        case SIGABRT: return "crashed: aborted";
        case SIGKILL: return "killed: it used too much memory or CPU";
        case SIGXCPU: return "killed: it used too much CPU time";
        case SIGBUS: return "crashed: bus error";
        default: return "crashed";
    }
}

typedef struct {
    char outcome[16];
    char message[420];
    char where[160];
    long long ms;
} Result;

static Result run_one(const Test* test, int timeout_ms) {
    Result result;
    memset(&result, 0, sizeof result);
    snprintf(result.outcome, sizeof result.outcome, "failed");
    int channel[2];
    if (pipe(channel) != 0) {
        snprintf(result.message, sizeof result.message, "could not start the test");
        return result;
    }
    long long started = now_ms();
    fflush(NULL);
    pid_t child = fork();
    if (child == 0) {
        setpgid(0, 0);
        close(channel[0]);
        report_fd = channel[1];
        int quiet = open("/dev/null", O_WRONLY);
        if (quiet >= 0) {
            dup2(quiet, STDOUT_FILENO);
            dup2(quiet, STDERR_FILENO);
        }
        struct rlimit memory = {512L * 1024 * 1024, 512L * 1024 * 1024};
        setrlimit(RLIMIT_AS, &memory);
        rlim_t seconds = (rlim_t)(timeout_ms / 1000 + 2);
        struct rlimit cpu = {seconds, seconds};
        setrlimit(RLIMIT_CPU, &cpu);
        struct rlimit files = {1024 * 1024, 1024 * 1024};
        setrlimit(RLIMIT_FSIZE, &files);
        orbit_error[0] = '\0';
        test->run();
        report("passed", "", "");
    }
    if (child < 0) {
        close(channel[0]);
        close(channel[1]);
        snprintf(result.message, sizeof result.message, "could not start the test");
        return result;
    }
    setpgid(child, child);
    close(channel[1]);
    char received[1024];
    size_t got_total = 0;
    bool timed_out = false;
    for (;;) {
        long long left = timeout_ms - (now_ms() - started);
        if (left <= 0) { timed_out = true; break; }
        struct pollfd wait_for = {channel[0], POLLIN, 0};
        int ready = poll(&wait_for, 1, (int)left);
        if (ready == 0) { timed_out = true; break; }
        if (ready < 0) continue;
        ssize_t got = read(channel[0], received + got_total, sizeof received - 1 - got_total);
        if (got <= 0) break;
        got_total += (size_t)got;
        if (got_total >= sizeof received - 1) break;
    }
    received[got_total] = '\0';
    close(channel[0]);
    if (timed_out) {
        kill(-child, SIGKILL);
        kill(child, SIGKILL);
    }
    int status = 0;
    waitpid(child, &status, 0);
    result.ms = now_ms() - started;
    if (timed_out) {
        snprintf(result.message, sizeof result.message, "timed out after %d s (an endless loop?)", timeout_ms / 1000);
        return result;
    }
    char* end = strchr(received, '\n');
    char* first = strchr(received, '\t');
    char* second = first ? strchr(first + 1, '\t') : NULL;
    if (end && first && second && second < end) {
        *first = *second = *end = '\0';
        if (strcmp(received, "passed") == 0 || strcmp(received, "failed") == 0) {
            snprintf(result.outcome, sizeof result.outcome, "%s", received);
            snprintf(result.message, sizeof result.message, "%s", first + 1);
            snprintf(result.where, sizeof result.where, "%s", second + 1);
            return result;
        }
    }
    if (WIFSIGNALED(status)) snprintf(result.message, sizeof result.message, "%s", signal_text(WTERMSIG(status)));
    else snprintf(result.message, sizeof result.message, "the test ended without a result (did the code call exit?)");
    return result;
}

static void json_string(FILE* out, const char* text) {
    fputc('"', out);
    for (const unsigned char* c = (const unsigned char*)text; *c; c++) {
        if (*c == '"' || *c == '\\') fprintf(out, "\\%c", *c);
        else if (*c < 0x20) fprintf(out, "\\u%04x", *c);
        else fputc(*c, out);
    }
    fputc('"', out);
}

static int by_id(const void* a, const void* b) {
    const Test* x = a;
    const Test* y = b;
    int file = strcmp(x->file, y->file);
    return file ? file : strcmp(x->name, y->name);
}

static bool listed(const char* list, const char* item) {
    char wanted[300];
    snprintf(wanted, sizeof wanted, ",%s,", item);
    return strstr(list, wanted) != NULL;
}

int main(int argc, char** argv) {
    const char* out_path = NULL;
    static char only[65536] = "";
    int repeat = 1, timeout_ms = 3000;
    long long budget_ms = 60000;
    for (int i = 1; i + 1 < argc; i += 2) {
        if (strcmp(argv[i], "--out") == 0) out_path = argv[i + 1];
        else if (strcmp(argv[i], "--only") == 0) snprintf(only, sizeof only, ",%s,", argv[i + 1]);
        else if (strcmp(argv[i], "--repeat") == 0) repeat = atoi(argv[i + 1]) > 0 ? atoi(argv[i + 1]) : 1;
        else if (strcmp(argv[i], "--timeout-ms") == 0) timeout_ms = atoi(argv[i + 1]) > 100 ? atoi(argv[i + 1]) : 100;
        else if (strcmp(argv[i], "--budget-ms") == 0) budget_ms = atoll(argv[i + 1]);
        else if (strcmp(argv[i], "--broken") == 0) snprintf(broken, sizeof broken, ",%s,", argv[i + 1]);
    }
    signal(SIGPIPE, SIG_IGN);
    long long deadline = now_ms() + budget_ms;
    qsort(tests, (size_t)test_count, sizeof tests[0], by_id);
    FILE* out = out_path ? fopen(out_path, "w") : stdout;
    if (out == NULL) return 2;
    for (int round = 0; round < repeat; round++) {
        for (int i = 0; i < test_count; i++) {
            char id[200];
            snprintf(id, sizeof id, "%s::%s", tests[i].file, tests[i].name);
            if (only[0] && !listed(only, id) && !listed(only, tests[i].file)) continue;
            Result result;
            if (now_ms() < deadline) {
                result = run_one(&tests[i], timeout_ms);
            } else {
                memset(&result, 0, sizeof result);
                snprintf(result.outcome, sizeof result.outcome, "failed");
                snprintf(result.message, sizeof result.message, "not run: the time limit for the whole run was used up");
            }
            fputs("{\"id\": ", out);
            json_string(out, id);
            fputs(", \"outcome\": ", out);
            json_string(out, result.outcome);
            fputs(", \"message\": ", out);
            json_string(out, result.message);
            fputs(", \"where\": ", out);
            json_string(out, result.where);
            fprintf(out, ", \"ms\": %lld, \"round\": %d}\n", result.ms, round);
            fflush(out);
        }
    }
    if (out != stdout) fclose(out);
    return 0;
}
