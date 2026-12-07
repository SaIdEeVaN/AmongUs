"""Prize rule and tie-breaks.

Let S be the share of Impostor teams still active after round 5, across all zones. That keeps
the draft's three cases and makes them reachable: with 5 zones at most 25 ejections can happen,
so "Impostors remain" cannot be judged on a single zone.

  S >= 60%        1st Top Impostor,  2nd Second Impostor, 3rd Top Crewmate
  20% <= S < 60%  1st Top Impostor,  2nd Top Crewmate,    3rd Second Crewmate
  S < 20%         1st Top Crewmate,  2nd Second Crewmate, 3rd Third Crewmate
"""
from .. import config


def survival_share(active_impostors, total_impostors):
    return 0.0 if total_impostors <= 0 else active_impostors / total_impostors


def band(share):
    if share >= 0.6:
        return ["impostor:1", "impostor:2", "crew:1"]
    if share >= 0.2:
        return ["impostor:1", "crew:1", "crew:2"]
    return ["crew:1", "crew:2", "crew:3"]


def crew_sort_key(team):
    """Crewmates: total score, then hidden tests passed in round 5, then fewer hint tokens, then earlier final."""
    return (-team["total"], -team.get("hidden_passed_r5", 0), team.get("hints", 0), team.get("final_at") or float("inf"), team["id"])


def impostor_sort_key(team):
    """Impostors: total score, then rounds survived, then total survival share."""
    return (-team["total"], -team.get("rounds_survived", 0), -team.get("survival_share_total", 0.0), team["id"])


def level_with_neighbour(kind, pool, index):
    """True when the team at pool[index] is level with the team ranked just above or below it on every
    tie-break (the team id is only there to make the order deterministic, so it is left out).
    The playbook says the judges decide anything still tied."""
    key = crew_sort_key if kind == "crew" else impostor_sort_key
    mine = key(pool[index])[:-1]
    return any(0 <= other < len(pool) and key(pool[other])[:-1] == mine for other in (index - 1, index + 1))


def award(teams, share):
    """teams: dicts with id, role, status, total (+ tie-break fields). Returns the three prizes.

    Each prize carries `tie`: True when the winner is level with a neighbour on every tie-break and
    the judges must rule before it is announced."""
    crew = sorted((t for t in teams if t["role"] in ("crewmate", "detective")), key=crew_sort_key)
    impostors = sorted((t for t in teams if t["role"] == "impostor" and t["status"] == "active"), key=impostor_sort_key)
    pools = {"impostor": impostors, "crew": crew}
    cursor = {"impostor": 0, "crew": 0}
    prizes = []
    for place, slot in enumerate(band(share)):
        kind = slot.split(":")[0]
        if cursor[kind] >= len(pools[kind]):  # not enough surviving Impostors: the slot falls to the Crew
            kind = "crew" if kind == "impostor" else "impostor"
        pool, index = pools[kind], cursor[kind]
        team = pool[index] if index < len(pool) else None
        if team is not None:
            cursor[kind] += 1
        prizes.append({"place": place + 1, "amount": config.PRIZES[place], "slot": slot,
                       "team": team["id"] if team else None, "kind": kind,
                       "tie": team is not None and level_with_neighbour(kind, pool, index)})
    return prizes
