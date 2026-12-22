#!/usr/bin/env python3
"""ship: the team laptop's only link to the game server. One file, Python standard library only.

    ship login --server http://192.168.1.10:8000 --team T07 --pin 1234
    ship doctor            check this laptop before the round
    ship start             fetch the release, commit it unchanged, start fixing
    ship watch             apply signed patches, upload at the buzzer (leave it running)
    ship test              run the visible tests (they are a hint, not the score)
    ship submit            upload your work early
    ship hint | revert FILE | reactor | status

Patches are DATA: unified diffs applied with `git apply --3way`. This tool never runs code the server sends.
"""
import argparse
import hashlib
import hmac
import http.client
import io
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

VERSION = "0.1.0"
BAD_HEADERS = re.compile(r"^(rename |copy |old mode|new mode|new file mode|deleted file mode|similarity |Binary files|GIT binary patch)", re.MULTILINE)
AI_EXTENSIONS = (
    "github.copilot", "github.copilot-chat", "anthropic.claude-code", "continue.continue", "tabnine.tabnine-vscode",
    "codeium.codeium", "amazonwebservices.amazon-q-vscode", "sourcegraph.cody-ai", "saoudrizwan.claude-dev",
    "rooveterinaryinc.roo-cline", "google.geminicodeassist", "visualstudioexptteam.vscodeintellicode",
)


class ShipError(Exception):
    pass


def home_dir():
    return Path(os.environ.get("SHIP_HOME") or (Path.home() / ".ship"))


def work_root():
    return Path(os.environ["SHIP_HOME"]) / "work" if os.environ.get("SHIP_HOME") else Path.home() / "amongus"


# ----------------------------------------------------------------------------------------------- git
def git(args, cwd, stdin=None, check=False):
    command = ["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "-c", "commit.gpgsign=false", *args]
    try:
        done = subprocess.run(command, cwd=str(cwd), input=stdin, capture_output=True)
    except FileNotFoundError:
        raise ShipError("git is not installed. Run `ship doctor`.")
    if check and done.returncode != 0:
        raise ShipError("git %s failed: %s" % (" ".join(args), done.stderr.decode("utf-8", "replace").strip()))
    return done


def patch_paths(diff_text):
    return [line[6:].strip() for line in diff_text.splitlines() if line.startswith("+++ b/")]


def check_patch_shape(diff_text, editable):
    """Refuse anything that is not a plain text edit of an editable file."""
    if BAD_HEADERS.search(diff_text):
        return "not a plain text edit (rename, mode change, binary or new file)"
    paths = patch_paths(diff_text)
    if not paths:
        return "no file header"
    for path in paths:
        if path.startswith("/") or ".." in path.split("/") or "\\" in path:
            return "unsafe path %r" % path
        if path not in editable:
            return "%s is not an editable file" % path
    return None


def verify_patch(patch, config):
    """The patch hash must match, and be in the round allowlist or carry a valid moderator signature."""
    diff = patch["diff"]
    digest = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    if digest != patch["sha256"]:
        return "hash mismatch"
    in_allowlist = digest in set(config.get("allowlist", {}).values())
    message = ("%s|%s|%s|%s" % (patch["id"], digest, patch.get("zone"), patch.get("round"))).encode("utf-8")
    expected = hmac.new(str(config.get("hmac_key", "")).encode("utf-8"), message, hashlib.sha256).hexdigest()
    if not in_allowlist and not hmac.compare_digest(expected, str(patch.get("signature") or "")):
        return "neither on the allowlist nor moderator-signed"
    return None


def refresh_bytecode(workdir, touched=()):
    """Python trusts a .pyc when the source has the same size and the same whole-second mtime. A patch that
    swaps 0.07 for 0.08 does exactly that, so stale bytecode would hide the sabotage. Drop the caches and
    move the touched files' mtime so no compiled copy can match."""
    for folder in ("orbitmart", "tests", "."):
        shutil.rmtree(Path(workdir) / folder / "__pycache__", ignore_errors=True)
    stamp = time.time() + 2
    for name in touched:
        try:
            os.utime(Path(workdir) / name, (stamp, stamp))
        except OSError:
            pass


def snapshot(workdir, editable):
    return {name: (Path(workdir) / name).read_bytes() for name in editable if (Path(workdir) / name).exists()}


def apply_patch(workdir, diff_text, editable):
    """Apply a diff the way the playbook specifies: `git apply --3way`. Returns (status, detail).

    Two traps this handles:
      * `git apply --3way` refuses files with unstaged edits ("does not match index"), so the team's
        work is staged first (staging never changes a file);
      * a merge that conflicts leaves markers in the working tree, so the team's files are put back
        exactly as they were and the patch is saved for a volunteer to apply by hand.
    """
    workdir = Path(workdir)
    problem = check_patch_shape(diff_text, editable)
    if problem:
        return "rejected", problem
    before = snapshot(workdir, editable)
    git(["add", "-u"], workdir)
    done = git(["apply", "--3way", "--whitespace=nowarn", "-"], workdir, stdin=diff_text.encode("utf-8"))
    if done.returncode != 0:
        for name, data in before.items():
            (workdir / name).write_bytes(data)
        git(["reset", "-q"], workdir)
        saved = workdir / ".ship" / "conflicts"
        saved.mkdir(parents=True, exist_ok=True)
        (saved / ("%d.patch" % int(time.time() * 1000))).write_text(diff_text, encoding="utf-8")
        return "conflict", done.stderr.decode("utf-8", "replace").strip()[:300]
    refresh_bytecode(workdir, patch_paths(diff_text))
    return "applied", ""


# ----------------------------------------------------------------------------------------------- client
class Ship:
    def __init__(self, home=None):
        self.home = Path(home) if home else home_dir()
        self.home.mkdir(parents=True, exist_ok=True)
        self.config_path = self.home / "config.json"
        self.config = json.loads(self.config_path.read_text()) if self.config_path.exists() else {}
        self.server_config = {}

    # --- http
    def save(self):
        self.config_path.write_text(json.dumps(self.config, indent=2))

    def call(self, method, path, body=None, raw=None, headers=None, timeout=20):
        if not self.config.get("server"):
            raise ShipError("Not logged in. Run: ship login --server URL --team CODE --pin PIN")
        url = self.config["server"].rstrip("/") + path
        data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        request = urllib.request.Request(url, data=data, method=method)
        if self.config.get("token"):
            request.add_header("Authorization", "Bearer " + self.config["token"])
        if raw is not None:
            request.add_header("Content-Type", "application/zip")
        elif body is not None:
            request.add_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            request.add_header(key, value)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                payload = reply.read()
                kind = reply.headers.get("Content-Type", "")
                return reply.status, (json.loads(payload) if "json" in kind else payload)
        except urllib.error.HTTPError as error:
            try:
                detail = json.loads(error.read()).get("error") or error.reason
            except Exception:
                detail = error.reason
            return error.code, {"error": detail}
        except (urllib.error.URLError, socket.timeout, ConnectionError, http.client.HTTPException, ValueError) as error:  # the last two: a reply cut short
            raise ShipError("Cannot reach the game server: %s" % getattr(error, "reason", error))

    def ok(self, method, path, **kw):
        status, data = self.call(method, path, **kw)
        if status >= 400:
            raise ShipError(data.get("error", "request failed") if isinstance(data, dict) else "request failed")
        return data

    def login(self, server, team, pin):
        self.config = {"server": server.rstrip("/"), **({"root": self.config["root"]} if self.config.get("root") else {})}
        status, data = self.call("POST", "/api/login", {"code": team, "pin": pin})
        if status != 200:
            raise ShipError(data.get("error", "login failed"))
        self.config.update(token=data["token"], team=data["team"]["id"], name=data["team"]["name"])
        self.save()
        return data["team"]

    # --- clock
    def sync_clock(self):
        """Measure this laptop's clock offset from the server (midpoint of the round trip)."""
        best = None
        for _ in range(3):
            sent = time.time()
            reply = self.ok("GET", "/api/time")
            received = time.time()
            rtt = received - sent
            offset = reply["now"] - (sent + rtt / 2)
            if best is None or rtt < best[0]:
                best = (rtt, offset)
        return best[1], best[0]

    # --- rounds
    def refresh(self):
        self.server_config = self.ok("GET", "/api/ship/config")
        return self.server_config

    def status(self):
        return self.ok("GET", "/api/ship/status")

    def workdir(self, number, root=None):
        return Path(root or self.config.get("root") or work_root()) / ("R%d" % number)

    def start(self, root=None):
        """Fetch the current release and commit it byte for byte (patches are diffed against these blobs)."""
        status = self.status()
        if status["status"] != "running":
            raise ShipError("No round is running yet. The next release stays locked until the MC starts the clock.")
        number = status["round"]
        if root:  # remembered, so `ship watch` and the next rounds use the same place
            self.config["root"] = str(Path(root).resolve())
        workdir = self.workdir(number, root)
        run, stamp = status.get("run"), workdir / ".ship" / "run"
        if (workdir / ".git").exists():
            if not run or not stamp.exists() or stamp.read_text(encoding="utf-8") == run:
                self.config["current"] = {"round": number, "dir": str(workdir)}
                self.save()
                return workdir, number, False
            # The round was started again, after a dry run for example: that folder holds the old one's edits and patches.
            try:
                workdir.rename(workdir.with_name("%s-old-%d" % (workdir.name, int(time.time()))))
            except OSError:
                raise ShipError("%s is left from an earlier run of this round and is in use. Close it in your editor; ship will try again." % workdir) from None
        reply_status, data = self.call("GET", "/api/ship/release")
        if reply_status != 200:
            raise ShipError(data.get("error", "release not available"))
        workdir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(workdir)
        git(["init", "-q"], workdir, check=True)
        git(["config", "core.autocrlf", "false"], workdir)
        git(["config", "core.safecrlf", "false"], workdir)
        git(["config", "user.name", self.config.get("team", "team")], workdir)
        git(["config", "user.email", "team@orbit.invalid"], workdir)
        (workdir / ".git" / "info" / "exclude").write_text(".ship/\n__pycache__/\n.pytest_cache/\n", encoding="utf-8")
        git(["add", "-A"], workdir, check=True)
        git(["commit", "-q", "-m", "release R%d" % number], workdir, check=True)
        (workdir / ".ship").mkdir(exist_ok=True)
        if run:
            stamp.write_text(run, encoding="utf-8")
        self.config["current"] = {"round": number, "dir": str(workdir)}
        self.save()
        self.event("start", {"round": number})
        return workdir, number, True

    def event(self, kind, data=None):
        try:
            self.call("POST", "/api/ship/event", {"kind": kind, "data": data}, timeout=5)
        except ShipError:
            pass

    # --- patches
    def watch_once(self, workdir):
        """Fetch pending patches, verify, apply, report. Returns a list of (patch id, status, detail)."""
        editable = self.server_config.get("editable") or self.refresh()["editable"]
        reply = self.ok("GET", "/api/ship/pending")
        results = []
        for patch in reply["patches"]:
            problem = verify_patch(patch, self.server_config)
            if problem:
                status, detail = "rejected", problem
            else:
                status, detail = apply_patch(workdir, patch["diff"], editable)
            self.ok("POST", "/api/ship/applied", body={"event": patch["id"], "status": status, "detail": detail})
            results.append((patch["patch"], status, detail))
        return results

    # --- tests
    def run_tests(self, workdir, report=True):
        status = self.status()
        if status.get("comms_down"):
            raise ShipError("Comms Down: `ship test` is disabled for a few minutes. Talk to your teammates.")
        junit = Path(workdir) / ".ship" / "junit.xml"
        junit.parent.mkdir(exist_ok=True)
        if junit.exists():
            junit.unlink()
        refresh_bytecode(workdir)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--continue-on-collection-errors",
                               "--junitxml", str(junit), "tests"], cwd=str(workdir), capture_output=True, text=True, env=env)
        modules, module_map = {}, self.server_config.get("module_map") or self.refresh()["module_map"]
        passed = failed = 0
        if junit.exists():
            for case in ET.parse(junit).getroot().iter("testcase"):
                node = (case.get("classname") or "").replace(".", "/") + ".py"
                module = module_map.get(node)
                bad = case.find("failure") is not None or case.find("error") is not None
                passed += 0 if bad else 1
                failed += 1 if bad else 0
                if module:
                    stats = modules.setdefault(module, {"passed": 0, "failed": 0})
                    stats["failed" if bad else "passed"] += 1
        if report:
            self.ok("POST", "/api/ship/test-report", body={"modules": modules})
        return {"passed": passed, "failed": failed, "modules": modules, "output": done.stdout[-1500:]}

    # --- submit
    def zip_work(self, workdir):
        editable = self.server_config.get("editable") or self.refresh()["editable"]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in editable:
                path = Path(workdir) / name
                if path.exists():
                    archive.write(path, name)
        return buffer.getvalue()

    def submit(self, workdir, kind="manual"):
        data = self.zip_work(workdir)
        outbox = Path(workdir) / ".ship" / "outbox"
        try:
            self.flush_outbox(workdir)
            status, reply = self.call("POST", "/api/ship/submit?kind=" + kind, raw=data, timeout=60)
        except ShipError:
            outbox.mkdir(parents=True, exist_ok=True)
            (outbox / ("%s-%d.zip" % (kind, int(time.time() * 1000)))).write_bytes(data)
            raise ShipError("The server is unreachable; your work is queued and will upload when the network is back.")
        if status != 200:
            raise ShipError(reply.get("error", "upload refused"))
        return reply

    def flush_outbox(self, workdir):
        outbox = Path(workdir) / ".ship" / "outbox"
        if not outbox.exists():
            return
        for path in sorted(outbox.glob("*.zip")):
            status, _reply = self.call("POST", "/api/ship/submit?kind=" + path.name.split("-")[0], raw=path.read_bytes(), timeout=60)
            if status in (200, 400, 409):
                path.unlink()

    def wait_for_score(self, submission_id, timeout=180):
        end = time.time() + timeout
        while time.time() < end:
            info = self.ok("GET", "/api/ship/submission/%d" % submission_id)
            if info["status"] in ("scored", "error", "late"):
                return info
            time.sleep(1.5)
        return None

    # --- watch loop
    def reload_login(self):
        """After a server failover every laptop runs `ship login` again. A watch that is already running picks up that new sign-in."""
        try:
            fresh = json.loads(self.config_path.read_text())
        except (OSError, ValueError):
            return
        if fresh.get("team") == self.config.get("team"):
            self.config.update({key: fresh[key] for key in ("server", "token") if key in fresh})

    def watch(self, root=None, log=print, once=False, stop=lambda: False):
        self.refresh()
        submitted = set()
        current = run = None
        while not stop():
            try:
                status = self.status()
                if status["status"] != "running":
                    log("[%s] waiting for the MC to start the round (status: %s)" % (time.strftime("%H:%M:%S"), status["status"]))
                else:
                    if (current, run) != (status["round"], status.get("run")):
                        self.refresh()
                        workdir, number, fresh = self.start(root)
                        if current == number:
                            submitted.discard(number)  # the same round, started again
                        current, run = number, status.get("run")
                        log("[R%d] release ready in %s%s" % (number, workdir, " (new)" if fresh else ""))
                    workdir = self.workdir(current, root)
                    if status["team_status"] == "active":
                        for _patch_id, result, detail in self.watch_once(workdir):  # the id would tell a red herring from a sabotage
                            log("[R%d] patch: %s%s" % (current, result.upper(), " - " + detail if detail else ""))
                            if result == "conflict":
                                log("      A volunteer must apply it by hand; the sabotage still counts. Saved in .ship/conflicts/.")
                    hard_stop = status["hard_stop"]
                    if status["rt"] >= hard_stop - 2 and current not in submitted and not status["paused"] and status.get("uploads", True):
                        log("[R%d] hands off: uploading your work" % current)
                        info = self.submit(workdir, "final")
                        submitted.add(current)
                        log("[R%d] submitted (#%s, %s)" % (current, info["id"], info["status"]))
                    self.flush_outbox(workdir)
            except ShipError as error:
                log("[%s] %s" % (time.strftime("%H:%M:%S"), error))
                self.reload_login()
            if once:
                return
            delay = self.server_config.get("poll", 10)
            try:
                status = self.status()
                if status["status"] == "running" and not status["paused"] and status["team_status"] == "active":
                    to_stop = (status["hard_stop"] - status["rt"]) / max(status["scale"], 0.1)
                    if 0 < to_stop < delay:
                        delay = max(0.3, to_stop)
            except ShipError:
                pass
            time.sleep(delay)

    # --- tokens
    def revert(self, workdir, file):
        self.ok("POST", "/api/tools/revert", body={"file": file})
        git(["checkout", "HEAD", "--", file], workdir, check=True)
        refresh_bytecode(workdir, [file])
        return file


# ----------------------------------------------------------------------------------------------- doctor
def doctor(ship=None, strict=False):
    """Checks that must pass on every laptop before the round. Returns a report dict."""
    checks = []

    def add(name, ok, detail, warn=False):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "warn": warn})

    major, minor = sys.version_info[:2]
    add("python", (major, minor) >= (3, 11), "Python %d.%d (3.12 is the event image)" % (major, minor), warn=(major, minor) < (3, 12))
    gitv = shutil.which("git")
    if gitv:
        out = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
        add("git", True, out)
    else:
        add("git", False, "git is not installed: patches cannot be applied")
    try:
        import pytest  # noqa: F401
        add("pytest", True, "pytest %s" % pytest.__version__)
    except ImportError:
        add("pytest", False, "pytest is missing: `pip install --no-index --find-links wheels pytest`")
    free = shutil.disk_usage(Path.home()).free // (1024 * 1024)
    add("disk", free > 300, "%d MB free" % free)
    if ship and ship.config.get("server"):
        try:
            offset, rtt = ship.sync_clock()
            add("server", True, "reachable, round trip %d ms" % (rtt * 1000))
            add("clock", abs(offset) < 1.0, "offset %+.2f s from the server (limit 1 s)" % offset)
            status = ship.status()
            add("login", True, "signed in as %s" % ship.config.get("team"))
            add("round", True, "event status: %s" % status["status"], warn=status["status"] != "running")
        except ShipError as error:
            add("server", False, str(error))
    else:
        add("server", False, "not logged in: run `ship login`")
    external = False
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=1.0).close()
        external = True
    except OSError:
        pass
    add("no internet", not external, "the internet is reachable: it must be off during rounds" if external else "offline, as required", warn=external and not strict)
    code = shutil.which("code")
    if code:
        try:
            listing = subprocess.run([code, "--list-extensions"], capture_output=True, text=True, timeout=15).stdout.lower().split()
            bad = sorted(set(listing) & set(AI_EXTENSIONS))
            add("VS Code profile", not bad, "AI extensions installed: " + ", ".join(bad) if bad else "no AI extensions found")
        except (subprocess.TimeoutExpired, OSError):
            add("VS Code profile", True, "could not list extensions", warn=True)
    else:
        add("VS Code profile", True, "VS Code not found on PATH (skipped)", warn=True)
    ok = all(c["ok"] or c["warn"] for c in checks)
    report = {"ok": ok, "checks": checks, "python": platform.python_version(), "os": platform.platform(), "ship": VERSION}
    if ship and ship.config.get("token"):
        try:
            ship.ok("POST", "/api/ship/doctor", body=report)
        except ShipError:
            pass
    return report


# ----------------------------------------------------------------------------------------------- cli
def current_dir(ship):
    here = Path.cwd()
    if (here / ".git").exists() and (here / "orbitmart").exists():
        return here
    current = ship.config.get("current")
    if current and Path(current["dir"]).exists():
        return Path(current["dir"])
    raise ShipError("Run this inside your release folder, or run `ship start` first.")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ship", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--home", help="where ship keeps its settings (default ~/.ship)")
    sub = parser.add_subparsers(dest="command", required=True)
    login = sub.add_parser("login")
    login.add_argument("--server", required=True)
    login.add_argument("--team", required=True)
    login.add_argument("--pin", required=True)
    sub.add_parser("start").add_argument("--dir")
    watch = sub.add_parser("watch")
    watch.add_argument("--dir")
    watch.add_argument("--once", action="store_true")
    sub.add_parser("test")
    sub.add_parser("submit")
    sub.add_parser("status")
    sub.add_parser("hint")
    sub.add_parser("reactor")
    sub.add_parser("revert").add_argument("file")
    d = sub.add_parser("doctor")
    d.add_argument("--strict", action="store_true", help="fail if the internet is reachable")
    args = parser.parse_args(argv)
    ship = Ship(args.home)
    try:
        if args.command == "login":
            team = ship.login(args.server, args.team, args.pin)
            print("Signed in as %s (%s)." % (team["id"], team["name"]))
        elif args.command == "doctor":
            report = doctor(ship, args.strict)
            for check in report["checks"]:
                mark = "PASS" if check["ok"] and not check["warn"] else ("WARN" if check["ok"] or check["warn"] else "FAIL")
                print("  %-4s  %-16s %s" % (mark, check["name"], check["detail"]))
            print("\nDOCTOR: %s" % ("PASS" if report["ok"] else "FAIL"))
            return 0 if report["ok"] else 1
        elif args.command == "start":
            ship.refresh()
            workdir, number, fresh = ship.start(args.dir)
            print("Round %d release %s in %s\nOpen that folder in VS Code, then leave `ship watch` running." % (number, "unpacked" if fresh else "already", workdir))
        elif args.command == "watch":
            try:
                ship.watch(args.dir, once=args.once)
            except KeyboardInterrupt:
                print("stopped")
        elif args.command == "test":
            ship.refresh()
            result = ship.run_tests(current_dir(ship))
            print(result["output"])
            for module, stats in sorted(result["modules"].items()):
                print("  %-10s %2d passed  %2d failed" % (module, stats["passed"], stats["failed"]))
            return 0 if result["failed"] == 0 else 1
        elif args.command == "submit":
            ship.refresh()
            info = ship.submit(current_dir(ship), "manual")
            print("Uploaded as #%s (%s)." % (info["id"], info["status"]))
        elif args.command == "status":
            print(json.dumps(ship.status(), indent=2))
        elif args.command == "hint":
            reply = ship.ok("POST", "/api/tools/hint")
            print("Hint: look in the %s module. (-%d points)" % (reply["module"], reply["cost"]))
        elif args.command == "reactor":
            ship.refresh()
            reply = ship.ok("POST", "/api/ship/reactor-check", raw=ship.zip_work(current_dir(ship)))
            print("Reactor FIXED!" if reply["fixed"] else "The reactor is still melting down.")
        elif args.command == "revert":
            ship.refresh()
            print("Reverted %s to its round-start version." % ship.revert(current_dir(ship), args.file))
    except ShipError as error:
        print("ship: %s" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
