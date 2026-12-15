package testkit;

import java.io.File;
import java.io.IOException;
import java.io.StringWriter;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Stream;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

/**
 * Compiles a team's Orbit Mart and runs the tests, the way pytest does for the Python version.
 *
 * Modules compile one by one in dependency order, so a module that does not compile only takes down the modules that use it
 * (as a Python module that will not import does). Each test runs in its own thread with a time limit, after every module's
 * reset(). The result is JSON: one row per test, the compiler's errors and a lint count. This is the test kit: not yours to edit.
 *
 *   java -cp KIT testkit.Judge --root DIR --modules orbitmart/Accounts.java,... --tests tests,hidden [--only id,id]
 *        [--repeat 3] [--timeout-ms 3000] [--budget-ms 30000] --out FILE
 */
public final class Judge {
    private static final String[] RESET = {"orbitmart.Accounts", "orbitmart.Inventory", "orbitmart.Billing"};

    private final Path root;
    private final Path work;
    private final List<Map<String, Object>> compileErrors = new ArrayList<>();
    private int lint;

    private Judge(Path root, Path work) {
        this.root = root;
        this.work = work;
    }

    public static void main(String[] argv) throws Exception {
        Map<String, String> args = new LinkedHashMap<>();
        for (int index = 0; index + 1 < argv.length; index += 2) {
            args.put(argv[index].replaceFirst("^--", ""), argv[index + 1]);
        }
        long started = System.nanoTime();
        Path root = Paths.get(args.getOrDefault("root", ".")).toAbsolutePath();
        Path work = Files.createTempDirectory("judge-");
        Judge judge = new Judge(root, work);
        List<String> modules = split(args.get("modules"));
        Set<String> only = args.containsKey("only") ? new LinkedHashSet<>(split(args.get("only"))) : null;
        int repeat = Integer.parseInt(args.getOrDefault("repeat", "1"));
        long timeoutMs = Long.parseLong(args.getOrDefault("timeout-ms", "3000"));
        long budgetMs = Long.parseLong(args.getOrDefault("budget-ms", "30000"));
        Map<String, Object> out = judge.run(modules, split(args.get("tests")), only, repeat, timeoutMs, budgetMs);
        out.put("seconds", Math.round((System.nanoTime() - started) / 1e7) / 100.0);
        String json = Json.write(out);
        if (args.containsKey("out")) {
            Files.writeString(Paths.get(args.get("out")), json, StandardCharsets.UTF_8);
        } else {
            System.out.println(json);
        }
        System.out.flush();
        Runtime.getRuntime().halt(0); // threads stuck in a team's endless loop must not keep the process alive
    }

    private static List<String> split(String value) {
        List<String> parts = new ArrayList<>();
        if (value == null) {
            return parts;
        }
        for (String part : value.split(",")) {
            if (!part.isBlank()) {
                parts.add(part.strip());
            }
        }
        return parts;
    }

    // ------------------------------------------------------------------------------------------------ compiling
    private boolean compile(List<Path> sources, Path out, List<Path> classpath, boolean lintThese) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("this Java has no compiler: install a JDK, not only a JRE");
        }
        Files.createDirectories(out);
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        Path empty = work.resolve("empty");
        Files.createDirectories(empty);
        StringBuilder cp = new StringBuilder(System.getProperty("java.class.path"));
        for (Path entry : classpath) {
            cp.append(File.pathSeparator).append(entry);
        }
        List<String> options = new ArrayList<>(List.of("-d", out.toString(), "-classpath", cp.toString(), "-sourcepath", empty.toString(),
                "-encoding", "UTF-8", "-proc:none", "-implicit:none", "-nowarn", "-Xmaxerrs", "20"));
        if (lintThese) {
            options.remove("-nowarn");
            options.add("-Xlint:all");
        }
        try (StandardJavaFileManager files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            Iterable<? extends JavaFileObject> units = files.getJavaFileObjectsFromPaths(sources);
            StringWriter noise = new StringWriter();
            boolean ok = compiler.getTask(noise, files, diagnostics, options, null, units).call();
            for (Diagnostic<? extends JavaFileObject> d : diagnostics.getDiagnostics()) {
                String file = d.getSource() == null ? "" : relative(Paths.get(d.getSource().toUri()));
                if (d.getKind() == Diagnostic.Kind.ERROR) {
                    Map<String, Object> error = new LinkedHashMap<>();
                    error.put("file", file);
                    error.put("line", d.getLineNumber());
                    error.put("message", d.getMessage(Locale.ROOT).lines().findFirst().orElse("does not compile"));
                    compileErrors.add(error);
                } else if (lintThese && (d.getKind() == Diagnostic.Kind.WARNING || d.getKind() == Diagnostic.Kind.MANDATORY_WARNING)) {
                    lint += 1;
                }
            }
            return ok;
        }
    }

    private String relative(Path path) {
        try {
            return root.relativize(path.toAbsolutePath()).toString().replace('\\', '/');
        } catch (IllegalArgumentException error) {
            return path.getFileName().toString();
        }
    }

    /** Every class a team's file produced must live in package orbitmart, and the file's own class must be there. */
    private String foreignClass(Path out, String module) throws IOException {
        String expected = "orbitmart/" + Paths.get(module).getFileName().toString().replace(".java", ".class");
        if (!Files.exists(out.resolve(expected))) {
            return module + " must declare public class " + expected.substring(10, expected.length() - 6) + " in package orbitmart";
        }
        try (Stream<Path> walk = Files.walk(out)) {
            for (Path file : (Iterable<Path>) walk::iterator) {
                if (file.toString().endsWith(".class")) {
                    String name = out.relativize(file).toString().replace('\\', '/');
                    if (!name.startsWith("orbitmart/") || name.indexOf('/', 10) >= 0) {
                        return module + " may only declare classes in package orbitmart";
                    }
                }
            }
        }
        return null;
    }

    private void moduleError(String module, String message) {
        Map<String, Object> error = new LinkedHashMap<>();
        error.put("file", module);
        error.put("line", 1);
        error.put("message", message);
        compileErrors.add(error);
        lint += 1;
    }

    /** Returns the class directories of the modules that compiled. */
    private List<Path> compileModules(List<String> modules, Map<String, Object> status) throws IOException {
        List<Path> sources = new ArrayList<>();
        for (String module : modules) {
            sources.add(root.resolve(module));
        }
        Path together = work.resolve("modules");
        int before = compileErrors.size();
        if (compile(sources, together, List.of(), true)) {
            String foreign = null;
            for (String module : modules) {
                foreign = foreign == null ? foreignClass(together, module) : foreign;
            }
            if (foreign == null) {
                modules.forEach(module -> status.put(module, true));
                return List.of(together);
            }
        }
        // something is wrong: build them one at a time, so only the broken module and the ones that need it go missing
        compileErrors.subList(before, compileErrors.size()).clear();
        lint = 0;
        List<Path> good = new ArrayList<>();
        for (String module : modules) {
            Path out = work.resolve("module-" + good.size() + "-" + Paths.get(module).getFileName());
            boolean ok = Files.exists(root.resolve(module)) && compile(List.of(root.resolve(module)), out, good, true);
            if (!Files.exists(root.resolve(module))) {
                moduleError(module, "the file is missing");
            } else if (!ok) {
                lint += 1;
            } else {
                String foreign = foreignClass(out, module);
                if (foreign != null) {
                    moduleError(module, foreign);
                    ok = false;
                }
            }
            status.put(module, ok);
            if (ok) {
                good.add(out);
            }
        }
        return good;
    }

    // ------------------------------------------------------------------------------------------------ running
    private Map<String, Object> run(List<String> modules, List<String> testDirs, Set<String> only, int repeat, long timeoutMs, long budgetMs)
            throws Exception {
        long deadline = System.currentTimeMillis() + budgetMs;
        Map<String, Object> status = new LinkedHashMap<>();
        List<Path> moduleDirs = compileModules(modules, status);

        // which test files, and which classes they hold
        List<Path> testFiles = new ArrayList<>();
        for (String dir : testDirs) {
            Path folder = root.resolve(dir);
            if (Files.isRegularFile(folder)) {
                testFiles.add(folder);
            } else if (Files.isDirectory(folder)) {
                try (Stream<Path> list = Files.list(folder)) {
                    list.filter(p -> p.getFileName().toString().matches("Test\\w*\\.java")).sorted().forEach(testFiles::add);
                }
            }
        }
        if (only != null) {
            Set<String> wanted = new LinkedHashSet<>();
            for (String id : only) {
                wanted.add(id.split("::")[0]);
            }
            testFiles.removeIf(file -> !wanted.contains(testKey(file)));
        }

        List<Map<String, Object>> rows = new ArrayList<>();
        Map<String, Integer> votes = new LinkedHashMap<>();
        Path testsOut = work.resolve("tests");
        List<Path> compiledTests = new ArrayList<>();
        int before = compileErrors.size();
        if (!testFiles.isEmpty() && compile(testFiles, testsOut, moduleDirs, false)) {
            compiledTests.addAll(testFiles);
        } else if (!testFiles.isEmpty()) {
            compileErrors.subList(before, compileErrors.size()).clear();
            for (Path file : testFiles) {
                int mark = compileErrors.size();
                if (compile(List.of(file), testsOut, moduleDirs, false)) {
                    compiledTests.add(file);
                } else {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("id", testKey(file));
                    row.put("outcome", "collect-error");
                    String why = "the test file does not compile";
                    String where = "";
                    if (compileErrors.size() > mark) {
                        Map<String, Object> first = compileErrors.get(mark);
                        why = String.valueOf(first.get("message"));
                        where = first.get("file") + ":" + first.get("line");
                    }
                    List<String> broken = new ArrayList<>();
                    status.forEach((module, ok) -> { if (!(Boolean) ok) broken.add(Paths.get(module).getFileName().toString()); });
                    if (!broken.isEmpty()) {
                        why = String.join(", ", broken) + " does not compile, so this test cannot run";
                        where = "";
                        for (Map<String, Object> error : compileErrors) {
                            if (String.valueOf(error.get("file")).startsWith("orbitmart/")) {
                                why = error.get("file") + ": " + error.get("message");
                                where = error.get("file") + ":" + error.get("line");
                                break;
                            }
                        }
                    }
                    row.put("message", why);
                    row.put("where", where);
                    row.put("ms", 0);
                    rows.add(row);
                    compileErrors.subList(mark, compileErrors.size()).clear();
                }
            }
        }

        List<Path> classpath = new ArrayList<>(moduleDirs);
        classpath.add(testsOut);
        List<String> ids = listTests(classpath, compiledTests, only);
        for (int round = 0; round < repeat; round++) {
            Map<String, Map<String, Object>> done = runInWorkers(classpath, ids, timeoutMs, deadline);
            for (String id : ids) {
                Map<String, Object> row = done.get(id);
                if (row == null) {
                    row = new LinkedHashMap<>();
                    row.put("id", id);
                    row.put("outcome", "failed");
                    row.put("message", "not run: the time limit for the whole run was used up");
                    row.put("where", "");
                    row.put("ms", 0);
                }
                votes.merge(id, "passed".equals(row.get("outcome")) ? 1 : 0, Integer::sum);
                if (round == 0) {
                    rows.add(row);
                }
            }
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("rows", rows);
        out.put("votes", votes);
        out.put("runs", repeat);
        out.put("modules", status);
        out.put("compile", compileErrors);
        out.put("lint", lint);
        return out;
    }

    private String testKey(Path file) {
        String rel = relative(file);
        return rel.substring(0, rel.length() - ".java".length());
    }

    /** Every test id ("tests/TestSmoke::test_all_modules_import"), without running any team code: classes are loaded, not initialised. */
    private List<String> listTests(List<Path> classpath, List<Path> compiledTests, Set<String> only) throws IOException {
        List<String> ids = new ArrayList<>();
        try (URLClassLoader loader = new URLClassLoader(urls(classpath), Judge.class.getClassLoader())) {
            for (Path file : compiledTests) {
                String key = testKey(file);
                Class<?> type;
                try {
                    type = Class.forName(file.getFileName().toString().replace(".java", ""), false, loader);
                } catch (Throwable error) {
                    continue;
                }
                Method[] methods = type.getDeclaredMethods();
                Arrays.sort(methods, (a, b) -> a.getName().compareTo(b.getName()));
                for (Method method : methods) {
                    if (method.getName().startsWith("test_") && method.getParameterCount() == 0 && Modifier.isStatic(method.getModifiers())) {
                        String id = key + "::" + method.getName();
                        if (only == null || only.contains(id)) {
                            ids.add(id);
                        }
                    }
                }
            }
        }
        return ids;
    }

    private static URL[] urls(List<Path> classpath) throws IOException {
        URL[] urls = new URL[classpath.size()];
        for (int index = 0; index < urls.length; index++) {
            urls[index] = classpath.get(index).toUri().toURL();
        }
        return urls;
    }

    // ------------------------------------------------------------------------------------------------ running, in a worker JVM
    /**
     * The team's code runs in a separate JVM (a worker), never in this one. A test that does not finish in time cannot be stopped
     * inside Java, so the worker reports it, names the line it is stuck on and ends itself; a fresh worker carries on from the next
     * test. One endless loop therefore costs its own tests' time limit, not the whole run.
     */
    private Map<String, Map<String, Object>> runInWorkers(List<Path> classpath, List<String> ids, long timeoutMs, long deadline) throws IOException {
        Map<String, Map<String, Object>> done = new LinkedHashMap<>();
        int next = 0;
        while (next < ids.size() && System.currentTimeMillis() < deadline) {
            List<String> batch = ids.subList(next, ids.size());
            Path list = work.resolve("batch-" + next + ".txt");
            Files.write(list, batch, StandardCharsets.UTF_8);
            String token = Long.toHexString(Double.doubleToLongBits(Math.random())) + Long.toHexString(System.nanoTime());
            List<String> command = new ArrayList<>();
            command.add(ProcessHandle.current().info().command().orElse("java"));
            for (String option : java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments()) {
                if (option.startsWith("-X") || option.startsWith("-XX:")) {
                    command.add(option);
                }
            }
            StringBuilder cp = new StringBuilder(System.getProperty("java.class.path"));
            for (Path entry : classpath) {
                cp.append(File.pathSeparator).append(entry);
            }
            command.addAll(List.of("-cp", cp.toString(), "testkit.Judge$Worker", list.toString(), token, String.valueOf(timeoutMs)));
            Process worker = new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.DISCARD).start();
            java.util.concurrent.BlockingQueue<String> lines = new java.util.concurrent.LinkedBlockingQueue<>();
            Thread reader = new Thread(() -> {
                try (java.io.BufferedReader in = new java.io.BufferedReader(new java.io.InputStreamReader(worker.getInputStream(), StandardCharsets.UTF_8))) {
                    for (String line = in.readLine(); line != null; line = in.readLine()) {
                        if (line.startsWith(token)) {
                            lines.add(line.substring(token.length()));
                        }
                    }
                } catch (IOException ignored) {
                    // the worker ended
                }
                lines.add("E");
            });
            reader.setDaemon(true);
            reader.start();
            String current = null;
            boolean ended = false;
            while (!ended) {
                long wait = Math.min(timeoutMs + 5000, Math.max(1, deadline - System.currentTimeMillis()));
                String line;
                try {
                    line = lines.poll(wait, java.util.concurrent.TimeUnit.MILLISECONDS);
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    line = null;
                }
                if (line == null) { // a worker that says nothing at all (or the whole run is out of time)
                    worker.destroyForcibly();
                    if (current != null) {
                        done.put(current, failure(current, System.currentTimeMillis() > deadline
                                ? "not run: the time limit for the whole run was used up" : "the test stopped responding", ""));
                    }
                    break;
                }
                if (line.startsWith("S ")) {
                    current = line.substring(2);
                } else if (line.startsWith("R ") || line.startsWith("T ")) {
                    Map<String, Object> row = Json.readRow(line.substring(2));
                    done.put(String.valueOf(row.get("id")), row);
                    current = null;
                } else if (line.equals("E")) {
                    ended = true;
                    if (current != null && !done.containsKey(current)) {
                        done.put(current, failure(current, "the test crashed the Java process (out of memory?)", ""));
                    }
                }
            }
            try {
                worker.waitFor(2, java.util.concurrent.TimeUnit.SECONDS);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
            worker.destroyForcibly();
            int before = next;
            while (next < ids.size() && done.containsKey(ids.get(next))) {
                next += 1;
            }
            if (next == before) { // nothing moved: give up on the rest rather than loop
                break;
            }
        }
        return done;
    }

    private static Map<String, Object> failure(String id, String message, String where) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("id", id);
        row.put("outcome", "failed");
        row.put("message", message);
        row.put("where", where);
        row.put("ms", 0);
        return row;
    }

    /** The worker JVM: runs the listed tests in order and reports each one on stdout, behind a token the team's code cannot know. */
    public static final class Worker {
        public static void main(String[] args) throws Exception {
            List<String> ids = Files.readAllLines(Paths.get(args[0]), StandardCharsets.UTF_8);
            String token = args[1];
            long timeoutMs = Long.parseLong(args[2]);
            java.io.PrintStream channel = new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, StandardCharsets.UTF_8);
            java.io.PrintStream quiet = new java.io.PrintStream(java.io.OutputStream.nullOutputStream());
            System.setOut(quiet); // whatever a team prints never mixes with the report
            System.setErr(quiet);
            ClassLoader loader = Worker.class.getClassLoader();
            for (String id : ids) {
                String key = id.substring(0, id.indexOf("::"));
                String className = key.substring(key.lastIndexOf('/') + 1);
                channel.println(token + "S " + id);
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("id", id);
                Outcome result;
                Method method;
                try {
                    method = Class.forName(className, false, loader).getDeclaredMethod(id.substring(id.indexOf("::") + 2));
                    result = runOne(loader, method, timeoutMs);
                } catch (Throwable error) {
                    result = new Outcome();
                    result.message = "the test could not be loaded: " + error;
                }
                row.put("outcome", result.outcome);
                row.put("message", result.message);
                row.put("where", result.where);
                row.put("ms", result.ms);
                channel.println(token + (result.timedOut ? "T " : "R ") + Json.write(row));
                if (result.timedOut) {
                    channel.flush();
                    Runtime.getRuntime().halt(3); // the stuck thread cannot be stopped: end this JVM, the judge starts another
                }
            }
            channel.flush();
            Runtime.getRuntime().halt(0);
        }
    }

    private static final class Outcome {
        String outcome = "failed";
        String message = "";
        String where = "";
        long ms;
        boolean timedOut;
    }

    private static Outcome runOne(ClassLoader loader, Method method, long timeoutMs) {
        Outcome outcome = new Outcome();
        Throwable[] thrown = new Throwable[1];
        boolean[] done = new boolean[1];
        Thread worker = new Thread(() -> {
            for (String name : RESET) {
                try {
                    Class.forName(name, true, loader).getMethod("reset").invoke(null);
                } catch (Throwable ignored) {
                    // a module that is missing or broken is reported by the tests that need it
                }
            }
            try {
                method.invoke(null);
            } catch (InvocationTargetException error) {
                thrown[0] = error.getCause();
            } catch (Throwable error) {
                thrown[0] = error;
            }
            done[0] = true;
        }, "test");
        worker.setDaemon(true);
        long start = System.nanoTime();
        worker.start();
        try {
            worker.join(timeoutMs);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
        outcome.ms = (System.nanoTime() - start) / 1_000_000;
        if (worker.isAlive()) {
            outcome.timedOut = true;
            outcome.message = "timed out after " + timeoutMs / 1000.0 + " s: is there an endless loop?";
            outcome.where = where(worker.getStackTrace(), method.getDeclaringClass().getName());
            return outcome;
        }
        if (thrown[0] == null && done[0]) {
            outcome.outcome = "passed";
            return outcome;
        }
        Throwable error = thrown[0];
        while ((error instanceof ExceptionInInitializerError || error instanceof InvocationTargetException) && error.getCause() != null) {
            error = error.getCause();
        }
        if (error instanceof AssertionError) {
            outcome.message = String.valueOf(error.getMessage());
        } else if (error instanceof NoClassDefFoundError) {
            outcome.message = "a class could not be loaded: " + error.getMessage();
        } else if (error instanceof StackOverflowError) {
            outcome.message = "StackOverflowError: does a method call itself forever?";
        } else if (error instanceof OutOfMemoryError) {
            outcome.message = "OutOfMemoryError: is something growing forever?";
        } else {
            outcome.message = error.getClass().getSimpleName() + (error.getMessage() == null ? "" : ": " + error.getMessage());
        }
        outcome.where = where(error.getStackTrace(), method.getDeclaringClass().getName());
        if (outcome.message.length() > 240) {
            outcome.message = outcome.message.substring(0, 239) + "…";
        }
        return outcome;
    }

    /** The first line of Orbit Mart code in the stack, or else the test's own line. */
    private static String where(StackTraceElement[] stack, String testClass) {
        for (StackTraceElement frame : stack) {
            if (frame.getClassName().startsWith("orbitmart.") && frame.getFileName() != null && frame.getLineNumber() > 0) {
                return "orbitmart/" + frame.getFileName() + ":" + frame.getLineNumber();
            }
        }
        for (StackTraceElement frame : stack) {
            if (frame.getClassName().equals(testClass) && frame.getLineNumber() > 0) {
                return frame.getFileName() + ":" + frame.getLineNumber();
            }
        }
        return "";
    }

    // ------------------------------------------------------------------------------------------------ a tiny JSON writer
    static final class Json {
        static String write(Object value) {
            StringBuilder out = new StringBuilder();
            write(out, value);
            return out.toString();
        }

        @SuppressWarnings("unchecked")
        private static void write(StringBuilder out, Object value) {
            if (value == null) {
                out.append("null");
            } else if (value instanceof Map) {
                out.append('{');
                boolean first = true;
                for (Map.Entry<String, Object> entry : ((Map<String, Object>) value).entrySet()) {
                    if (!first) {
                        out.append(',');
                    }
                    first = false;
                    string(out, entry.getKey());
                    out.append(':');
                    write(out, entry.getValue());
                }
                out.append('}');
            } else if (value instanceof List) {
                out.append('[');
                boolean first = true;
                for (Object item : (List<Object>) value) {
                    if (!first) {
                        out.append(',');
                    }
                    first = false;
                    write(out, item);
                }
                out.append(']');
            } else if (value instanceof Number || value instanceof Boolean) {
                out.append(value);
            } else {
                string(out, String.valueOf(value));
            }
        }

        /** Reads back one flat row the worker wrote: string and number values only. */
        static Map<String, Object> readRow(String text) {
            Map<String, Object> row = new LinkedHashMap<>();
            int[] at = {text.indexOf('{') + 1};
            while (at[0] < text.length()) {
                skip(text, at);
                if (text.charAt(at[0]) == '}') {
                    break;
                }
                String key = readString(text, at);
                skip(text, at);
                at[0] += 1; // the colon
                skip(text, at);
                Object value;
                if (text.charAt(at[0]) == '"') {
                    value = readString(text, at);
                } else {
                    int end = at[0];
                    while (end < text.length() && ",}".indexOf(text.charAt(end)) < 0) {
                        end += 1;
                    }
                    String raw = text.substring(at[0], end).strip();
                    value = raw.equals("true") || raw.equals("false") ? (Object) Boolean.valueOf(raw) : (Object) Long.valueOf(raw);
                    at[0] = end;
                }
                row.put(key, value);
                skip(text, at);
                if (at[0] < text.length() && text.charAt(at[0]) == ',') {
                    at[0] += 1;
                }
            }
            return row;
        }

        private static void skip(String text, int[] at) {
            while (at[0] < text.length() && Character.isWhitespace(text.charAt(at[0]))) {
                at[0] += 1;
            }
        }

        private static String readString(String text, int[] at) {
            StringBuilder out = new StringBuilder();
            at[0] += 1; // the opening quote
            while (text.charAt(at[0]) != '"') {
                char c = text.charAt(at[0]);
                if (c == '\\') {
                    char next = text.charAt(at[0] + 1);
                    switch (next) {
                        case 'n' -> out.append('\n');
                        case 'r' -> out.append('\r');
                        case 't' -> out.append('\t');
                        case 'u' -> {
                            out.append((char) Integer.parseInt(text.substring(at[0] + 2, at[0] + 6), 16));
                            at[0] += 4;
                        }
                        default -> out.append(next);
                    }
                    at[0] += 2;
                } else {
                    out.append(c);
                    at[0] += 1;
                }
            }
            at[0] += 1; // the closing quote
            return out.toString();
        }

        private static void string(StringBuilder out, String text) {
            out.append('"');
            for (char c : text.toCharArray()) {
                switch (c) {
                    case '"' -> out.append("\\\"");
                    case '\\' -> out.append("\\\\");
                    case '\n' -> out.append("\\n");
                    case '\r' -> out.append("\\r");
                    case '\t' -> out.append("\\t");
                    default -> {
                        if (c < 0x20) {
                            out.append(String.format("\\u%04x", (int) c));
                        } else {
                            out.append(c);
                        }
                    }
                }
            }
            out.append('"');
        }
    }
}
