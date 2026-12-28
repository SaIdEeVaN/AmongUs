"""Four gaps the audits left: results before the finale, PIN lockout and length, PINs across a restore."""


def test_the_mc_and_moderators_see_results_only_with_the_finale(world):
    world.start()
    for who in ("mc", "mod1"):
        assert world.get(world.staff(who), "/api/admin/results").status_code == 403
    for who in ("admin", "judge1"):
        assert world.get(world.staff(who), "/api/admin/results").status_code == 200
    world.game.db.execute("UPDATE event SET finale_at = ? WHERE id = 1", (world.clock.t,))
    assert world.get(world.staff("mc"), "/api/admin/results").status_code == 200


def sign_in(world, pin, client):
    from amongus.engine import GameError

    try:
        world.game.login_team("T01", pin, client=client)
        return 200
    except GameError as error:
        return error.status


def test_a_stranger_guessing_does_not_lock_the_team_out(world):
    assert [sign_in(world, "0000", "10.0.0.66") for _ in range(9)] == [401] * 8 + [429]
    assert sign_in(world, "1001", "10.0.0.1") == 200


def test_guesses_from_many_addresses_still_hit_a_ceiling(world):
    statuses = [sign_in(world, "0000", "10.0.%d.1" % n) for n in range(61)]
    assert statuses[:60] == [401] * 60 and statuses[60] == 429


def test_new_pins_have_six_digits(world):
    _, pin = world.game.add_team("T40", "Late Team", ["A", "B"], allow_started=True)
    assert len(pin) == 6 and pin.isdigit()


def test_a_restore_keeps_a_changed_pin(world):
    world.post(world.staff("admin"), "/api/admin/snapshot", {"name": "dry"})
    team = world.game.db.one("SELECT * FROM teams WHERE id = 'T01'")
    world.game.add_team("T01", team["name"], ["A", "B"], pin="424242")
    assert world.post(world.staff("admin"), "/api/admin/restore", {"name": "dry"}).status_code == 200
    assert world.game.db.one("SELECT pin FROM teams WHERE id = 'T01'")["pin"] == "424242"
