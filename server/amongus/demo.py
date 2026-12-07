"""Demo and rehearsal helpers: seed an event of fake teams so one machine can run everything."""
import json
from pathlib import Path

ADJECTIVES = ["Orbital", "Quantum", "Lunar", "Cosmic", "Solar", "Nebula", "Vector", "Binary", "Stellar", "Photon", "Kernel", "Pixel"]
NOUNS = ["Compilers", "Debuggers", "Rovers", "Rockets", "Parsers", "Comets", "Mutexes", "Daemons", "Pointers", "Satellites"]


def team_name(index):
    return "%s %s" % (ADJECTIVES[index % len(ADJECTIVES)], NOUNS[(index // len(ADJECTIVES) + index) % len(NOUNS)])


def seed_demo(game, teams=60, seed="demo", zones=None):
    """T01..Tnn with predictable PINs (1001..): demo only, real events print random PINs on cards."""
    tiers = ["beginner", "intermediate", "advanced"]
    for n in range(1, teams + 1):
        game.add_team("T%02d" % n, team_name(n - 1), ["Member A%d" % n, "Member B%d" % n], "", tiers[n % 3], pin="%04d" % (1000 + n), seat="Z%d-%02d" % ((n - 1) % 5 + 1, n))
    info = game.assign_roles(seed=seed, zones=zones)
    seats = {}
    for row in game.db.query("SELECT id, zone FROM teams ORDER BY zone, id"):
        seats[row["zone"]] = seats.get(row["zone"], 0) + 1
        game.db.execute("UPDATE teams SET seat = ? WHERE id = ?", ("Z%d-%02d" % (row["zone"], seats[row["zone"]]), row["id"]))
    game.open_reveal("demo")
    return info


def import_csv(game, path):
    """name,member1,member2,contact,tier  (a header row is optional); codes T01.. are generated."""
    import csv
    rows = [r for r in csv.reader(Path(path).read_text(encoding="utf-8").splitlines()) if r and any(c.strip() for c in r)]
    if rows and rows[0][0].strip().lower() in ("name", "team", "team name"):
        rows = rows[1:]
    made = []
    for index, row in enumerate(rows, start=1):
        name, m1, m2, contact, tier = (row + ["", "", "", "", ""])[:5]
        team_id, pin = game.add_team("T%02d" % index, name, [m1, m2], contact, (tier or "intermediate").strip().lower())
        made.append((team_id, name, pin))
    return made


def staff_summary(secrets):
    return json.dumps(secrets["staff"], indent=2)
