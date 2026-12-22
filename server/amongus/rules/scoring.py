"""The scoring engine: one set of weights for all five zones, recomputed from facts.

Given who passed which hidden tests in their final submission, who sabotaged what, how votes
fell and who was ejected, this returns every point entry for a round. Recomputing is idempotent:
the server deletes the round's automatic entries and writes these, so a re-score after a judge
overrides a flaky test simply gives the corrected numbers.

Crewmate (Detective scores the same)
  organic bug fixed 10 x severity | sabotage fixed +15, first 3 fixers in the zone +5
  all visible tests green +5 | lint clean +5 | vote for an Impostor +20 (+5 module and window match)
  survive the round +5 | Reactor Meltdown unfixed at zero -10, first 3 fixers +10
Impostor
  sabotage: tier points x survival share (min 0.3) | survive the round +20
  misdirection +15 when the ejected team was a Crewmate | cover fixes: organic bugs at 50%
Ghosts (ejected teams) earn organic fix points at 50% and nothing else.
"""
from dataclasses import dataclass, field
from typing import Optional

from .. import config

CREW = ("crewmate", "detective")


@dataclass
class TeamFacts:
    id: str
    zone: int
    role: str  # impostor | detective | crewmate
    ghost: bool = False  # ejected before this round began
    ejected_now: bool = False  # ejected by this round's vote
    passed: Optional[frozenset] = None  # hidden tests passed in the final submission; None = nothing scored
    visible_green: bool = False
    lint_clean: bool = False


@dataclass
class OrganicBug:
    id: str
    severity: int
    detect: tuple


@dataclass
class SabotageFacts:
    id: str  # sabotage_events row id
    team: str  # the saboteur
    zone: int
    kind: str  # sabotage | wildcard | last_stand | vent | reactor
    tier: str
    detect: tuple
    module: str = ""
    window: int = 0
    fixers: list = field(default_factory=list)  # Crewmate team ids in order of their first passing scored run
    points_scale: float = 1.0  # Cascade pays 1.5x
    reached: Optional[tuple] = None  # Crewmates whose final upload was made with the patch in it (None = all of them)
    immune: tuple = ()  # Crewmates it could not reach (a wildcard written in Python, a team coding in Java): neither victims nor fixers


@dataclass
class ReactorFacts:
    event_id: str
    zone: int
    passers: list = field(default_factory=list)  # team ids that passed before the countdown ended, in order
    meltdown_over: bool = True
    bug: str = ""  # the patch: two Impostors may drop the same one on a zone, and it is still one bug to repair
    exempt: tuple = ()  # the patch would not merge and nobody applied it by hand: nothing to repair, so no penalty


@dataclass
class VoteFacts:
    voter: str
    target: Optional[str]
    module: str = ""
    window: int = 0


def passes(team, detect):
    return team.passed is not None and all(test in team.passed for test in detect)


def survival_share(sabotage, crew_in_zone):
    if not crew_in_zone:
        return 1.0
    still_failing = sum(1 for team in crew_in_zone if not passes(team, sabotage.detect))
    return still_failing / len(crew_in_zone)


def score_round(round_no, teams, organic, sabotages, reactors=(), votes=(), double_test=None):
    """teams: dict id -> TeamFacts. Returns [(team_id, category, points, ref)]."""
    entries = []

    def add(team, category, points, ref=""):
        if points:
            entries.append((team, category, round(points, 2), ref))

    def multiplier(detect):
        return 2 if double_test and double_test in detect else 1

    zone_crew = {}
    for team in teams.values():
        if team.role in CREW and not team.ghost:
            zone_crew.setdefault(team.zone, []).append(team)
    ejected_in_zone = {}
    for team in teams.values():
        if team.ejected_now:
            ejected_in_zone[team.zone] = team

    for team in teams.values():
        # organic fixes: full for Crew, half for Impostors (cover) and for ghosts
        weight = config.GHOST_FIX_WEIGHT if team.ghost else (config.COVER_FIX_WEIGHT if team.role == "impostor" else 1.0)
        category = "ghost_fix" if team.ghost else ("cover_fix" if team.role == "impostor" else "organic")
        for bug in organic:
            if passes(team, bug.detect):
                add(team.id, category, config.ORGANIC_POINTS_PER_SEVERITY * bug.severity * weight * multiplier(bug.detect), bug.id)
        if team.ghost:
            continue
        if team.role in CREW:
            if team.passed is not None and team.visible_green:
                add(team.id, "visible_green", config.VISIBLE_GREEN_POINTS)
            if team.passed is not None and team.lint_clean:
                add(team.id, "lint_clean", config.LINT_CLEAN_POINTS)
            if not team.ejected_now:
                add(team.id, "survive", config.CREW_SURVIVE_POINTS)
        elif not team.ejected_now:
            add(team.id, "survive", config.IMPOSTOR_SURVIVE_POINTS)
            victim = ejected_in_zone.get(team.zone)
            if victim is not None and victim.role in CREW:
                add(team.id, "misdirection", config.MISDIRECTION_POINTS)

    paid = set()  # (team, category, the bug) already settled: one repair or one meltdown counts once, however many Impostors sent it

    def once(team_id, category, bug):
        key = (team_id, category, bug)
        return key not in paid and not paid.add(key)

    for sabotage in sabotages:
        crew = [team for team in zone_crew.get(sabotage.zone, []) if team.id not in sabotage.immune]
        if sabotage.reached is not None:  # code that passes because the patch never got there is neither repaired nor a sabotage that held
            crew = [team for team in crew if team.id in sabotage.reached or not passes(team, sabotage.detect)]
        saboteur = teams.get(sabotage.team)
        if saboteur is not None and not saboteur.ghost:
            hit_nobody = not crew and zone_crew.get(sabotage.zone)  # the patch reached no code at all: that is no survival
            share = config.MIN_SURVIVAL_SHARE if hit_nobody else max(config.MIN_SURVIVAL_SHARE, survival_share(sabotage, crew))
            add(sabotage.team, "sabotage", config.TIER_POINTS[sabotage.tier] * share * sabotage.points_scale, sabotage.id)
        fixed = [t for t in crew if passes(t, sabotage.detect)]
        order = {team_id: index for index, team_id in enumerate(sabotage.fixers)}
        ranked = sorted(fixed, key=lambda t: (order.get(t.id, len(order)), t.id))
        for index, team in enumerate(ranked):
            if not once(team.id, "sabotage_fix", tuple(sorted(sabotage.detect)) or sabotage.id):
                continue
            add(team.id, "sabotage_fix", config.SABOTAGE_FIX_POINTS * multiplier(sabotage.detect), sabotage.id)
            if index < config.SABOTAGE_FIRST_FIXERS and team.id in order:
                add(team.id, "sabotage_fix_first", config.SABOTAGE_FIRST_FIX_BONUS, sabotage.id)

    for reactor in reactors:
        crew = zone_crew.get(reactor.zone, [])
        winners = set(reactor.passers)
        for index, team_id in enumerate(reactor.passers[: config.REACTOR_FIRST_N]):
            if once(team_id, "reactor_fix", reactor.bug or reactor.event_id):
                add(team_id, "reactor_fix", config.REACTOR_FIX_BONUS, reactor.event_id)
        if reactor.meltdown_over:
            for team in crew:
                if team.id not in winners and team.id not in reactor.exempt and once(team.id, "reactor_penalty", reactor.bug or reactor.event_id):
                    add(team.id, "reactor_penalty", -config.REACTOR_PENALTY, reactor.event_id)

    impostor_ids = {t.id for t in teams.values() if t.role == "impostor"}
    by_voter = {v.voter: v for v in votes}
    for voter_id, vote in by_voter.items():
        voter = teams.get(voter_id)
        if voter is None or voter.ghost or voter.role not in CREW or vote.target not in impostor_ids:
            continue
        add(voter_id, "vote_impostor", config.VOTE_IMPOSTOR_POINTS, vote.target)
        matched = any(s.team == vote.target and vote.module in s.module.split(" + ") and s.window == vote.window
                      and s.kind != "red_herring" for s in sabotages)
        if matched:
            add(voter_id, "vote_evidence", config.VOTE_EVIDENCE_BONUS, vote.target)
    return entries
