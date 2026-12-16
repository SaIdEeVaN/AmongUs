"""Compiler admission and cancellation tests using a controlled runner, without a toolchain."""
import asyncio
import threading

import pytest

from amongus import config
from amongus.engine import GameError


def test_full_queue_rejects_new_work_but_accepts_identical_files(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_WORKERS", "1")
    game = world.game
    world.start()
    for team in ("T01", "T02", "T03", "T04", "T05"):
        item = game.ws_open(team, "java")["files"][0]
        if team not in ("T01", "T05"):
            game.ws_save(team, item["path"], item["content"] + "\n// " + team, item["version"])

    release = threading.Event()
    calls = []

    def runner(language, number, files):
        calls.append(language)
        assert release.wait(10)
        return {"rows": []}

    game.visible_runner = runner
    try:
        jobs = [game._ws_schedule_run(team) for team in ("T01", "T02", "T03")]
        jobs.append(game._ws_schedule_run("T05"))  # shares the first build even at capacity
        duplicate = world.post(world.team("T01"), "/api/workspace/run")
        assert duplicate.status_code == 429 and int(duplicate.headers["retry-after"]) > 0
        refused = world.post(world.team("T04"), "/api/workspace/run")
        assert refused.status_code == 503
        assert int(refused.headers["retry-after"]) == refused.json()["retry_in"] > 0
        assert len(game._ws_run_flights) == 3
        assert world.get(world.team("T04"), "/api/state").status_code == 200
        release.set()
        for job in jobs:
            assert job.result(timeout=5) == {"rows": []}
        assert game.ws_run("T04") == {"rows": []}  # a refusal did not consume its cooldown
        assert len(calls) == 4
    finally:
        release.set()
        game.ws_shutdown()


def test_disconnect_does_not_cancel_a_teammates_or_another_teams_build(world):
    game = world.game
    world.start()
    for team in ("T01", "T02"):
        game.ws_open(team, "c")
    started, release = threading.Event(), threading.Event()
    calls = []

    def runner(*args):
        calls.append(1)
        started.set()
        assert release.wait(10)
        return {"rows": []}

    async def check():
        first = asyncio.create_task(game.ws_run_async("T01"))
        assert await asyncio.to_thread(started.wait, 5)
        second = game._ws_schedule_run("T02")
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        with pytest.raises(GameError) as duplicate:
            game._ws_schedule_run("T01")
        assert duplicate.value.status == 429
        release.set()
        assert await asyncio.wrap_future(second) == {"rows": []}
        assert len(calls) == 1

    game.visible_runner = runner
    try:
        asyncio.run(check())
    finally:
        release.set()
        game.ws_shutdown()


def test_runner_errors_and_timeouts_do_not_poison_the_cache(world):
    game = world.game
    world.start()
    game.ws_open("T01", "cpp")
    outcomes = iter([RuntimeError("runner stopped"), {"timedOut": True}, {"rows": []}])

    def runner(*args):
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    game.visible_runner = runner
    try:
        with pytest.raises(RuntimeError):
            game.ws_run("T01")
        world.clock.t += config.RUN_CODE_COOLDOWN + 1
        assert game.ws_run("T01")["timedOut"]
        world.clock.t += config.RUN_CODE_COOLDOWN + 1
        assert game.ws_run("T01") == {"rows": []}
    finally:
        game.ws_shutdown()
