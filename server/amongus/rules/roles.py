"""Zone split and role assignment: stratified by skill tier, seeded so the seed can be logged and replayed.

Zones are dealt tier by tier, so every zone gets a similar mix and sizes differ by at most one
(56 teams -> four zones of 11 and one of 12). Only Crewmates and Impostors are assigned
(for a 12-team zone: 9 Crewmates and 3 Impostors by default). Impostors learn exactly one ally:
the allies form a ring (A knows B, B knows C, C knows A), so nobody learns the whole group.
"""
import random

TIERS = ("beginner", "intermediate", "advanced")


def _rng(seed, label):
    return random.Random("%s:%s" % (seed, label))


def assign_zones(teams, zone_count, seed, preset_zones=None):
    """teams: [{'id', 'tier'}]. Returns {team_id: zone_number} (zones are numbered from 1).
    When preset_zones is supplied, valid pre-assigned manual zones (1..zone_count) are respected."""
    rng = _rng(seed, "zones")
    zone_of = {}
    sizes = [0] * zone_count
    if preset_zones:
        for t in teams:
            z = preset_zones.get(t["id"])
            if isinstance(z, int) and 1 <= z <= zone_count:
                zone_of[t["id"]] = z
                sizes[z - 1] += 1
    for tier in TIERS:
        group = sorted((t["id"] for t in teams if t["id"] not in zone_of and t.get("tier") == tier))
        rng.shuffle(group)
        for team_id in group:
            zone = min(range(zone_count), key=lambda index: (sizes[index], index))
            zone_of[team_id] = zone + 1
            sizes[zone] += 1
    leftovers = sorted(t["id"] for t in teams if t["id"] not in zone_of)  # unknown tier: treat as intermediate
    rng.shuffle(leftovers)
    for team_id in leftovers:
        zone = min(range(zone_count), key=lambda index: (sizes[index], index))
        zone_of[team_id] = zone + 1
        sizes[zone] += 1
    return zone_of


def assign_roles(zone_teams, zone_number, seed, impostors=3):
    """zone_teams: [{'id', 'tier'}]. Returns (roles, ring, warnings). Crewmates & Impostors only."""
    rng = _rng(seed, "roles-zone-%d" % zone_number)
    by_tier = {tier: sorted(t["id"] for t in zone_teams if t.get("tier") == tier) for tier in TIERS}
    for group in by_tier.values():
        rng.shuffle(group)
    warnings = []
    roles = {t["id"]: "crewmate" for t in zone_teams}

    # Impostors: one per tier in rotation, starting tier shifted per zone so the whole event stays even
    order = [TIERS[(zone_number - 1 + step) % len(TIERS)] for step in range(len(TIERS))]
    picked = []
    while len(picked) < min(impostors, len(zone_teams)):
        progressed = False
        for tier in order:
            if len(picked) >= impostors:
                break
            if by_tier[tier]:
                picked.append(by_tier[tier].pop())
                progressed = True
        if not progressed:
            break
    for team_id in picked:
        roles[team_id] = "impostor"

    ring = {}
    if len(picked) >= 2:
        shuffled = list(picked)
        rng.shuffle(shuffled)
        for index, team_id in enumerate(shuffled):
            ring[team_id] = shuffled[(index + 1) % len(shuffled)]
    return roles, ring, warnings


def assign_all(teams, zone_count, seed, impostors=3, preset_zones=None):
    """Full assignment for the event. Returns {team_id: {'zone', 'role', 'ally'}} plus warnings."""
    zone_of = assign_zones(teams, zone_count, seed, preset_zones=preset_zones)
    result, warnings = {}, []
    for zone in range(1, zone_count + 1):
        members = [t for t in teams if zone_of[t["id"]] == zone]
        if not members:
            continue
        roles, ring, notes = assign_roles(members, zone, seed, impostors)
        warnings.extend(notes)
        for team in members:
            result[team["id"]] = {"zone": zone, "role": roles[team["id"]], "ally": ring.get(team["id"])}
    return result, warnings
