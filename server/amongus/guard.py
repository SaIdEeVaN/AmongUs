"""Abuse guard: per-device rate limits in front of the game server.

The game runs on one process, so one laptop that loops on an endpoint, opens thousands of sockets or guesses PINs can
slow every other team. This ASGI middleware keeps each client address inside a budget:

* every /api request: a token bucket per signed-in session, or per address for requests without a session
  (AMONGUS_RATE per second, bursts up to AMONGUS_BURST), and a much larger ceiling per address (AMONGUS_IP_RATE,
  AMONGUS_IP_BURST) so that a whole room behind one NAT address still fits while one device cannot flood;
* failed sign-ins, and requests with a session token the server does not know: AMONGUS_AUTH_FAILS a minute per address,
  on top of the per-team throttle in the engine, so guessing PINs across many team codes, or inventing tokens to get a
  fresh budget each time, stops too;
* live-update sockets: at most AMONGUS_WS_PER_IP open at once per address.

A client over budget gets HTTP 429 with Retry-After (or a refused socket) and nobody else notices. The server's own
machine (loopback) is exempt, so the projector laptop and the load tools are never throttled. Behind a reverse proxy
(Render, Vercel, Cloudflare) every request arrives from the proxy, so set AMONGUS_TRUST_PROXY to the number of proxies
in front of the server (1 for Render alone) and the client address is read from X-Forwarded-For, counting that many
entries from the right: those are the ones the proxies wrote, and anything further left the client may have invented.
On a LAN leave it unset: a laptop could otherwise claim any address.
AMONGUS_GUARD=0 switches the whole guard off.
"""
import hashlib
import json
import math
import time

from . import config

EXEMPT = {"127.0.0.1", "::1", "localhost", "testclient"}
AUTH_PATHS = {"/api/login", "/api/staff/login", "/api/register", "/api/demo/login"}
PUBLIC_PATHS = {"/api/health", "/api/ready", "/api/time", "/api/board", "/api/projector"} | AUTH_PATHS  # budgeted per address, never per session


def proxy_hops():
    try:
        return max(0, int(config.env("TRUST_PROXY", "0") or 0))
    except ValueError:
        return 0


def client_address(scope, hops=None):
    """The address to hold to a budget: the socket's peer, or with `hops` trusted proxies the entry they wrote."""
    hops = proxy_hops() if hops is None else hops
    if hops:
        # A proxy may add its own header line instead of extending the client's, so all the lines count, in order.
        lines = [value.decode("latin-1") for name, value in scope.get("headers") or () if name == b"x-forwarded-for"]
        parts = [p.strip() for p in ",".join(lines).split(",") if p.strip()]
        if parts:
            return parts[-hops] if len(parts) >= hops else parts[0]
    client = scope.get("client")
    return client[0] if client else "unknown"


class Guard:
    def __init__(self, app, rate=None, burst=None, auth_fails=None, ws_per_ip=None, trust_proxy=None, clock=time.monotonic,
                 ip_rate=None, ip_burst=None):
        self.app = app
        self.rate = float(rate if rate is not None else config.env("RATE", "20"))
        self.burst = float(burst if burst is not None else config.env("BURST", "60"))
        self.ip_rate = float(ip_rate if ip_rate is not None else config.env("IP_RATE", "250"))
        self.ip_burst = float(ip_burst if ip_burst is not None else config.env("IP_BURST", "500"))
        self.auth_fails = int(auth_fails if auth_fails is not None else config.env("AUTH_FAILS", "30"))
        self.ws_per_ip = int(ws_per_ip if ws_per_ip is not None else config.env("WS_PER_IP", "250"))
        self.hops = int(trust_proxy) if trust_proxy is not None else proxy_hops()
        self.enabled = config.env("GUARD", "1") != "0"
        self.clock = clock
        self.buckets = {}   # address -> [tokens, last refill]
        self.failures = {}  # address -> [timestamps of failed sign-ins in the last minute]
        self.sockets = {}   # address -> open sockets
        self.good = {}      # accepted session fingerprints -> time, so a locked address keeps its real screens
        self.blocked = 0    # requests refused, shown in the admin console's server card
        self._pruned = clock()

    def stats(self):
        return {"refused": self.blocked, "tracked": len(self.buckets), "sockets": sum(self.sockets.values())}

    def _prune(self, now):
        if now - self._pruned < 60:
            return
        self._pruned = now
        self.buckets = {ip: b for ip, b in self.buckets.items() if now - b[1] < 120}
        self.good = {t: at for t, at in self.good.items() if now - at < 3600}
        self.failures = {ip: [t for t in ts if now - t < 60] for ip, ts in self.failures.items() if any(now - t < 60 for t in ts)}

    def _take(self, key, now, rate, burst):
        tokens, last = self.buckets.get(key, (burst, now))
        tokens = min(burst, tokens + (now - last) * rate)
        if tokens < 1:
            self.buckets[key] = [tokens, now]
            return (1 - tokens) / rate
        self.buckets[key] = [tokens - 1, now]
        return 0.0

    @staticmethod
    def _session(scope):
        for name, value in scope.get("headers") or ():
            if name == b"authorization" and value[:7].lower() == b"bearer ":
                # Budgets and expiry bookkeeping do not need a copy of the bearer.
                return hashlib.sha256(value[7:]).digest() if len(value) > 7 else None
        return None

    async def _refuse(self, send, wait, message):
        self.blocked += 1
        body = json.dumps({"error": message}).encode()
        await send({"type": "http.response.start", "status": 429,
                    "headers": [(b"content-type", b"application/json"), (b"retry-after", str(max(1, int(wait + 0.999))).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        kind = scope["type"]
        if not self.enabled or kind not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        ip = client_address(scope, self.hops)
        if ip in EXEMPT:
            return await self.app(scope, receive, send)
        now = self.clock()
        self._prune(now)

        if kind == "websocket":
            if self.sockets.get(ip, 0) >= self.ws_per_ip:
                self.blocked += 1
                await send({"type": "websocket.close", "code": 1008})  # refused before the handshake completes
                return
            self.sockets[ip] = self.sockets.get(ip, 0) + 1
            try:
                return await self.app(scope, receive, send)
            finally:
                left = self.sockets.get(ip, 1) - 1
                if left > 0:
                    self.sockets[ip] = left
                else:
                    self.sockets.pop(ip, None)

        path = scope.get("path", "")
        if not path.startswith("/api/"):
            return await self.app(scope, receive, send)  # the interface's static files
        auth = path in AUTH_PATHS and scope.get("method") == "POST"
        session = None if path in PUBLIC_PATHS else self._session(scope)
        known = session in self.good
        recent = [t for t in self.failures.get(ip, []) if now - t < 60]
        if recent:
            self.failures[ip] = recent
            # Over the limit the address can still use sessions that already worked: in a room behind one NAT address,
            # one person guessing PINs locks out new sign-ins for a minute, not the screens that are already open.
            # The public read-only screens (projector, leaderboard, health) stay up: they are cached and cost nothing.
            public_read = path in PUBLIC_PATHS and not auth
            if len(recent) >= self.auth_fails and not public_read and not known:
                return await self._refuse(send, 60 - (now - recent[0]), "Too many failed sign-ins from this device. Wait a minute.")
        # Sign-ins only count against the address ceiling: a room behind one address signs in all at once at the start,
        # and the failed-attempt limit above is what stops guessing.
        wait = self._take(("ip", ip), now, self.ip_rate, self.ip_burst) or \
            (not auth and self._take(("session", session) if session else ("anon", ip), now, self.rate, self.burst))
        if wait:
            return await self._refuse(send, wait, "Too many requests from this device. Slow down.")
        failing = (401, 403, 409, 422) if auth else (401,)

        async def watch(message):  # count the sign-ins that fail and the unknown tokens, not the requests that work
            if message["type"] == "http.response.start":
                if message["status"] in failing:
                    # A whole room can reach its session deadline together behind
                    # one address. Ignore expiry for polls already in flight when
                    # a known session is rejected. Subsequent attempts count again.
                    if known:
                        self.good.pop(session, None)
                    else:
                        self.failures.setdefault(ip, []).append(self.clock())
                elif session and message["status"] < 400:
                    if path == "/api/logout":
                        self.good.pop(session, None)
                    else:
                        self.good[session] = self.clock()
            await send(message)
        return await self.app(scope, receive, watch)


MAX_BODY_BYTES = 4 * 1024 * 1024  # twice the largest upload: nothing a screen or a laptop sends comes near it
MAX_JSON_BYTES = 1024 * 1024  # a source file with every character escaped is under this; parsing more would hold up the clock
BINARY_PATHS = {"/api/ship/submit", "/api/ship/reactor-check"}  # a zip, not JSON


def _unstorable(value):
    """What Python's JSON reader accepts but the database or a reply cannot hold: half an emoji (a lone surrogate), NaN,
    Infinity and integers beyond 64 bits. Stored once, any of them breaks every screen that shows it."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                return True
        elif isinstance(item, float):
            if not math.isfinite(item):
                return True
        elif isinstance(item, int):
            if not -2 ** 63 <= item < 2 ** 63:
                return True
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return False


class RequestBodies:
    """Read an /api request's body before the route does: cap its size and refuse values that cannot be stored.
    Applies to every address, loopback included, and also with the guard switched off."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api/") or scope.get("method") in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        limit = MAX_BODY_BYTES if scope["path"] in BINARY_PATHS else MAX_JSON_BYTES
        while True:
            message = await receive()
            if message["type"] != "http.request":
                return  # the sender hung up
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            if size > limit:
                return await _reply(send, 413, "That request is too large.")
            if not message.get("more_body"):
                break
        body = b"".join(chunks)
        if body and scope["path"] not in BINARY_PATHS:
            try:
                bad = _unstorable(json.loads(body))
            except (ValueError, RecursionError):
                bad = False  # not JSON: the route says so itself
            if bad:
                return await _reply(send, 400, "That request holds text or a number that cannot be saved.")
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


async def _reply(send, status, message):
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": json.dumps({"error": message}).encode()})
