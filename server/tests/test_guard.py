"""The abuse guard: per-address request budget, failed sign-in limit, socket cap, proxy addresses."""
import asyncio

from amongus.guard import Guard, client_address


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def scope(path="/api/state", ip="10.0.0.5", kind="http", method="GET", headers=(), token=None):
    if token:
        headers = list(headers) + [(b"authorization", b"Bearer " + token.encode())]
    return {"type": kind, "path": path, "method": method, "client": (ip, 5000), "headers": list(headers)}


def call(guard, s):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(message):
        sent.append(message)

    asyncio.run(guard(s, receive, send))
    return next((m["status"] for m in sent if m["type"] == "http.response.start"), None), sent


def app_status(status):
    async def app(s, receive, send):
        await send({"type": "http.response.start", "status": status, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})
    return app


def test_budget_refuses_a_flood_then_refills():
    clock = Clock()
    guard = Guard(app_status(200), rate=5, burst=10, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=clock)
    codes = [call(guard, scope())[0] for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]
    assert call(guard, scope(ip="10.0.0.6"))[0] == 200  # another laptop is not affected
    clock.t += 1  # five tokens a second
    assert [call(guard, scope())[0] for _ in range(6)] == [200] * 5 + [429]
    assert guard.stats()["refused"] == 3


def test_a_room_behind_one_address_shares_only_the_ceiling():
    clock = Clock()
    guard = Guard(app_status(200), rate=2, burst=2, ip_rate=10, ip_burst=10, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=clock)
    # five signed-in screens behind one NAT address each get their own budget ...
    assert [call(guard, scope(token="t%d" % (n % 5)))[0] for n in range(10)] == [200] * 10
    # ... the address's ceiling stops the room as a whole, and one session alone stops at its own budget
    assert call(guard, scope(token="t9"))[0] == 429
    clock.t += 1
    assert [call(guard, scope(token="t0"))[0] for _ in range(3)] == [200, 200, 429]


def test_loopback_and_static_files_are_exempt():
    guard = Guard(app_status(200), rate=1, burst=1, auth_fails=1, ws_per_ip=1, trust_proxy=0, clock=Clock())
    assert [call(guard, scope(ip="127.0.0.1"))[0] for _ in range(5)] == [200] * 5
    assert [call(guard, scope(path="/assets/app.js"))[0] for _ in range(5)] == [200] * 5


def test_failed_sign_ins_are_limited_per_address():
    clock = Clock()
    guard = Guard(app_status(401), rate=100, burst=100, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=clock)
    login = lambda: call(guard, scope(path="/api/login", method="POST"))[0]
    assert [login() for _ in range(4)] == [401, 401, 401, 429]
    clock.t += 61
    assert login() == 401
    ok = Guard(app_status(200), rate=100, burst=100, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=Clock())
    assert [call(ok, scope(path="/api/login", method="POST"))[0] for _ in range(6)] == [200] * 6  # good sign-ins never count


def test_invented_tokens_do_not_buy_a_fresh_budget():
    clock = Clock()
    guard = Guard(app_status(401), rate=100, burst=100, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=clock)
    assert [call(guard, scope(token="fake%d" % n))[0] for n in range(4)] == [401, 401, 401, 429]
    assert call(guard, scope(token="fake9"))[0] == 429  # the address waits out the minute ...
    assert call(guard, scope(path="/api/projector"))[0] == 401  # ... but the public screens stay up (this app says 401)


def test_a_locked_address_keeps_the_sessions_that_already_work():
    status = {"code": 200}

    async def app(s, receive, send):
        await send({"type": "http.response.start", "status": status["code"], "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})

    guard = Guard(app, rate=100, burst=100, auth_fails=2, ws_per_ip=2, trust_proxy=0, clock=Clock())
    assert call(guard, scope(token="real"))[0] == 200
    status["code"] = 401
    assert [call(guard, scope(path="/api/login", method="POST"))[0] for _ in range(3)] == [401, 401, 429]
    status["code"] = 200
    assert call(guard, scope(token="real"))[0] == 200  # the open screen carries on
    assert call(guard, scope(token="new"))[0] == 429


def test_socket_cap_per_address():
    release = asyncio.Event()

    async def app(s, receive, send):
        await send({"type": "websocket.accept"})
        await release.wait()

    guard = Guard(app, rate=100, burst=100, auth_fails=3, ws_per_ip=2, trust_proxy=0, clock=Clock())

    async def scenario():
        sent = []

        async def receive():
            return {"type": "websocket.connect"}

        async def send(message):
            sent.append(message)

        held = [asyncio.create_task(guard(scope(path="/ws", kind="websocket"), receive, send)) for _ in range(2)]
        await asyncio.sleep(0)
        await guard(scope(path="/ws", kind="websocket"), receive, send)  # the third is refused at once
        assert sent[-1] == {"type": "websocket.close", "code": 1008}
        release.set()
        await asyncio.gather(*held)
        assert guard.sockets == {}

    asyncio.run(scenario())


def test_forwarded_for_is_only_believed_behind_a_proxy():
    spoof = [(b"x-forwarded-for", b"1.2.3.4, 9.9.9.9")]
    assert client_address(scope(headers=spoof), 0) == "10.0.0.5"  # LAN: the header is ignored
    assert client_address(scope(headers=spoof), 1) == "9.9.9.9"  # one proxy: the entry it wrote, not the client's own
    assert client_address(scope(headers=spoof), 2) == "1.2.3.4"


def test_expiring_active_browsers_together_does_not_lock_out_the_whole_room():
    guard = Guard(app_status(200), rate=100, burst=100, auth_fails=2, clock=Clock())
    browsers = [scope(token="client-%d" % n) for n in range(4)]
    for browser in browsers:
        assert call(guard, browser)[0] == 200
    guard.app = app_status(401)
    for browser in browsers:
        assert call(guard, browser)[0] == 401
    assert not guard.good
    assert not guard.failures
    assert [call(guard, browsers[0])[0] for _ in range(3)] == [401, 401, 429]


def test_guard_discards_signed_out_sessions_and_retains_no_raw_bearer():
    guard = Guard(app_status(200), trust_proxy=0, clock=Clock())
    assert call(guard, scope(token="signed-in"))[0] == 200
    assert guard.good and b"signed-in" not in guard.good
    assert ("session", b"signed-in") not in guard.buckets
    assert call(guard, scope(path="/api/logout", method="POST", token="signed-in"))[0] == 200
    assert not guard.good
