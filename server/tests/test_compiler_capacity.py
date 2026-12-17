"""Compiler capacity honors the container, and only the admin sees aggregate demand."""
import threading

import pytest

from amongus import config

GIB = 1024 ** 3


@pytest.fixture
def automatic(monkeypatch):
    for name in ("AMONGUS_WORKERS", "AMONGUS_COMPILE_WORKERS"):
        monkeypatch.delenv(name, raising=False)
    config._auto_compile_workers.cache_clear()
    yield
    config._auto_compile_workers.cache_clear()


@pytest.mark.parametrize("cpus, ram, slots", [
    (2, 8 * GIB, 1), (8, 16 * GIB, 3), (16, 32 * GIB, 7),
    (32, 6 * GIB, 3), (64, 128 * GIB, 16), (16, None, 2),
])
def test_automatic_compile_budget(automatic, monkeypatch, cpus, ram, slots):
    monkeypatch.setattr(config, "_hardware_limits", lambda *_: (cpus, ram))
    assert config.compile_workers() == slots


def test_compiler_override_keeps_scoring_independent(automatic, monkeypatch):
    monkeypatch.setenv("AMONGUS_WORKERS", "5")
    assert config.compile_workers() == config.workers() == 5
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "3")
    assert config.compile_workers() == 3 and config.workers() == 5
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "999")
    assert config.compile_workers() == 32
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "invalid")
    assert config.compile_workers() == 5


def test_worker_budget_considers_affinity_host_ram_and_container_ancestors(tmp_path, monkeypatch):
    monkeypatch.setattr(config.os, "cpu_count", lambda: 64)
    monkeypatch.setattr(config.os, "sched_getaffinity", lambda _: set(range(12)), raising=False)
    monkeypatch.setattr(config.os, "sysconf", {"SC_PHYS_PAGES": 8 * GIB // 4096, "SC_PAGE_SIZE": 4096}.get, raising=False)
    (tmp_path / "cpu.max").write_text("max 100000")
    (tmp_path / "memory.max").write_text("max")
    assert config._hardware_limits(tmp_path, "") == (12, 8 * GIB)
    group = tmp_path / "services" / "event"
    group.mkdir(parents=True)
    (group.parent / "cpu.max").write_text("350000 100000")
    (group / "cpu.max").write_text("800000 100000")
    (group / "memory.max").write_text(str(4 * GIB))
    assert config._hardware_limits(tmp_path, "0::/services/event") == (3, 4 * GIB)


def test_legacy_cgroups_and_missing_host_counters(tmp_path, monkeypatch):
    monkeypatch.setattr(config.os, "cpu_count", lambda: None)
    monkeypatch.delattr(config.os, "sched_getaffinity", raising=False)
    monkeypatch.delattr(config.os, "sysconf", raising=False)
    assert config._hardware_limits(tmp_path, "") == (1, None)
    (tmp_path / "cpu").mkdir()
    (tmp_path / "memory").mkdir()
    (tmp_path / "cpu/cpu.cfs_period_us").write_text("100000")
    (tmp_path / "cpu/cpu.cfs_quota_us").write_text("400000")
    (tmp_path / "memory/memory.limit_in_bytes").write_text(str(6 * GIB))
    assert config._hardware_limits(tmp_path, "") == (4, 6 * GIB)


def test_only_admin_sees_compiler_demand_and_no_identifiers(world, monkeypatch):
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "1")
    game = world.game
    world.start()
    release = threading.Event()

    def runner(*args):
        assert release.wait(timeout=10)
        return {"rows": []}

    game.visible_runner = runner
    try:
        jobs = []
        for team, language in (("T01", "c"), ("T02", "java"), ("T03", "c")):
            game.ws_open(team, language)
            jobs.append(game._ws_schedule_run(team))
        overview = "/api/admin/overview"
        staff = world.staff("admin")
        assert world.get(staff, overview).json()["compiler"] == {
            "enabled": True, "workers": 1, "running": 1, "queued": 1, "teams": 3, "completed": 0, "cache_hits": 1,
            "waiting_for_scoring": False,
        }
        assert world.get(world.staff("judge1"), overview).status_code == 403
        for who, path in [(world.staff("mod1"), "/api/mod/overview"), (world.team("T01"), "/api/state"), ({}, "/api/projector")]:
            response = world.get(who, path)
            assert response.status_code == 200 and "compiler" not in response.json()
        release.set()
        for job in jobs:
            job.result(timeout=5)
        world.clock.t += 2  # expire the overview cache without broadcasting private work to the room
        stats = world.get(staff, overview).json()["compiler"]
        assert stats["completed"] == 2 and stats["teams"] == stats["queued"] == stats["running"] == 0
    finally:
        release.set()
        game.ws_shutdown()


def test_admin_can_distinguish_disabled_compilation_from_idle(world):
    world.game.allow_uploads = False
    assert world.get(world.staff("admin"), "/api/admin/overview").json()["compiler"]["enabled"] is False
