"""Move a backup off the primary and restart an event using only the recovered files."""
import json
import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from amongus import config
from amongus.__main__ import main
from amongus.main import create_app
from amongus.pack import Pack
from amongus.recovery import BACKUP_NAME, RecoveryError, recover_event
from conftest import PACK, fake_scorer, make_zip


@pytest.mark.parametrize("keep_sessions", [False, True])
def test_standby_restores_pause_workspaces_and_pending_uploads(world, tmp_path, keep_sessions, monkeypatch):
    game = world.game
    world.start()
    world.clock.t += 120
    game.set_scale(2)
    world.clock.t += 20
    game.pause()
    world.clock.t += 45
    paused_at = game.event()["paused_at"]
    round_time = game.rt(game.event())
    workspace = game.ws_open("T01")
    path = workspace["files"][0]["path"]
    saved_code = workspace["files"][0]["content"] + "\n# saved before the outage\n"
    game.ws_save("T01", path, saved_code, workspace["files"][0]["version"])
    team = world.team("T01")
    staff = world.staff("admin")
    revoked = world.team("T03")
    world.post(revoked, "/api/logout")

    monkeypatch.setattr(game, "enqueue_scoring", lambda sid: None)
    pending = game.ship_submit("T01", make_zip())["id"]
    running = game.ship_submit("T02", make_zip())["id"]
    late = game.ship_submit("T04", make_zip())["id"]
    game.db.execute("UPDATE submissions SET status = 'running' WHERE id = ?", (running,))
    game.db.execute("UPDATE submissions SET status = 'late', late = 1 WHERE id = ?", (late,))
    standby = tmp_path / "standby"
    assert game.backup_to(standby)["error"] is None
    backup = standby / BACKUP_NAME
    original = backup.read_bytes()
    assert not (standby / "secrets.json").exists()

    # The original upload paths are unavailable from the standby.
    (game.data_dir / "submissions").rename(game.data_dir / "primary-uploads")
    world.clock.t += 600
    destination = tmp_path / "new-event"
    assert recover_event(backup, destination, game.data_dir / "secrets.json", game.pack, now=world.clock,
                         keep_sessions=keep_sessions) == 3
    assert backup.read_bytes() == original
    app = create_app(data_dir=destination, pack_dir=PACK, now=world.clock, scorer=fake_scorer(game.pack),
                     inline_scoring=True, start_loops=False)
    with TestClient(app) as client:
        recovered = app.state.game
        assert recovered.event()["paused_at"] == paused_at
        assert recovered.rt(recovered.event()) == pytest.approx(round_time)
        assert client.get("/api/workspace", headers=team).status_code == (200 if keep_sessions else 401)
        assert client.get("/api/admin/overview", headers=staff).status_code == (200 if keep_sessions else 401)
        assert client.get("/api/workspace", headers=revoked).status_code == 401
        if not keep_sessions:
            token = recovered.login_team("T01", game.team("T01")["pin"])[0]
            team = {"Authorization": "Bearer " + token}
        restored = client.get("/api/workspace", headers=team).json()
        file = next(entry for entry in restored["files"] if entry["path"] == path)
        assert file["content"] == saved_code
        assert file["version"] == 2
        for submission in recovered.db.query("SELECT id, path FROM submissions"):
            archive = Path(submission["path"])
            assert archive.parent == destination / "submissions"
            assert archive.read_bytes() == make_zip()
        assert recovered.sign(1, "digest", 1, 1) == game.sign(1, "digest", 1, 1)
        recovered.recover_queue()
        assert recovered.submission_status("T01", pending)["status"] == "scored"
        assert recovered.submission_status("T02", running)["status"] == "scored"
        assert recovered.submission_status("T04", late)["status"] == "late"
        recovered.accept_late(late, "judge1")
        assert recovered.submission_status("T04", late)["status"] == "scored"
        recovered.resume()
        world.clock.t += 2
        assert recovered.rt(recovered.event()) == pytest.approx(round_time + 4)
    app.state.game.db.close()


def test_recovery_cli_freezes_active_round_at_backup_time(world, tmp_path):
    world.start()
    world.clock.t += 140
    backup = tmp_path / "backup"
    assert world.game.backup_to(backup)["error"] is None
    world.clock.t += config.ROUND_SECONDS
    destination = tmp_path / "event"
    main(["recover", "--backup", str(backup / BACKUP_NAME), "--data", str(destination),
          "--secrets", str(world.game.data_dir / "secrets.json"), "--pack", str(PACK)])
    with sqlite3.connect(destination / "event.sqlite") as saved:
        status, started, paused = saved.execute("SELECT status, round_started_at, paused_at FROM event").fetchone()
        assert status == "running"
        assert paused - started == pytest.approx(140)


def test_failed_backup_preserves_the_previous_usable_copy(world, tmp_path, monkeypatch):
    game = world.game
    world.start()
    standby = tmp_path / "standby"
    assert game.backup_to(standby)["error"] is None
    backup = standby / BACKUP_NAME
    original = backup.read_bytes()
    monkeypatch.setattr(game, "enqueue_scoring", lambda sid: None)
    sid = game.ship_submit("T01", make_zip())["id"]
    Path(game.db.scalar("SELECT path FROM submissions WHERE id = ?", (sid,))).unlink()
    status = game.backup_to(standby)
    assert "could not read pending submission" in status["error"]
    assert backup.read_bytes() == original
    destination = tmp_path / "recovered"
    assert recover_event(backup, destination, game.data_dir / "secrets.json", game.pack, now=world.clock) == 0


def test_recovery_rejects_wrong_secrets_and_pack_and_existing_destination(world, tmp_path):
    standby = tmp_path / "standby"
    assert world.game.backup_to(standby)["error"] is None
    backup = standby / BACKUP_NAME
    destination = tmp_path / "recovered"
    secrets = world.game.data_dir / "secrets.json"
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"hmac_key": "different event", "staff": {"admin": "other"}}))
    with pytest.raises(RecoveryError, match="secrets file from the primary"):
        recover_event(backup, destination, wrong, world.pack, now=world.clock)
    different_pack = tmp_path / "different-pack"
    different_pack.mkdir()
    shutil.copyfile(PACK / "manifest.json", different_pack / "manifest.json")
    with pytest.raises(RecoveryError, match="content pack"):
        recover_event(backup, destination, secrets, Pack(different_pack), now=world.clock)
    assert not destination.exists()
    destination.mkdir()
    marker = destination / "do-not-overwrite"
    marker.write_bytes(b"original")
    with pytest.raises(RecoveryError, match="new data directory"):
        recover_event(backup, destination, secrets, world.pack, now=world.clock)
    assert marker.read_bytes() == b"original"


def test_interrupted_publication_does_not_damage_latest_backup(world, tmp_path, monkeypatch):
    standby = tmp_path / "standby"
    assert world.game.backup_to(standby)["error"] is None
    backup = standby / BACKUP_NAME
    original = backup.read_bytes()

    def stop_copy(source, target):
        target.write(source.read(4096))
        raise OSError("simulated interrupted copy")

    monkeypatch.setattr(shutil, "copyfileobj", stop_copy)
    assert world.game.backup_to(standby)["error"] == "simulated interrupted copy"
    assert backup.read_bytes() == original
    assert list(standby.iterdir()) == [backup]
