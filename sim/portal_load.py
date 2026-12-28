"""Browser-like load: N team portals, the projector and the staff consoles against a live server.

Every client does what the real interface does (portal/src/api.js, useLive): fetch its state, hold a WebSocket open,
refetch 120 to 620 ms after each "version ready" nudge, and poll every few seconds as a fallback. So the load it makes is
the load 70 laptops plus the staff screens make, including the burst of refetches that follows every nudge.

    python -m sim.portal_load --url http://127.0.0.1:8000 --teams 70 --seconds 120
    python -m sim.portal_load --teams 70 --per-team 2 --projectors 3 --ramp 30 --seconds 180   # about 150 people: two members a team

Demo servers hand out PIN 1000+n to team Tnn and the password "demo" to every staff account. For a real event pass
--credentials FILE, a JSON object {"T01": "1234", ...}, and --staff-password. The exit code is 1 when a latency or
error budget is exceeded, so this can gate the pre-flight checklist ("the load script passes").
"""
import argparse
import asyncio
import json
import random
import ssl
import sys
import time
from contextlib import AsyncExitStack

import httpx
import websockets


REUSED_CONNECTION_DIED = (httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError)


class Meter:
    def __init__(self):
        self.latency = {}
        self.errors = {}
        self.messages = 0
        self.live = self.peak_live = 0
        self.reconnects = 0
        self.retried = 0  # a keep-alive connection the server had just closed: a browser retries these silently
        self.refused = 0  # normal refusals of a workspace call in a live round (no round, stale version, locked)
        self.runs = 0  # Run code presses the server answered (compiled languages)
        self.busy = 0  # Run code presses the server turned away as busy

    def ok(self, kind, seconds):
        self.latency.setdefault(kind, []).append(seconds * 1000)

    def fail(self, kind, why):
        self.errors.setdefault(kind, []).append(why)


def percentile(values, q):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))]


class Client:
    """One open interface: a path to fetch, a token, a socket."""

    def __init__(self, kind, path, token, base, meter, poll, until, safety=0.0):
        self.kind, self.path, self.token, self.base, self.meter, self.poll, self.until = kind, path, token, base, meter, poll, until
        self.safety = safety
        self.nudge = asyncio.Event()
        self.socket_open = False

    async def fetch(self, http):
        started = time.perf_counter()
        try:
            headers = {"Authorization": "Bearer " + self.token} if self.token else {}
            try:
                response = await http.get(self.base + self.path, headers=headers)
            except REUSED_CONNECTION_DIED:
                # The poll fired in the instant the server closed an idle keep-alive connection. Depending on timing httpx reports
                # that as "server disconnected" (RemoteProtocolError) or as a reset (ReadError / WriteError). Every browser retries
                # a GET on a fresh connection when that happens, so this tool does too (and says so), instead of calling it a
                # server error. Timeouts and refused connections are NOT in this list: those are what the tool is looking for.
                self.meter.retried += 1
                response = await http.get(self.base + self.path, headers=headers)
            if response.status_code != 200:
                self.meter.fail(self.kind, "HTTP %d" % response.status_code)
            else:
                self.meter.ok(self.kind, time.perf_counter() - started)
        except Exception as error:  # a timeout or reset is exactly what this tool is looking for
            self.meter.fail(self.kind, type(error).__name__)

    async def listen(self):
        ws_url = self.base.replace("http", "ws", 1) + "/ws"
        while time.time() < self.until:
            try:
                async with websockets.connect(ws_url, open_timeout=10, ping_interval=None) as socket:
                    self.socket_open = True
                    self.meter.live += 1
                    self.meter.peak_live = max(self.meter.peak_live, self.meter.live)
                    async for text in socket:
                        self.meter.messages += 1
                        try:
                            if json.loads(text).get("t") == "v":
                                self.nudge.set()
                        except ValueError:
                            pass
                        if time.time() >= self.until:
                            return
            except Exception:
                self.meter.reconnects += 1
            finally:
                if self.socket_open:
                    self.meter.live -= 1
                    self.socket_open = False
            if time.time() < self.until:
                await asyncio.sleep(1.5)

    async def panels(self, http):
        """The inbox, upload and evidence panels beside a team's screen poll on their own."""
        while time.time() < self.until:
            for panel in ("/api/inbox", "/api/uploads", "/api/evidence"):
                try:
                    started = time.perf_counter()
                    response = await http.get(self.base + panel, headers={"Authorization": "Bearer " + self.token})
                    if response.status_code != 200:
                        self.meter.fail("team panels", "HTTP %d" % response.status_code)
                    else:
                        self.meter.ok("team panels", time.perf_counter() - started)
                except REUSED_CONNECTION_DIED:
                    self.meter.retried += 1
                except Exception as error:
                    self.meter.fail("team panels", type(error).__name__)
            await asyncio.sleep(8)

    async def run(self, http):
        side = asyncio.create_task(self.panels(http)) if self.path == "/api/state" else None
        listener = asyncio.create_task(self.listen())
        try:
            await self.fetch(http)
            last = time.time()
            while time.time() < self.until:
                try:
                    await asyncio.wait_for(self.nudge.wait(), timeout=self.poll)
                    await asyncio.sleep(0.12 + random.random() * 0.5)  # the portal waits 120 ms plus up to 500 ms of jitter after a nudge
                except asyncio.TimeoutError:
                    # The portal's fallback poll: every few seconds while the socket is down, only every SAFETY s while it is open.
                    if self.socket_open and self.safety and time.time() - last < self.safety:
                        continue
                self.nudge.clear()
                await self.fetch(http)
                last = time.time()
        finally:
            listener.cancel()
            if side:
                side.cancel()


class Typist:
    """A team that codes in the browser: it opens its workspace when a round runs, fetches the shared kit once, then autosaves a small edit to
    one of its files every few seconds (the portal saves 1.6 s after the last keystroke; people type in bursts) and takes the server's copy
    when a save is refused as stale. Refusals that are normal in a live round (no round running, a stale version, the hard-stop lock) are
    counted apart: they are not server errors."""

    def __init__(self, token, base, meter, until, every, language="python", run_every=0.0):
        self.token, self.base, self.meter, self.until, self.every = token, base, meter, until, every
        self.headers = {"Authorization": "Bearer " + token}
        self.files = {}  # path -> [text, version]
        self.language, self.run_every = language, run_every  # a Java team also presses Run code, which runs on the server
        self.next_run = 0.0

    async def call(self, http, kind, method, path, body=None):
        started = time.perf_counter()
        try:
            response = await http.request(method, self.base + path, headers=self.headers, json=body)
        except Exception as error:
            self.meter.fail(kind, type(error).__name__)
            return None
        if response.status_code in (200, 304):
            self.meter.ok(kind, time.perf_counter() - started)
        elif response.status_code in (409, 423) or (response.status_code == 503 and "/workspace/run" in path):
            self.meter.refused += 1  # a busy Run code says so, and the person presses again: not a server error
        else:
            self.meter.fail(kind, "HTTP %d" % response.status_code)
        return response

    async def open(self, http):
        reply = await self.call(http, "workspace open", "POST", "/api/workspace/open", {"language": self.language})
        if reply is None or reply.status_code != 200:
            return False
        self.files = {f["path"]: [f["content"], f["version"]] for f in reply.json()["files"]}
        await self.call(http, "workspace kit", "GET", "/api/workspace/kit?language=" + self.language)
        self.next_run = time.time() + self.run_every * random.random()
        return True

    async def run_code(self, http):
        reply = await self.call(http, "workspace run (%s)" % self.language, "POST", "/api/workspace/run")
        if reply is not None and reply.status_code == 200:
            self.meter.runs += 1
        elif reply is not None and reply.status_code == 503:
            self.meter.busy += 1

    async def run(self, http):
        opened = False
        count = 0
        while time.time() < self.until:
            await asyncio.sleep(self.every * (0.5 + random.random()))
            if not opened:
                opened = await self.open(http)
                continue
            if self.run_every and time.time() >= self.next_run:
                self.next_run = time.time() + self.run_every * (0.5 + random.random())
                await self.run_code(http)
                continue
            path = random.choice(sorted(self.files))
            text, version = self.files[path]
            count += 1
            edited = text + ("\n# edit %d" if path.endswith(".py") else "\n// edit %d") % count
            reply = await self.call(http, "workspace save", "PUT", "/api/workspace/file", {"path": path, "content": edited, "base_version": version})
            if reply is None:
                continue
            if reply.status_code == 200:
                self.files[path] = [edited, reply.json()["version"]]
            elif reply.status_code == 409 and "current" in reply.json():  # a patch landed, or a new round: take the server's copy
                current = reply.json()["current"]
                self.files[path] = [current["content"], current["version"]]
            elif reply.status_code == 409:
                opened = False  # no workspace for this round yet: open again
            elif reply.status_code == 423:
                opened = False


async def login(http, base, path, body):
    response = await http.post(base + path, json=body)
    response.raise_for_status()
    return response.json()["token"]


async def main_async(args):
    base = args.url.rstrip("/")
    meter = Meter()
    credentials = json.loads(open(args.credentials, encoding="utf-8").read()) if args.credentials else {}
    size = args.teams * args.per_team + args.projectors + 40
    limits = httpx.Limits(max_connections=size, max_keepalive_connections=size)
    async with httpx.AsyncClient(timeout=20, limits=limits) as http, AsyncExitStack() as stack:
        health = (await http.get(base + "/api/health")).json()
        print("server: %s teams, round %s, %s runner" % (health.get("teams"), health.get("round"), health.get("runner")))
        clients = []
        logins = []
        for n in range(1, args.teams + 1):
            code = "T%02d" % n
            pin = credentials.get(code, "%04d" % (1000 + n))
            logins.append((code, login(http, base, "/api/login", {"code": code, "pin": pin})))
        tokens = await asyncio.gather(*[task for _code, task in logins], return_exceptions=True)
        failed = [code for (code, _t), token in zip(logins, tokens) if isinstance(token, Exception)]
        typists = []
        languages = language_cycle(args)
        for index, ((code, _t), token) in enumerate(zip(logins, tokens)):
            if not isinstance(token, Exception):
                clients.append(Client("team /api/state", "/api/state", token, base, meter, args.poll, None, args.safety_poll))
                if index < args.typists:
                    language = languages[index % len(languages)]
                    typists.append(Typist(token, base, meter, None, args.type_every, language,
                                          args.run_every if language != "python" else 0.0))
                for _extra in range(args.per_team - 1):  # a second member on another laptop signs in on their own
                    try:
                        extra = await login(http, base, "/api/login", {"code": code, "pin": credentials.get(code, "%04d" % (1000 + int(code[1:])))})
                        clients.append(Client("team /api/state", "/api/state", extra, base, meter, args.poll, None, args.safety_poll))
                    except Exception as error:
                        failed.append("%s#2 (%s)" % (code, type(error).__name__))
        for _n in range(args.projectors):
            clients.append(Client("projector /api/projector", "/api/projector", "", base, meter, args.poll, None, args.safety_poll))
        staff = [("admin", "/api/admin/overview")] + [("mod%d" % z, "/api/mod/overview") for z in range(1, args.zones + 1)]
        for name, path in staff:
            try:
                token = await login(http, base, "/api/staff/login", {"username": name, "password": args.staff_password})
                clients.append(Client("staff " + path, path, token, base, meter, args.poll, None, args.safety_poll))
            except Exception as error:
                failed.append("%s (%s)" % (name, type(error).__name__))
        print("%d interfaces scheduled (team portals, %d projector screens and %d staff consoles), %d of them typing in a browser workspace; "
              "ramping over %d s, running %d s" % (len(clients), args.projectors, len(staff), len(typists), args.ramp, args.seconds))
        # Give each browser its own connections, including its workspace edits. With a single
        # shared pool every GET scans the idle connections of the whole room on the load driver.
        tls = ssl.create_default_context()
        browsers = [await stack.enter_async_context(httpx.AsyncClient(timeout=20, verify=tls)) for _ in clients]
        writers = {typist.token: typist for typist in typists}
        started = time.time()
        for participant in clients + typists:
            participant.until = started + args.ramp + args.seconds

        async def staggered(index, client):
            if args.ramp:  # people arrive over the ramp, not in one instant
                await asyncio.sleep(args.ramp * index / max(len(clients), 1))
            browser = browsers[index]
            writer = writers.get(client.token)
            if writer:
                await asyncio.gather(client.run(browser), writer.run(browser))
            else:
                await client.run(browser)

        await asyncio.gather(*[staggered(i, client) for i, client in enumerate(clients)])
        elapsed = time.time() - started

    print("\n%-28s %7s %6s %7s %7s %7s %7s" % ("endpoint", "calls", "errors", "p50 ms", "p95 ms", "p99 ms", "max ms"))
    worst = run_worst = 0.0
    total_errors = len(failed)
    for kind in sorted(set(meter.latency) | set(meter.errors)):
        values = meter.latency.get(kind, [])
        errors = len(meter.errors.get(kind, []))
        total_errors += errors
        if kind.startswith("workspace run"):  # compiling and running tests takes seconds by nature: it has its own budget
            run_worst = max(run_worst, percentile(values, 0.95))
        else:
            worst = max(worst, percentile(values, 0.95))
        print("%-28s %7d %6d %7.0f %7.0f %7.0f %7.0f" % (kind, len(values) + errors, errors, percentile(values, 0.5), percentile(values, 0.95),
                                                         percentile(values, 0.99), max(values) if values else 0))
    calls = sum(len(v) for v in meter.latency.values())
    print("\n%d requests in %.0f s (%.1f/s), %d nudges received, %d socket reconnects, %d failed logins %s"
          % (calls, elapsed, calls / max(elapsed, 1), meter.messages, meter.reconnects, len(failed), failed[:5] if failed else ""))
    for kind, reasons in meter.errors.items():
        print("  errors on %s: %s" % (kind, sorted(set(reasons))[:4]))
    if meter.refused:
        print("  %d workspace call(s) were refused the way a live round refuses them (no round running, a stale version, the hard-stop lock)" % meter.refused)
    if meter.runs:
        print("  %d Run code presses ran on the server (Java, C++, C), %d were told it was busy; runs are measured against --run-p95-budget"
              % (meter.runs, meter.busy))
    if meter.retried:
        print("  %d request(s) were retried once on a fresh connection (an idle keep-alive closed at the same moment)" % meter.retried)
    print("  %d of %d interfaces connected simultaneously at peak" % (meter.peak_live, len(clients)))
    problems = []
    if args.require_live and meter.peak_live < len(clients):
        problems.append("only %d of %d sockets open simultaneously" % (meter.peak_live, len(clients)))
    if worst > args.p95_budget:
        problems.append("p95 %.0f ms is over the %d ms budget" % (worst, args.p95_budget))
    if run_worst > args.run_p95_budget:
        problems.append("Run code p95 %.0f ms is over the %d ms budget" % (run_worst, args.run_p95_budget))
    if total_errors > args.max_errors:
        problems.append("%d errors (budget %d)" % (total_errors, args.max_errors))
    print("PASS" if not problems else "FAIL: " + "; ".join(problems))
    return 1 if problems else 0


def language_cycle(args):
    """The order teams are given languages in: --mix "python=2,java=1" gives python, python, java, python, python, java ..."""
    if args.mix:
        cycle = []
        for part in args.mix.split(","):
            name, _, weight = part.partition("=")
            cycle += [name.strip()] * int(weight or 1)
        return cycle or ["python"]
    if args.java > 0:
        every = max(1, round(1 / args.java))
        return ["java"] + ["python"] * (every - 1)
    return ["python"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Browser-like load test: team portals, projector and staff consoles")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--teams", type=int, default=70)
    parser.add_argument("--per-team", type=int, default=1, help="portals open per team (members on their own laptops)")
    parser.add_argument("--projectors", type=int, default=1, help="projector screens open")
    parser.add_argument("--ramp", type=int, default=0, help="seconds over which the interfaces open, one after another")
    parser.add_argument("--zones", type=int, default=5, help="moderator consoles to open (mod1..modN)")
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--poll", type=float, default=4.0, help="fallback poll interval, as in the portal")
    parser.add_argument("--safety-poll", type=float, default=15.0,
                        help="while the socket is open the portal polls only this often (0 = poll every --poll seconds anyway, the old portal)")
    parser.add_argument("--credentials", help='JSON {"T01": "1234", ...}; default is the demo PIN scheme')
    parser.add_argument("--staff-password", default="demo")
    parser.add_argument("--typists", type=int, default=1000, help="how many teams also code in a browser workspace (0 for none; default: all of them)")
    parser.add_argument("--type-every", type=float, default=4.0, help="seconds between one typist's autosaves, on average")
    parser.add_argument("--java", type=float, default=0.0, help="share of the typing teams that code in Java (0.5: every second one)")
    parser.add_argument("--mix", default="", help='languages of the typing teams by weight, e.g. "python=1,java=1,cpp=1,c=1" '
                        '(overrides --java); every team but a Python one presses Run code on the server')
    parser.add_argument("--run-every", type=float, default=30.0, help="seconds between a compiled-language team's Run code presses, on average")
    parser.add_argument("--run-p95-budget", type=int, default=15000, help="fail when Run code's p95 exceeds this many ms")
    parser.add_argument("--require-live", action="store_true", help="require all logged-in clients to have live sockets at the same time")
    parser.add_argument("--p95-budget", type=int, default=600, help="fail when any endpoint's p95 exceeds this many ms")
    parser.add_argument("--max-errors", type=int, default=0)
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
