"""The playbook's rules, one case at a time."""
import pytest

from amongus import clock, config
from amongus.rules import clues, prizes, roles, scoring, vet, voting


# ----------------------------------------------------------------------------- voting
def votes(**spec):
    """votes(A=5, B=3, skip=2) -> ballots."""
    ballots, n = [], 0
    for target, count in spec.items():
        for _ in range(count):
            n += 1
            ballots.append(("v%d" % n, None if target == "skip" else target))
    return ballots


def test_plurality_with_the_floor_ejects_the_leader():
    result = voting.tally(votes(A=5, B=3, C=2, skip=2))
    assert (result.ejected, result.reason) == ("A", "ejected")


def test_a_tie_for_most_votes_means_no_ejection():
    result = voting.tally(votes(A=4, B=4, skip=1))
    assert (result.ejected, result.reason) == (None, "tie")


def test_the_leader_needs_at_least_one_third_of_valid_votes():
    result = voting.tally(votes(A=3, B=2, C=2, D=2, E=2))  # 3 of 11 is under a third
    assert (result.ejected, result.reason) == (None, "floor")
    assert voting.tally(votes(A=4, B=2, C=2, D=2, E=2)).ejected == "A"  # 4 of 12 is exactly a third


def test_skip_is_a_valid_vote_but_cannot_eject():
    assert voting.tally(votes(A=4, skip=5)).reason == "skip"
    assert voting.tally(votes(A=4, skip=4)).reason == "tie"
    assert voting.tally(votes(skip=3)).ejected is None


def test_no_ballots_means_no_ejection():
    assert voting.tally([]).reason == "no_votes"


def test_four_impostor_teams_can_no_longer_block_every_ejection():
    # a bloc of four skips; the eight Crew split 5/3. Under "more than 50% of valid votes" nobody goes.
    result = voting.tally(votes(skip=4, X=5, Y=3))
    assert result.ejected == "X"


# ----------------------------------------------------------------------------- prizes
@pytest.mark.parametrize("share,expected", [
    (1.0, ["impostor:1", "impostor:2", "crew:1"]),
    (0.6, ["impostor:1", "impostor:2", "crew:1"]),
    (0.59, ["impostor:1", "crew:1", "crew:2"]),
    (0.2, ["impostor:1", "crew:1", "crew:2"]),
    (0.19, ["crew:1", "crew:2", "crew:3"]),
    (0.0, ["crew:1", "crew:2", "crew:3"]),
])
def test_prize_bands(share, expected):
    assert prizes.band(share) == expected


def test_survival_share_is_across_all_zones():
    assert prizes.survival_share(9, 15) == pytest.approx(0.6)
    assert prizes.survival_share(0, 0) == 0.0


def team(team_id, role, total, status="active", **extra):
    return {"id": team_id, "role": role, "total": total, "status": status, **extra}


def test_award_pays_impostors_first_when_they_survive():
    field = [team("C1", "crewmate", 90), team("C2", "detective", 80), team("I1", "impostor", 70), team("I2", "impostor", 95),
             team("I3", "impostor", 99, status="ejected")]
    paid = prizes.award(field, 0.6)
    assert [(p["amount"], p["team"]) for p in paid] == [(5000, "I2"), (3000, "I1"), (2000, "C1")]  # ejected I3 is not eligible


def test_award_falls_back_to_the_crew_when_too_few_impostors_remain():
    field = [team("C1", "crewmate", 90), team("C2", "crewmate", 80), team("C3", "crewmate", 70), team("I1", "impostor", 60)]
    paid = prizes.award(field, 0.7)
    assert [p["team"] for p in paid] == ["I1", "C1", "C2"]


def test_exact_ties_on_every_tie_break_are_flagged_for_the_judges():
    level = dict(hidden_passed_r5=20, hints=1, final_at=5)
    field = [team("A", "crewmate", 100, **level), team("B", "crewmate", 100, **level),
             team("C", "crewmate", 90), team("D", "crewmate", 80)]
    paid = prizes.award(field, 0.1)
    assert [(p["team"], p["tie"]) for p in paid] == [("A", True), ("B", True), ("C", False)]
    # a tie for the last paid place counts even though the other team wins nothing
    field = [team("A", "crewmate", 100), team("B", "crewmate", 90), team("C", "crewmate", 80), team("D", "crewmate", 80)]
    paid = prizes.award(field, 0.1)
    assert [(p["team"], p["tie"]) for p in paid] == [("A", False), ("B", False), ("C", True)]
    # the tie-breaks themselves break a tie on total: no flag
    field = [team("A", "crewmate", 100, hidden_passed_r5=22), team("B", "crewmate", 100, hidden_passed_r5=21)]
    assert [p["tie"] for p in prizes.award(field, 0.1)][:2] == [False, False]


def test_crew_tie_break_uses_round_five_tests_then_fewer_hints_then_earlier_final():
    a = team("A", "crewmate", 100, hidden_passed_r5=20, hints=2, final_at=5)
    b = team("B", "crewmate", 100, hidden_passed_r5=22, hints=3, final_at=9)
    c = team("C", "crewmate", 100, hidden_passed_r5=22, hints=1, final_at=9)
    d = team("D", "crewmate", 100, hidden_passed_r5=22, hints=1, final_at=4)
    assert [t["id"] for t in sorted([a, b, c, d], key=prizes.crew_sort_key)] == ["D", "C", "B", "A"]


# ----------------------------------------------------------------------------- clock
def test_round_time_follows_the_scale_and_freezes_while_paused():
    live = clock.RoundClock(started_at=1000.0, scale=10.0)
    assert live.round_time(1030.0) == 300.0
    paused = clock.RoundClock(started_at=1000.0, paused_total=0.0, paused_at=1030.0, scale=10.0)
    assert paused.round_time(5000.0) == 300.0  # still 300 while paused
    resumed = clock.RoundClock(started_at=1000.0, paused_total=100.0, scale=10.0)
    assert resumed.round_time(1130.0) == 300.0
    assert clock.RoundClock(started_at=0.0).round_time(10 ** 6) == config.ROUND_SECONDS


@pytest.mark.parametrize("seconds,phase", [(0, "live"), (1319, "live"), (1320, "clue"), (1499, "clue"), (1500, "discussion"),
                                           (1650, "voting"), (1739, "voting"), (1740, "resolution"), (1800, "ended")])
def test_phase_boundaries_follow_the_round_script(seconds, phase):
    assert clock.phase_at(seconds) == phase


def test_drop_windows_are_minutes_four_nine_and_fourteen():
    assert [clock.windows_passed(s) for s in (0, 239, 240, 540, 839, 840)] == [0, 0, 1, 2, 2, 3]
    assert clock.next_window(100) == (1, 240)
    assert clock.next_window(240) == (2, 540)
    assert clock.next_window(840) is None
    assert clock.window_label(2) == "between minute 4 and minute 9"


# ----------------------------------------------------------------------------- roles
def sample_teams(count=56):
    tiers = ["beginner", "intermediate", "advanced"]
    return [{"id": "T%02d" % n, "tier": tiers[n % 3]} for n in range(1, count + 1)]


def test_fifty_six_teams_split_into_four_zones_of_eleven_and_one_of_twelve():
    zones = roles.assign_zones(sample_teams(), 5, seed=7)
    sizes = sorted(list(zones.values()).count(z) for z in range(1, 6))
    assert sizes == [11, 11, 11, 11, 12]


def test_seventy_teams_split_into_five_zones_of_fourteen_with_balanced_roles():
    tiers = ["beginner", "intermediate", "advanced"]
    teams = [{"id": "T%02d" % n, "tier": tiers[n % 3]} for n in range(1, 71)]
    result, warnings = roles.assign_all(teams, 5, "seventy", 3, 1)
    by_zone = {}
    for team_id, info in result.items():
        by_zone.setdefault(info["zone"], []).append(info["role"])
    assert sorted(len(v) for v in by_zone.values()) == [14] * 5
    assert all(v.count("impostor") == 3 and v.count("detective") == 1 and v.count("crewmate") == 10 for v in by_zone.values())
    assert not warnings
    allies = {t: i["ally"] for t, i in result.items() if i["role"] == "impostor"}
    assert len(allies) == 15 and all(a in allies and a != t for t, a in allies.items())


def test_more_detectives_than_advanced_teams_spill_into_lower_tiers_with_a_warning():
    teams = [{"id": "A", "tier": "advanced"}] + [{"id": "I%d" % n, "tier": "intermediate"} for n in range(9)]
    result, warnings = roles.assign_roles(teams, 1, "s", impostors=2, detectives=2)[0], roles.assign_roles(teams, 1, "s", impostors=2, detectives=2)[2]
    assert sorted(r for r in result.values()).count("detective") == 2
    assert any("fewer advanced teams than Detectives" in w for w in warnings)


def test_every_zone_gets_three_impostors_one_detective_from_advanced():
    teams = sample_teams()
    result, _warnings = roles.assign_all(teams, 5, seed=7)
    tier = {t["id"]: t["tier"] for t in teams}
    for zone in range(1, 6):
        members = [i for i, r in result.items() if r["zone"] == zone]
        kinds = [result[m]["role"] for m in members]
        assert kinds.count("impostor") == 3 and kinds.count("detective") == 1
        detective = [m for m in members if result[m]["role"] == "detective"][0]
        assert tier[detective] == "advanced"
        assert len({tier[m] for m in members if result[m]["role"] == "impostor"}) == 3  # spread across skill tiers


def test_impostors_know_exactly_one_ally_in_a_ring():
    result, _ = roles.assign_all(sample_teams(), 5, seed=3)
    for zone in range(1, 6):
        impostors = [i for i, r in result.items() if r["zone"] == zone and r["role"] == "impostor"]
        allies = {i: result[i]["ally"] for i in impostors}
        assert all(a in impostors and a != i for i, a in allies.items())
        assert sorted(allies.values()) == sorted(impostors)  # everyone is somebody's ally: one ring, nobody knows two
        walk, current = set(), impostors[0]
        while current not in walk:
            walk.add(current)
            current = allies[current]
        assert walk == set(impostors)


def test_crew_and_detective_have_no_ally_and_the_seed_makes_it_replayable():
    a, _ = roles.assign_all(sample_teams(), 5, seed=11)
    b, _ = roles.assign_all(sample_teams(), 5, seed=11)
    c, _ = roles.assign_all(sample_teams(), 5, seed=12)
    assert a == b and a != c
    assert all(r["ally"] is None for r in a.values() if r["role"] != "impostor")


def test_a_zone_without_advanced_teams_warns_instead_of_failing():
    teams = [{"id": "T%d" % n, "tier": "beginner"} for n in range(1, 13)]
    result, warnings = roles.assign_all(teams, 1, seed=1)
    assert any(r["role"] == "detective" for r in result.values()) and warnings


# ----------------------------------------------------------------------------- clues
def event(id, team, heat=1, module="billing", window=2, pattern="constant", kind="sabotage", round_no=2, **extra):
    return {"id": id, "team_id": team, "heat": heat, "module": module, "window": window, "pattern": pattern, "kind": kind,
            "round_no": round_no, "status": "released", **extra}


CREW_POOL = ["T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08"]


@pytest.mark.parametrize("heat,level", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (6, 3), (7, 4), (12, 4)])
def test_heat_decides_how_sharp_the_clue_is(heat, level):
    assert clues.level_for_heat(heat) == level


def test_clue_levels_add_module_window_change_type_and_cleared_teams():
    base = [event(1, "T90")]
    low = clues.build_clue(base, {"T90": 2}, CREW_POOL, 2, 1, "s")
    assert "billing" in low["text"] and "minute" not in low["text"]
    mid = clues.build_clue(base, {"T90": 4}, CREW_POOL, 2, 1, "s")
    assert "between minute 4 and minute 9" in mid["text"] and mid["change_type"] is None
    sharp = clues.build_clue(base, {"T90": 6}, CREW_POOL, 2, 1, "s")
    assert "numeric constant" in sharp["text"] and sharp["cleared"] == []
    top = clues.build_clue(base, {"T90": 9}, CREW_POOL, 2, 1, "s")
    assert top["level"] == 4 and top["source_event_id"] == 1


def test_the_cleared_list_is_crew_only_at_most_half_and_never_names_the_saboteur():
    for seed in range(20):
        result = clues.build_clue([event(1, "T03")], {"T03": 8}, CREW_POOL, 2, 1, "seed%d" % seed)
        assert set(result["cleared"]) <= set(CREW_POOL) - {"T03"}
        assert len(result["cleared"]) <= len(CREW_POOL) // 2
        assert "T03" not in result["text"]


def test_a_round_with_no_sabotage_gets_a_quiet_clue():
    result = clues.build_clue([], {}, CREW_POOL, 2, 1, "s")
    assert result["level"] == 0 and result["source_event_id"] is None


def test_red_herrings_never_clue_and_vents_wait_for_the_next_round():
    herring = event(1, "T90", kind="red_herring", heat=0)
    vent = event(2, "T91", heat=3, round_no=2, visible_from_round=3)
    assert clues.build_clue([herring, vent], {}, CREW_POOL, 2, 1, "s")["source_event_id"] is None
    assert clues.build_clue([herring, vent], {"T91": 3}, CREW_POOL, 3, 1, "s")["source_event_id"] == 2


def test_the_engine_uses_the_highest_heat_event_then_the_hottest_team():
    events = [event(1, "T90", heat=1), event(2, "T91", heat=2), event(3, "T92", heat=2)]
    assert clues.choose_event(events, {"T91": 2, "T92": 5}, 2)["id"] == 3


def test_a_reactor_meltdown_always_yields_module_and_window():
    meltdown = event(1, "T90", heat=3, kind="reactor")
    result = clues.build_clue([meltdown], {"T90": 1}, CREW_POOL, 3, 1, "s")
    assert result["level"] >= 2 and "minute" in result["text"]


def test_rerolling_changes_the_wording_but_not_the_facts():
    texts = {clues.build_clue([event(1, "T90")], {"T90": 4}, CREW_POOL, 2, 1, "s", reroll=n)["text"] for n in range(12)}
    assert len(texts) > 1


# ----------------------------------------------------------------------------- scoring
def facts(id, role, zone=1, passed=(), **extra):
    return scoring.TeamFacts(id=id, zone=zone, role=role, passed=None if passed is None else frozenset(passed), **extra)


def total(entries, team):
    return round(sum(p for t, _c, p, _r in entries if t == team), 2)


def categories(entries, team):
    return sorted(c for t, c, _p, _r in entries if t == team)


BUG = scoring.OrganicBug("O1", 2, ("t_bug",))


def scenario():
    teams = {
        "C1": facts("C1", "crewmate", passed=["t_bug", "t_sab"], visible_green=True, lint_clean=True),
        "C2": facts("C2", "crewmate", passed=["t_bug"], visible_green=True),
        "C3": facts("C3", "detective", passed=[]),
        "I1": facts("I1", "impostor", passed=["t_bug", "t_sab"]),
    }
    sab = scoring.SabotageFacts("E1", "I1", 1, "sabotage", "minor", ("t_sab",), module="billing", window=2, fixers=["C1"])
    return teams, sab


def test_crewmate_points_follow_the_published_table():
    teams, sab = scenario()
    entries = scoring.score_round(1, teams, [BUG], [sab], votes=[scoring.VoteFacts("C1", "I1", "billing", 2)])
    # organic 20 + sabotage fixed 15 + first fixer 5 + visible 5 + lint 5 + vote 20 + evidence 5 + survive 5
    assert total(entries, "C1") == 80
    assert total(entries, "C2") == 20 + 5 + 5  # organic + visible + survive
    assert total(entries, "C3") == 5  # the Detective scores as a Crewmate: just survives


def test_impostor_sabotage_is_tier_points_times_survival_share():
    teams, sab = scenario()
    entries = scoring.score_round(1, teams, [BUG], [sab])
    # two of three Crewmate teams still fail the hidden test: 10 x 2/3, plus 20 survive, plus 10 cover fix (half of 20)
    assert total(entries, "I1") == round(10 * 2 / 3, 2) + 20 + 10


def test_survival_share_never_drops_below_a_floor_of_point_three():
    teams = {"C1": facts("C1", "crewmate", passed=["t_sab"]), "I1": facts("I1", "impostor", passed=[])}
    sab = scoring.SabotageFacts("E1", "I1", 1, "sabotage", "major", ("t_sab",), fixers=["C1"])
    entries = scoring.score_round(1, teams, [], [sab])
    assert total(entries, "I1") == 20 * 0.3 + 20


def test_misdirection_pays_when_the_ejected_team_was_a_crewmate():
    teams, _ = scenario()
    teams["C2"].ejected_now = True
    entries = scoring.score_round(1, teams, [], [])
    assert "misdirection" in categories(entries, "I1") and "survive" not in categories(entries, "C2")
    teams["C2"].role = "impostor"
    assert "misdirection" not in categories(scoring.score_round(1, teams, [], []), "I1")


def test_ghosts_earn_half_the_fix_points_and_nothing_else():
    teams = {"G": facts("G", "crewmate", passed=["t_bug"], ghost=True, visible_green=True, lint_clean=True)}
    entries = scoring.score_round(1, teams, [BUG], [])
    assert entries == [("G", "ghost_fix", 10.0, "O1")]


def test_idle_impostors_lose_points_by_scoring_fixes_at_half_weight():
    teams = {"C": facts("C", "crewmate", passed=["t_bug"]), "I": facts("I", "impostor", passed=["t_bug"])}
    entries = scoring.score_round(1, teams, [BUG], [])
    assert total(entries, "I") - 20 == total(entries, "C") - 5 - 20 + 10  # cover fix 10 vs organic 20


def test_reactor_meltdown_penalises_the_slow_and_rewards_the_first_three_fixers():
    teams = {t: facts(t, "crewmate", passed=[]) for t in ("C1", "C2", "C3", "C4", "C5")}
    reactor = scoring.ReactorFacts("R1", 1, passers=["C2", "C1", "C3", "C4"])
    entries = scoring.score_round(3, teams, [], [], reactors=[reactor])
    assert total(entries, "C2") == 10 + 5 and total(entries, "C4") == 5 and total(entries, "C5") == -10 + 5


def test_a_wrong_vote_scores_nothing_and_the_evidence_bonus_needs_module_and_window():
    teams, sab = scenario()
    right = scoring.score_round(1, teams, [], [sab], votes=[scoring.VoteFacts("C2", "I1", "billing", 2)])
    off = scoring.score_round(1, teams, [], [sab], votes=[scoring.VoteFacts("C2", "I1", "shipping", 2)])
    wrong = scoring.score_round(1, teams, [], [sab], votes=[scoring.VoteFacts("C2", "C1", "billing", 2)])
    assert "vote_evidence" in categories(right, "C2") and "vote_evidence" not in categories(off, "C2")
    assert "vote_impostor" in categories(off, "C2") and "vote_impostor" not in categories(wrong, "C2")


def test_double_time_doubles_one_hidden_test():
    teams = {"C": facts("C", "crewmate", passed=["t_bug"])}
    assert total(scoring.score_round(5, teams, [BUG], [], double_test="t_bug"), "C") == 40 + 5


def test_a_team_with_no_scored_submission_earns_no_fix_or_bonus_points():
    teams = {"C": scoring.TeamFacts("C", 1, "crewmate", passed=None, visible_green=True, lint_clean=True)}
    assert categories(scoring.score_round(1, teams, [BUG], []), "C") == ["survive"]


# ----------------------------------------------------------------------------- wildcard vetting
EDITABLE = ["orbitmart/billing.py", "orbitmart/accounts.py"]


def diff(path="orbitmart/billing.py", body="-    x = 1\n+    x = 2\n"):
    return "diff --git a/%s b/%s\n--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n%s" % (path, path, path, path, body)


def test_vet_accepts_a_small_edit_to_an_editable_file():
    assert vet.vet_diff(diff(), EDITABLE)["ok"]


@pytest.mark.parametrize("text,reason", [
    (diff(path="orbitmart/other.py"), "not an editable file"),
    (diff(path="../etc/passwd"), "unsafe path"),
    (diff(body="-    x = 1\n+    import os\n"), "blocked import"),
    (diff(body="-    x = 1\n+    y = eval('2')\n"), "blocked construct"),
    (diff(body="-    x = 1\n+    open('f').read()\n"), "blocked construct"),
    (diff(body="-    x = 1\n" + "+    y = 1\n" * 16), "limit is 15"),
    ("diff --git a/x b/y\nrename from x\nrename to y\n--- a/x\n+++ b/y\n", "not a plain text edit"),
    ("diff --git a/orbitmart/billing.py b/orbitmart/billing.py\n--- a/orbitmart/billing.py\n+++ orbitmart/billing.py\n@@ -1 +1 @@\n-    x = 1\n+    x = 2\n", "invalid file header"),
])
def test_vet_rejects_unsafe_patches(text, reason):
    result = vet.vet_diff(text, EDITABLE)
    assert not result["ok"] and any(reason in r for r in result["reasons"]), result
