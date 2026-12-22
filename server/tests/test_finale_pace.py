"""The MC holds, resumes and steps the finale, and phones follow what the projector has shown."""


def begin(world):
    world.start()
    world.at(1800)
    world.game.db.execute("UPDATE event SET status = 'finished' WHERE id = 1")
    assert world.post(world.staff("mc"), "/api/admin/finale").status_code == 200


def step(world, action, who="mc"):
    return world.post(world.staff(who), "/api/admin/finale/" + action).status_code


def played(world):
    return world.game.finale_elapsed(world.game.event())


def test_hold_step_and_resume(world):
    begin(world)
    marks = world.game.finale_marks()
    assert step(world, "pause") == 200
    world.clock.t += 100
    assert played(world) == 0 and not world.game.revealed()
    assert step(world, "next") == 200 and abs(played(world) - marks[1]) < 0.01
    for _ in marks[2:]:
        step(world, "next")
    assert world.game.revealed()
    assert step(world, "back") == 200 and abs(played(world) - marks[-2]) < 0.01 and not world.game.revealed()
    assert step(world, "resume") == 200
    world.clock.t += 60
    assert world.game.revealed()


def test_only_the_mc_and_admin_and_only_once_started(world):
    assert step(world, "pause") == 409
    begin(world)
    assert step(world, "next", "judge1") == 403
    assert step(world, "sideways") == 404
    assert world.post(world.team("T01"), "/api/admin/finale/next").status_code in (401, 403)
