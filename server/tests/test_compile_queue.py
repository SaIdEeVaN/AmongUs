"""Compiler admission and cancellation tests using a controlled runner, without a toolchain."""
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import make_zip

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


QUEUE = "/api/workspace/run?queue=true"


def prepare(world, team, suffix=""):
    first = world.game.ws_open(team, "c")["files"][0]
    world.game.ws_save(team, first["path"], first["content"] + "\n// " + (suffix or team), first["version"])
    view = world.game.ws_view(team)
    return {key: view[key] for key in ("round", "language", "rev")}


def test_ticket_queue_drains_in_order_and_only_the_owning_team_can_read_it(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "1")
    game = world.game
    world.start()
    team_ids = ["T%02d" % i for i in range(1, 9)]
    started, release = threading.Event(), threading.Event()
    calls = []

    def runner(language, number, files):
        started.set()
        assert release.wait(10)
        tag = next(data.splitlines()[-1].decode() for data in files.values() if data.endswith(tuple(t.encode() for t in team_ids)))
        calls.append(tag)
        return {"rows": [], "tag": tag}

    game.visible_runner = runner
    try:
        tickets = []
        for i, team in enumerate(team_ids):
            body = prepare(world, team)
            response = world.post(world.team(team), QUEUE, body)
            assert response.status_code == 202
            data = response.json()
            assert set(data) == {"status", "ticket", "poll_ms", "ahead"}
            assert data["status"] == ("queued" if i else "running")
            assert data["ahead"] == max(0, i - 1)
            assert world.post(world.team(team), QUEUE, body).json()["ticket"] == data["ticket"]
            tickets.append("/api/workspace/run/" + data["ticket"])
        assert started.wait(5)
        assert game.ws_queue_stats() == {"workers": 1, "running": 1, "queued": 7, "teams": 8, "completed": 0, "cache_hits": 0,
                                       "waiting_for_scoring": False}
        assert world.get({}, tickets[0]).status_code == 401
        assert world.get(world.staff("admin"), tickets[0]).status_code == 403
        assert world.get(world.team("T02"), tickets[0]).status_code == 404
        release.set()
        for team, path in zip(team_ids, tickets):
            game._ws_run_tickets[team].reply.result(timeout=5)
            reply = world.get(world.team(team), path)
            assert reply.status_code == 200 and reply.headers["Cache-Control"] == "no-store"
            assert reply.json()["result"]["tag"] == "// " + team
            assert reply.json()["status"] == "ready"
        assert world.get(world.team("T02"), tickets[0]).status_code == 404
        assert calls == ["// " + team for team in team_ids]
        assert game.ws_queue_stats()["completed"] == 8
    finally:
        release.set()
        game.ws_shutdown()


def test_queued_edits_skip_stale_inputs_but_preserve_shared_builds(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "1")
    game = world.game
    world.start()
    calls = []
    started, release = threading.Event(), threading.Event()

    def runner(*args):
        calls.append(1)
        started.set()
        assert release.wait(10)
        return {"rows": []}

    game.visible_runner = runner
    try:
        paths = {}
        for team, label in [("T01", "live"), ("T02", "stale"), ("T03", "shared"), ("T04", "shared")]:
            body = prepare(world, team, label)
            reply = world.post(world.team(team), QUEUE, body)
            paths[team] = "/api/workspace/run/" + reply.json()["ticket"]
        assert started.wait(5)
        for team in ("T01", "T02", "T03"):
            prepare(world, team, "new")
            assert world.get(world.team(team), paths[team]).status_code == 409
        release.set()
        game._ws_run_tickets["T04"].reply.result(timeout=5)
        assert world.get(world.team("T04"), paths["T04"]).json()["status"] == "ready"
        assert world.get(world.team("T01"), paths["T01"]).status_code == 409
        assert len(calls) == 2
        assert game.ws_queue_stats()["cache_hits"] == 1
    finally:
        release.set()
        game.ws_shutdown()


def test_a_waiting_build_cannot_start_after_hard_stop(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "1")
    game = world.game
    world.start()
    started, release = threading.Event(), threading.Event()
    calls = []

    def runner(*args):
        calls.append(1)
        started.set()
        assert release.wait(10)
        return {"rows": []}

    game.visible_runner = runner
    try:
        game.ws_queue_run("T01", prepare(world, "T01"))
        assert started.wait(5)
        game.ws_queue_run("T02", prepare(world, "T02"))
        world.clock.t += config.HARD_STOP + config.WEB_SAVE_GRACE + 1
        release.set()
        with pytest.raises(GameError) as locked:
            game._ws_run_tickets["T02"].reply.result(timeout=5)
        assert locked.value.status == 423
        assert len(calls) == 1
    finally:
        release.set()
        game.ws_shutdown()


def test_old_requests_cannot_save_compile_or_submit_for_another_workspace(world):
    world.start()
    who = world.team("T01")
    active = prepare(world, "T01")
    file = world.game.ws_view("T01")["files"][0]
    for stale in ({**active, "round": 2}, {**active, "language": "java"}):
        assert world.post(who, QUEUE, stale).status_code == 409
        assert world.post(who, "/api/workspace/submit", stale).status_code == 409
        data = {**stale, "path": file["path"], "content": "old", "base_version": file["version"]}
        assert world.client.put("/api/workspace/file", headers=who, json=data).status_code == 409
    assert world.post(who, QUEUE, {**active, "rev": 0}).status_code == 409
    assert world.game.ws_view("T01")["files"][0]["content"] == file["content"]
    assert world.game.db.scalar("SELECT COUNT(*) FROM submissions") == 0



@pytest.mark.parametrize("stop_round", [False, True])
def test_scoring_takes_priority_over_waiting_compiles(world, monkeypatch, stop_round):
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "1")
    game = world.game
    world.start()
    compile_started, compile_release = threading.Event(), threading.Event()
    score_started, score_release = threading.Event(), threading.Event()
    calls = []
    original = game.scorer

    def compiler(*_):
        calls.append("compile")
        compile_started.set()
        assert compile_release.wait(8)
        return {"rows": []}

    def scorer(*args):
        score_started.set()
        assert score_release.wait(8)
        return original(*args)

    game.visible_runner = compiler
    game.scorer = scorer
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            first = game.ws_queue_run("T01", prepare(world, "T01"))
            assert compile_started.wait(5)
            waiting = game.ws_queue_run("T02", prepare(world, "T02"))
            assert waiting["status"] == "queued"
            scoring = pool.submit(game.ship_submit, "T03", make_zip())
            assert score_started.wait(5)

            compile_release.set()
            game._ws_run_tickets["T01"].reply.result(timeout=5)
            assert game.ws_run_status("T01", first["ticket"])["status"] == "ready"
            assert game.ws_run_status("T02", waiting["ticket"])["status"] == "queued"
            assert game.ws_queue_stats()["waiting_for_scoring"] is True
            assert not game._ws_run_tickets["T02"].reply.done()
            assert len(calls) == 1

            if stop_round:
                world.clock.t += config.HARD_STOP + config.WEB_SAVE_GRACE + 1
                game.ws_resume_compilers()
                with pytest.raises(GameError) as locked:
                    game.ws_run_status("T02", waiting["ticket"])
                assert locked.value.status == 423
                assert game.ws_queue_stats()["queued"] == 0

            score_release.set()
            submission = scoring.result(timeout=8)
            assert game.submission_status("T03", submission["id"])["status"] == "scored"
            if not stop_round:
                assert game._ws_run_tickets["T02"].reply.result(timeout=5) == {"rows": []}
                assert game.ws_run_status("T02", waiting["ticket"])["status"] == "ready"
            assert len(calls) == (1 if stop_round else 2)
            assert game.ws_queue_stats()["waiting_for_scoring"] is False
        finally:
            compile_release.set()
            score_release.set()
            game.ws_shutdown()


def test_comms_down_blocks_direct_queued_and_cached_runs_without_consuming_cooldown(world):
    game = world.game
    world.game.db.execute("UPDATE event SET round_no = 1, status = 'break' WHERE id = 1")
    world.start(2)
    snap1 = prepare(world, "T01")
    snap2 = prepare(world, "T02")
    calls = []

    def compiler(language, number, files):
        calls.append((language, number))
        return {"rows": []}

    game.visible_runner = compiler
    try:
        # Warm cache for T01 before Comms Down begins.
        assert game.ws_run("T01") == {"rows": []}
        assert len(calls) == 1

        world.at(100)
        assert world.post(world.staff("mc"), "/api/admin/chaos").json()["card"] == "comms_down"

        cached_direct = world.post(world.team("T01"), "/api/workspace/run")
        direct = world.post(world.team("T02"), "/api/workspace/run")
        queued = world.post(world.team("T02"), QUEUE, snap2)
        cached_queued = world.post(world.team("T01"), QUEUE, snap1)
        for reply in (cached_direct, direct, queued, cached_queued):
            assert reply.status_code == 409 and reply.json()["retry_in"] == config.COMMS_DOWN_SECONDS
        assert len(calls) == 1
        assert game.db.scalar("SELECT last_run_at FROM workspaces WHERE team_id = 'T02' AND round_no = 2") is None

        # Once Comms Down expires, T02 runs without having lost its cooldown slot.
        world.at(100 + config.COMMS_DOWN_SECONDS)
        assert world.post(world.team("T02"), "/api/workspace/run").status_code == 200
        # world.at() shifts round_started_at rather than the wall clock; step past T01's pre-Comms-Down cooldown.
        world.clock.t += config.RUN_CODE_COOLDOWN + 1
        assert world.post(world.team("T01"), "/api/workspace/run").status_code == 200
        assert len(calls) == 2
    finally:
        game.ws_shutdown()


def test_work_queued_before_comms_down_is_held_and_resumes_after(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_WORKERS", "1")
    game = world.game
    world.game.db.execute("UPDATE event SET round_no = 1, status = 'break' WHERE id = 1")
    world.start(2)
    snap1 = prepare(world, "T01")
    snap2 = prepare(world, "T02")
    compile_started, compile_release = threading.Event(), threading.Event()
    calls = []

    def compiler(language, number, files):
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            compile_started.set()
            assert compile_release.wait(8)
        return {"rows": []}

    game.visible_runner = compiler
    try:
        first = game.ws_queue_run("T01", snap1)
        assert compile_started.wait(5)
        waiting = game.ws_queue_run("T02", snap2)
        assert waiting["status"] == "queued"

        # Announce Comms Down while T01 is still executing and T02 is waiting.
        world.at(100)
        assert world.post(world.staff("mc"), "/api/admin/chaos").json()["card"] == "comms_down"

        compile_release.set()
        game._ws_run_tickets["T01"].reply.result(timeout=5)
        assert game.ws_run_status("T01", first["ticket"])["status"] == "ready"
        assert game.ws_run_status("T02", waiting["ticket"])["status"] == "queued"
        assert len(calls) == 1

        # Calling ws_tick during Comms Down must keep T02 held without dropping or running it.
        world.at(250)
        game.ws_tick()
        assert game.ws_run_status("T02", waiting["ticket"])["status"] == "queued"
        assert len(calls) == 1

        # Simulate the race where a job was dispatched right before Comms Down started:
        # _ws_compile must re-queue it without invoking visible_runner.
        digest_t2 = game._ws_run_tickets["T02"].digest
        game._ws_run_flights[digest_t2] = True
        game._ws_compile(digest_t2)
        assert game._ws_run_flights[digest_t2] is False
        assert game.ws_run_status("T02", waiting["ticket"])["status"] == "queued"
        assert len(calls) == 1

        # Calling ws_tick once Comms Down ends resumes the held job automatically.
        world.at(100 + config.COMMS_DOWN_SECONDS)
        game.ws_tick()
        assert game._ws_run_tickets["T02"].reply.result(timeout=5) == {"rows": []}
        assert game.ws_run_status("T02", waiting["ticket"])["status"] == "ready"
        assert len(calls) == 2
    finally:
        compile_release.set()
        game.ws_shutdown()
