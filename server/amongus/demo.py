"""Demo and rehearsal helpers: seed an event of fake teams so one machine can run everything."""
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


def seed_demo(game, teams=60, seed="demo", zones=None, allow_sandbox=False):
    """T01..Tnn with predictable PINs (1001..): demo/rehearsal ONLY.
    Refuses to run against a non-demo live database or one containing web-registered real teams."""
    if not game.demo and not allow_sandbox:
        raise RuntimeError("seed_demo() refused: cannot write sample teams into a live non-demo database.")
    if game.db.scalar("SELECT COUNT(*) FROM registrations WHERE source = 'web'", default=0) > 0:
        raise RuntimeError("seed_demo() refused: database already contains real web-registered teams.")
    tiers = ["beginner", "intermediate", "advanced"]
    for n in range(1, teams + 1):
        game.add_team("T%02d" % n, team_name(n - 1), member_names(n), "", tiers[n % 3], pin="%04d" % (1000 + n), seat="Z%d-%02d" % ((n - 1) % 5 + 1, n))
        game.db.execute("INSERT OR REPLACE INTO registrations (team_id, college, college_1, college_2, source, created_at) VALUES (?, ?, ?, ?, 'seed', ?)",
                        ("T%02d" % n, COLLEGES[n % len(COLLEGES)], COLLEGES[n % len(COLLEGES)], COLLEGES[n % len(COLLEGES)], game.now()))
    info = game.assign_roles(seed=seed, zones=zones)
    seats = {}
    for row in game.db.query("SELECT id, zone FROM teams ORDER BY zone, id"):
        seats[row["zone"]] = seats.get(row["zone"], 0) + 1
        game.db.execute("UPDATE teams SET seat = ? WHERE id = ?", ("Z%d-%02d" % (row["zone"], seats[row["zone"]]), row["id"]))
    game.open_reveal("demo")
    return info


def import_csv(game, path):
    """name,member1,member2,contact,tier  (a header row is optional). New teams take the codes after the highest one in use, so teams
    that registered on the web are never overwritten; a name already in the event is skipped, so running it twice adds nothing.
    Every row is checked before the first one is written. Returns ([(code, name, pin)], [skipped names])."""
    import csv

    from . import config
    from .db import dumps
    from .engine import TIERS, GameError
    try:
        text = Path(path).read_text(encoding="utf-8-sig")  # Excel's "CSV UTF-8" starts with a byte order mark
    except UnicodeDecodeError:
        raise GameError("%s is not UTF-8. In Excel, save it as 'CSV UTF-8 (Comma delimited)'." % path) from None
    rows = [(n, [cell.strip() for cell in row]) for n, row in enumerate(csv.reader(text.splitlines()), start=1) if any(c.strip() for c in row)]
    if rows and rows[0][1][0].lower() in ("name", "team", "team name"):
        rows = rows[1:]
    existing = game.db.query("SELECT id, name FROM teams")
    names = {row["name"].strip().lower() for row in existing}
    new, known = [], []
    for line, row in rows:
        name, m1, m2, contact, tier = (row + [""] * 5)[:5]
        tier = (tier or "intermediate").lower()
        if not name:
            raise GameError("Line %d has no team name." % line)
        if tier not in TIERS:
            raise GameError("Line %d: the tier must be beginner, intermediate or advanced, not %r." % (line, tier))
        if name.lower() in names:
            known.append(name)
            continue
        names.add(name.lower())
        new.append((name, [m for m in (m1, m2) if m], contact, tier))
    highest = max([int(row["id"][1:]) for row in existing if row["id"][1:].isdecimal()], default=0)
    if highest + len(new) > config.MAX_TEAMS:
        raise GameError("%d more teams would go past T%d, the last code." % (len(new), config.MAX_TEAMS))
    made = []
    with game.db.tx():
        for number, (name, members, contact, tier) in enumerate(new, start=highest + 1):
            team_id, pin = game.add_team("T%02d" % number, name, members, contact, tier)
            emails, phone = ([contact], "") if "@" in contact else ([], contact)
            game.db.execute("INSERT OR REPLACE INTO registrations (team_id, phone, emails, source, created_at) VALUES (?, ?, ?, 'csv', ?)",
                            (team_id, phone, dumps(emails), game.now()))  # so registrations.csv lists every team's contact
            made.append((team_id, name, pin))
    return made, known
