"""Clue engine. Every clue is generated from the sabotage log and narrows the suspect pool without
naming a team; the saboteur's heat decides how sharp it is.

  heat 1-2  module                 "A sabotage touched the billing module."
  heat 3-4  module + drop window   "... between minute 4 and minute 9."
  heat 5-6  + change type          "A numeric constant was changed, not control flow."
  heat 7+   + cleared teams        "The saboteur is not T02, T05, T09 or T11."

The engine picks the round's highest-heat sabotage and that team's running heat total (halved
each round). No sabotage means a quiet-round clue. Vent sabotages stay out until the next round,
Red Herrings never produce clues, and a Reactor Meltdown always yields module and window
because its alarm is public.
"""
import random

from ..clock import window_label

CHANGE_TYPES = {
    "cascade": "Two modules were changed, and neither change does harm alone.",
    "constant": "A numeric constant was changed, not control flow.",
    "off_by_one": "A boundary was shifted by exactly one.",
    "flipped": "A comparison was flipped.",
    "rounding": "A rounding rule was altered.",
    "swapped_args": "Two values were swapped.",
    "validation": "A safety check was removed.",
    "stale_cache": "A cache stopped refreshing.",
    "timezone": "A time calculation was altered.",
    "custom": "A hand-written edit, not one from the usual menu.",
}

MODULE_FRAMES = [
    "A sabotage touched the {module} module.",
    "Somebody tampered with {module}.",
    "The logs point at the {module} module.",
]
WINDOW_FRAMES = [
    "It landed {window}.",
    "The drop happened {window}.",
    "Timing: {window}.",
]
CHANGE_FRAMES = [
    "{change}",
    "Forensics: {change}",
    "The diff tells us this much. {change}",
]
CLEARED_FRAMES = [
    "The saboteur is not {names}.",
    "You can rule out {names}.",
    "Clear of suspicion: {names}.",
]
QUIET_FRAMES = [
    "No sabotage reached the Crew this round. Someone is lying low, or saving their strength.",
    "A quiet round: nothing was dropped. Silence is also a strategy.",
    "The log is empty this round. The Impostors held back.",
]
SHARPNESS = ((7, 4), (5, 3), (3, 2), (1, 1))  # (minimum running heat, clue level)


def level_for_heat(total_heat):
    for minimum, level in SHARPNESS:
        if total_heat >= minimum:
            return level
    return 1


def human_list(names):
    names = list(names)
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " or " + names[-1]


def eligible_events(events, round_no):
    """Sabotage events that may source this round's clue."""
    return [
        e for e in events
        if e["kind"] != "red_herring" and e.get("status") == "released" and e.get("visible_from_round", e["round_no"]) <= round_no
    ]


def choose_event(events, heat_totals, round_no):
    """Highest event heat first, then the saboteur's running heat, then the earliest event."""
    candidates = eligible_events(events, round_no)
    if not candidates:
        return None
    return sorted(candidates, key=lambda e: (-e["heat"], -heat_totals.get(e["team_id"], 0), e["id"]))[0]


def build_clue(events, heat_totals, crew_pool, round_no, zone, seed, reroll=0):
    """Returns a dict: text, level, source_event_id, module, window, change_type, cleared.

    crew_pool: ids of active Crewmate-aligned teams in the zone (the only teams a cleared list may hold).
    """
    rng = random.Random("%s:%d:%d:%d" % (seed, round_no, zone, reroll))
    pick = lambda frames: frames[rng.randrange(len(frames))]
    event = choose_event(events, heat_totals, round_no)
    if event is None:
        return {"text": pick(QUIET_FRAMES), "level": 0, "source_event_id": None, "module": None,
                "window": None, "change_type": None, "cleared": []}
    level = level_for_heat(heat_totals.get(event["team_id"], event["heat"]))
    if event["kind"] == "reactor":
        level = max(level, 2)  # the alarm was public: module and window are always known
    module = (event["module"] or "").split(" + ")[0]  # a Cascade touches two modules: the clue gives one away and the teams find the other
    parts = [pick(MODULE_FRAMES).format(module=module)]
    window = event.get("window")
    if level >= 2 and window:
        parts.append(pick(WINDOW_FRAMES).format(window=window_label(window)))
    change = None
    if level >= 3:
        change = CHANGE_TYPES.get(event.get("pattern") or "custom", CHANGE_TYPES["custom"])
        parts.append(pick(CHANGE_FRAMES).format(change=change))
    cleared = []
    if level >= 4:
        pool = sorted(t for t in crew_pool if t != event["team_id"])
        rng.shuffle(pool)
        cleared = sorted(pool[: len(pool) // 2])  # Crewmate teams only, at most half of them
        if cleared:
            parts.append(pick(CLEARED_FRAMES).format(names=human_list(cleared)))
    return {"text": " ".join(parts), "level": level, "source_event_id": event["id"], "module": module,
            "window": window, "change_type": change, "cleared": cleared}
