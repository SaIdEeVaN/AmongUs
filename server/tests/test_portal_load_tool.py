"""The load tool must treat a keep-alive connection the server just closed the way a browser does, and still catch real failures."""
import asyncio
import sys

import httpx
import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT))

from sim.portal_load import Client, Meter  # noqa: E402


def one_fetch(handler):
    """Run a single poll of /api/state against a fake transport and hand back what the meter recorded."""
    meter = Meter()
    client = Client("team", "/api/state", "tok", "http://example.invalid", meter, poll=4.0, until=0)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            await client.fetch(http)

    asyncio.run(go())
    return meter


def flaky(error, then=200):
    """A transport whose first call dies with `error` and whose second call answers `then`."""
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise error
        return httpx.Response(then, json={"ok": True})

    handler.calls = calls
    return handler


@pytest.mark.parametrize("error", [
    httpx.RemoteProtocolError("Server disconnected without sending a response."),
    httpx.ReadError("connection reset by peer"),
    httpx.WriteError("broken pipe"),
])
def test_a_poll_that_races_an_idle_keep_alive_close_is_retried_once_like_a_browser_does(error):
    handler = flaky(error)
    meter = one_fetch(handler)
    assert len(handler.calls) == 2
    assert meter.retried == 1
    assert meter.errors == {}
    assert len(meter.latency["team"]) == 1


def test_a_connection_that_keeps_dying_is_still_reported_not_hidden_by_the_retry():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadError("connection reset by peer")

    meter = one_fetch(handler)
    assert len(calls) == 2  # one retry, never a loop
    assert meter.errors == {"team": ["ReadError"]}
    assert meter.retried == 1


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), httpx.ConnectError("refused"), httpx.ConnectTimeout("slow")])
def test_timeouts_and_refused_connections_are_real_failures_and_are_not_retried(error):
    handler = flaky(error)
    meter = one_fetch(handler)
    assert len(handler.calls) == 1
    assert meter.retried == 0
    assert meter.errors == {"team": [type(error).__name__]}


def test_a_server_error_is_reported_and_not_retried():
    handler = flaky(httpx.ReadError("unused"), then=500)
    handler.calls.append(None)  # skip the dying first call: the very first answer is the 500
    meter = one_fetch(handler)
    assert meter.retried == 0
    assert meter.errors == {"team": ["HTTP 500"]}


def test_peak_counts_simultaneous_connections_and_never_sends_credentials(monkeypatch):
    from contextlib import asynccontextmanager
    from sim import portal_load

    meter = Meter()
    both_connected = asyncio.Event()

    async def messages():
        if meter.live == 2:
            both_connected.set()
        await both_connected.wait()
        yield '{"t":"hello"}'

    urls = []

    @asynccontextmanager
    async def connect(url, **kwargs):
        urls.append(url)
        yield messages()

    monkeypatch.setattr(portal_load.websockets, "connect", connect)

    async def run():
        clients = [Client("team", "/api/state", "tok", "https://example.invalid", meter, 4, float("inf")) for _ in range(2)]
        tasks = [asyncio.create_task(c.listen()) for c in clients]
        await asyncio.wait_for(both_connected.wait(), timeout=2)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    asyncio.run(run())
    assert urls == ["wss://example.invalid/ws"] * 2
    assert meter.peak_live == 2
    assert meter.live == 0
