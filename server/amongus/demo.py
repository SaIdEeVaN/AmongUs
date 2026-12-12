"""Demo and rehearsal helpers: seed an event of fake teams so one machine can run everything."""
import json
from pathlib import Path

ADJECTIVES = ["Orbital", "Quantum", "Lunar", "Cosmic", "Solar", "Nebula", "Vector", "Binary", "Stellar", "Photon", "Kernel", "Pixel"]
NOUNS = ["Compilers", "Debuggers", "Rovers", "Rockets", "Parsers", "Comets", "Mutexes", "Daemons", "Pointers", "Satellites"]


FIRST_NAMES = ["Asha", "Ben", "Chen", "Dev", "Esha", "Farid", "Gita", "Hari", "Ira", "Jon", "Kavya", "Liam", "Meera", "Nikhil", "Omar", "Priya", "Quinn", "Ravi", "Sana", "Tariq", "Uma", "Vikram", "Wen", "Xena", "Yash", "Zara",
               "Aarav", "Bela", "Cyrus", "Diya", "Elan", "Fiona", "Gopal", "Hana", "Ishan", "Jaya", "Kiran", "Lata", "Manu", "Noor", "Oren", "Pooja", "Rhea", "Sid", "Tara", "Veer"]
COLLEGES = ["Northfield Institute of Technology", "Lakeside College of Engineering", "Harbour City University", "Summit Polytechnic", "Riverside Engineering College",
            "Greenfield School of Computing", "Eastgate Institute", "Westbrook University"]


def member_names(n):
    """Two different first names per team, the same every run, so the lobby and the ballot read like a real roster."""
    first = FIRST_NAMES[(n * 7) % len(FIRST_NAMES)]
    second = FIRST_NAMES[(n * 11 + 3) % len(FIRST_NAMES)]
    return [first, second if second != first else FIRST_NAMES[(n * 11 + 4) % len(FIRST_NAMES)]]


def team_name(index):
    return "%s %s" % (ADJECTIVES[index % len(ADJECTIVES)], NOUNS[(index // len(ADJECTIVES) + index) % len(NOUNS)])


def seed_demo(game, teams=60, seed="demo", zones=None):
    """T01..Tnn with predictable PINs (1001..): demo only, real events print random PINs on cards."""
    tiers = ["beginner", "intermediate", "advanced"]
    for n in range(1, teams + 1):
        game.add_team("T%02d" % n, team_name(n - 1), member_names(n), "", tiers[n % 3], pin="%04d" % (1000 + n), seat="Z%d-%02d" % ((n - 1) % 5 + 1, n))
        game.db.execute("INSERT OR REPLACE INTO registrations (team_id, college, source, created_at) VALUES (?, ?, 'seed', ?)", ("T%02d" % n, COLLEGES[n % len(COLLEGES)], game.now()))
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
