"""What an organizer types on event day: seeding from a CSV, starting with the Docker sandbox, printing cards, picking up a new sign-in."""
import json
import subprocess
import sys

import pytest

from amongus import __main__ as cli
from amongus import sandbox
from amongus.demo import import_csv
from amongus.engine import GameError
from conftest import ROOT, make_zip

ROWS = "".join("Team %d,Ana,Ben,t%d@example.invalid,%s\n" % (n, n, ("beginner", "intermediate", "advanced")[n % 3]) for n in range(1, 13))
HEADER = "name,member1,member2,contact,tier\n"


@pytest.fixture
def csv_file(tmp_path):
    def write(text, encoding="utf-8"):
        path = tmp_path / "teams.csv"
        path.write_text(text, encoding=encoding)
        return path
    return write


# ------------------------------------------------------------------ seed --csv
def test_a_csv_never_overwrites_a_team_that_registered_on_the_web(bare, csv_file):
    bare.game.db.execute("DELETE FROM teams WHERE id > 'T03'")
    before = bare.game.db.query("SELECT id, name, pin FROM teams ORDER BY id")
    made, known = import_csv(bare.game, csv_file(HEADER + "New One,Ana,Ben,555 0100,beginner\nteam 2,X,Y,,\n"))
    assert [row[0] for row in made] == ["T04"] and known == ["team 2"]
    assert bare.game.db.query("SELECT id, name, pin FROM teams WHERE id < 'T04' ORDER BY id") == before


def test_an_excel_utf8_file_and_a_repeat_import(bare, csv_file):
    bare.game.db.execute("DELETE FROM teams")
    path = csv_file(HEADER + ROWS, encoding="utf-8-sig")
    assert [row[0] for row in import_csv(bare.game, path)[0]][:2] == ["T01", "T02"]
    assert import_csv(bare.game, path)[0] == []
    assert "t7@example.invalid" in bare.game.export_csv("registrations")


@pytest.mark.parametrize("bad, says", [("Bad Tier,A,B,,expert\n", "Line 3"), (",A,B,,beginner\n", "Line 3 has no team name")])
def test_one_bad_row_imports_nothing(bare, csv_file, bad, says):
    bare.game.db.execute("DELETE FROM teams")
    with pytest.raises(GameError, match=says):
        import_csv(bare.game, csv_file(HEADER + "Good Team,A,B,,beginner\n" + bad))
    assert bare.game.db.scalar("SELECT COUNT(*) FROM teams") == 0


def test_a_file_in_another_encoding_says_how_to_save_it(bare, csv_file):
    with pytest.raises(GameError, match="CSV UTF-8"):
        import_csv(bare.game, csv_file("Équipe,A,B,,beginner\n", encoding="cp1252"))


def test_seeding_again_keeps_the_roles_that_were_already_assigned(tmp_path, csv_file, capsys):
    data = tmp_path / "event"
    cli.main(["seed", "--csv", str(csv_file(HEADER + ROWS)), "--data", str(data)])
    sealed = {p.name for p in data.glob("roles_sealed_*.json")}
    roles = json.loads(next(data.glob("roles_sealed_*.json")).read_text())
    cli.main(["seed", "--csv", str(csv_file(HEADER + "Walk In,A,B,,beginner\n")), "--data", str(data)])
    assert "did not change" in capsys.readouterr().out
    assert {p.name for p in data.glob("roles_sealed_*.json")} == sealed
    after = json.loads(next(data.glob("roles_sealed_*.json")).read_text())
    assert after["seed"] == roles["seed"]


def test_an_unknown_export_is_an_error(tmp_path):
    with pytest.raises(SystemExit, match="Unknown export"):
        cli.main(["export", "nonsense", "--data", str(tmp_path / "event")])


# ------------------------------------------------------------------ the Docker sandbox
@pytest.mark.parametrize("command", [["serve"], ["rehearse"], ["demo"]])
def test_the_server_refuses_to_start_when_the_docker_image_is_missing(tmp_path, monkeypatch, command):
    monkeypatch.setenv("AMONGUS_RUNNER", "docker")
    monkeypatch.setattr(sandbox.DockerRunner, "available", staticmethod(lambda image=None: False))
    with pytest.raises(SystemExit, match="did not start.*docker build"):
        cli.main(command + ["--data", str(tmp_path / "event")])
    assert not (tmp_path / "event").exists()


def test_the_start_check_only_stops_an_explicit_docker(monkeypatch):
    monkeypatch.setattr(sandbox.DockerRunner, "available", staticmethod(lambda image=None: False))
    for mode in ("auto", "local"):
        monkeypatch.setenv("AMONGUS_RUNNER", mode)
        sandbox.require_runner()
    monkeypatch.setenv("AMONGUS_RUNNER", "docker")
    monkeypatch.setattr(sandbox.DockerRunner, "available", staticmethod(lambda image=None: True))
    sandbox.require_runner()


def test_a_failed_docker_run_is_a_scoring_error_not_a_zero(world, monkeypatch):
    real = subprocess.run

    def docker_is_broken(command, **kwargs):
        if command[0] == "docker":
            return subprocess.CompletedProcess(command, 125, "", "docker: Error response from daemon: no such image")
        return real(command, **kwargs)

    monkeypatch.setattr(sandbox.subprocess, "run", docker_is_broken)
    world.game.scorer = sandbox.make_scorer(world.pack, sandbox.DockerRunner(), runs=1)
    world.game.start_round(1)
    world.game.ship_submit("T01", make_zip())
    row = world.game.db.one("SELECT * FROM submissions")
    assert row["status"] == "error" and row["result"] is None and "no such image" in row["error"]


def test_failing_tests_inside_the_container_are_still_a_result(monkeypatch, tmp_path):
    real = subprocess.run

    def docker_fails(command, **kwargs):
        if command[0] == "docker":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, **kwargs)

    monkeypatch.setattr(sandbox.subprocess, "run", docker_fails)
    assert sandbox.DockerRunner().run(tmp_path, ["tests"]) == {}


# ------------------------------------------------------------------ cards and laptops
def test_cards_printed_from_localhost_carry_the_network_address(world, monkeypatch):
    from amongus import api
    monkeypatch.setattr(api, "lan_address", lambda: "192.0.2.7")
    admin = world.staff("admin")
    page = world.client.get("/api/admin/cards", headers={**admin, "Host": "localhost:8000"}).text
    assert "http://192.0.2.7:8000" in page and "localhost" not in page
    assert "http://game.lan:8000" in world.client.get("/api/admin/cards", headers={**admin, "Host": "game.lan:8000"}).text


def test_a_running_watch_picks_up_a_new_sign_in(tmp_path):
    sys.path.insert(0, str(ROOT / "ship"))
    import ship as shiplib
    watching = shiplib.Ship(tmp_path)
    watching.config = {"server": "http://old.invalid", "team": "T01", "token": "revoked"}
    watching.refresh = lambda: {}

    def status():
        if watching.config["token"] == "revoked":
            raise shiplib.ShipError("Sign in first.")
        return {"status": "setup"}

    watching.status = status
    login = shiplib.Ship(tmp_path)  # `ship login` in another terminal
    login.config = {"server": "http://new.invalid", "team": "T01", "token": "fresh"}
    login.save()
    lines = []
    watching.watch(log=lines.append, once=True)
    assert "Sign in first." in lines[0] and watching.config["token"] == "fresh" and watching.config["server"] == "http://new.invalid"
    login.config.update(team="T02", token="other")
    login.save()
    watching.reload_login()
    assert watching.config["token"] == "fresh"  # another team on the same laptop never takes over a running watch


# ------------------------------------------------------------------ the committed pack
def test_pack_comparison_ignores_compression_but_not_content(tmp_path):
    import zipfile
    sys.path.insert(0, str(ROOT))
    from challenge.compare import differences
    for name, how, text in (("a", zipfile.ZIP_STORED, "x"), ("b", zipfile.ZIP_DEFLATED, "x"), ("c", zipfile.ZIP_STORED, "y")):
        (tmp_path / name).mkdir()
        with zipfile.ZipFile(tmp_path / name / "R1.zip", "w", how) as archive:
            archive.writestr("f.py", text)
    assert differences(tmp_path / "a", tmp_path / "b") == []
    assert differences(tmp_path / "a", tmp_path / "c") == ["differs: R1.zip"]
