"""The admin sees upload progress for the current round and the event-wide worker queue."""


def test_admin_scores_latest_upload_per_team_and_tracks_all_pending_work(world):
    game = world.game
    world.start()
    world.at(1800)
    world.start(2)

    game.db.execute("UPDATE teams SET status = 'ejected', ejected_round = 1 WHERE id = 'T03'")

    def upload(team, status, at=1, number=2, late=0, accepted=0):
        game.db.execute(
            "INSERT INTO submissions (team_id, round_no, kind, received_at, status, late, accepted) "
            "VALUES (?, ?, 'manual', ?, ?, ?, ?)",
            (team, number, at, status, late, accepted),
        )

    upload("T01", "scored")
    upload("T01", "queued")  # same timestamp, higher id
    upload("T02", "running", at=2)
    upload("T02", "scored")  # imported with older receipt time
    upload("T03", "scored")  # ghosts can score
    upload("T04", "scored", late=1, accepted=1)
    upload("T05", "scored")
    upload("T05", "late", at=2, late=1)  # the latest upload awaits a judge
    upload("T06", "error")
    upload("T07", "queued", number=1)  # still busy across rounds

    report = world.get(world.staff("admin"), "/api/admin/overview").json()
    assert report["scoring"] == {
        "round": 2, "teams": 12, "received": 6, "missing": 6,
        "scored": 2, "queued": 1, "running": 1, "errors": 1, "late": 1,
    }
    assert report["queue"]["queued"] == 2
    assert report["queue"]["scored"] == 5

    for role in ("judge1", "mc", "mod1"):
        assert world.get(world.staff(role), "/api/admin/overview").status_code == 403
    assert "scoring" not in world.get(world.staff("mod1"), "/api/mod/overview").json()
    assert "scoring" not in world.get(world.team("T03"), "/api/state").json()
    assert "scoring" not in world.get({}, "/api/projector").json()
