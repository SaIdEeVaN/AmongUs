"""Zone split and role assignment: stratified by skill tier, seeded so the seed can be logged and replayed.

Zones are dealt tier by tier, so every zone gets a similar mix and sizes differ by at most one
(56 teams -> four zones of 11 and one of 12). Each zone then gets one Detective drawn from its
advanced teams and Impostors spread across skill tiers. Impostors learn exactly one ally: the
allies form a ring (A knows B, B knows C, C knows A), so nobody learns the whole group.
"""
import random

TIERS = ("beginner", "intermediate", "advanced")


def _rng(seed, label):
    return random.Random("%s:%s" % (seed, label))


def assign_zones(teams, zone_count, seed):
    """teams: [{'id', 'tier'}]. Returns {team_id: zone_number} (zones are numbered from 1)."""
    rng = _rng(seed, "zones")
    zone_of = {}
    sizes = [0] * zone_count
    for tier in TIERS:
        group = sorted((t["id"] for t in teams if t.get("tier") == tier))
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


def assign_roles(zone_teams, zone_number, seed, impostors=3, detectives=1):
    """zone_teams: [{'id', 'tier'}]. Returns (roles, ring, warnings)."""
    rng = _rng(seed, "roles-zone-%d" % zone_number)
    by_tier = {tier: sorted(t["id"] for t in zone_teams if t.get("tier") == tier) for tier in TIERS}
    for group in by_tier.values():
        rng.shuffle(group)
    warnings = []
    roles = {t["id"]: "crewmate" for t in zone_teams}

    detective_pool = by_tier["advanced"] + by_tier["intermediate"] + by_tier["beginner"]  # advanced first, lower tiers only if short
    chosen_detectives = detective_pool[:detectives]
    if detectives and not by_tier["advanced"]:
        warnings.append("zone %d has no advanced team; the Detective is drawn from a lower tier" % zone_number)
    elif any(team_id not in by_tier["advanced"] for team_id in chosen_detectives):
        warnings.append("zone %d has fewer advanced teams than Detectives; one is drawn from a lower tier" % zone_number)
    for team_id in chosen_detectives:
        roles[team_id] = "detective"
        for group in by_tier.values():
            if team_id in group:
                group.remove(team_id)

    # Impostors: one per tier in rotation, starting tier shifted per zone so the whole event stays even
    order = [TIERS[(zone_number - 1 + step) % len(TIERS)] for step in range(len(TIERS))]
    picked = []
    while len(picked) < min(impostors, len(zone_teams) - len(chosen_detectives)):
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


def assign_all(teams, zone_count, seed, impostors=3, detectives=1):
    """Full assignment for the event. Returns {team_id: {'zone', 'role', 'ally'}} plus warnings."""
    zone_of = assign_zones(teams, zone_count, seed)
    result, warnings = {}, []
    for zone in range(1, zone_count + 1):
        members = [t for t in teams if zone_of[t["id"]] == zone]
        if not members:
            continue
        roles, ring, notes = assign_roles(members, zone, seed, impostors, detectives)
        warnings.extend(notes)
        for team in members:
            result[team["id"]] = {"zone": zone, "role": roles[team["id"]], "ally": ring.get(team["id"])}
    return result, warnings
