"""python -m amongus serve | rehearse | seed | demo | credentials | export | recover"""
import argparse
import os
import sys
import threading
import time
from pathlib import Path

from . import config

REPO = Path(__file__).resolve().parents[2]

# Connection limits for the one server process. Screens only ever send "ping" on the socket, so a 64 KB frame cap is
# plenty; compression is off because every message is a few dozen bytes and compressing each copy cost real CPU at
# 280 open screens. Past AMONGUS_MAX_CONNECTIONS open connections new requests get a quick 503 instead of queueing.
SERVER_LIMITS = {
    "ws_per_message_deflate": False,
    "ws_max_size": 64 * 1024,
    "limit_concurrency": int(os.environ.get("AMONGUS_MAX_CONNECTIONS", "1000")),
    "backlog": 2048,
}


def build_app(args, demo=False):
    from .main import create_app
    return create_app(data_dir=args.data, pack_dir=args.pack, demo=demo)


def check_sandbox():
    """Stop before anything opens if the organizer asked for the Docker sandbox and it is not there."""
    from .sandbox import SandboxUnavailable, require_runner
    try:
        require_runner()
    except SandboxUnavailable as error:
        raise SystemExit("The server did not start. %s" % error) from None


def banner(app, port, demo=False):
    from .api import lan_address
    secrets = app.state.secrets["staff"]
    host = lan_address()
    print("\n  Among Us Live Event server")
    print("  ---------------------------------------------")
    print("  Teams      http://%s:%d/" % (host, port))
    print("  Projector  http://%s:%d/projector" % (host, port))
    print("  Moderator  http://%s:%d/mod      (mod1..mod%d, one per zone)" % (host, port, config.MAX_ZONES))
    print("  Admin/MC   http://%s:%d/admin    (admin, mc, judge1, judge2)" % (host, port))
    print("  Staff passwords are in %s" % (Path(app.state.game.data_dir) / "secrets.json"))
    if demo and os.environ.get("AMONGUS_STAFF_PASSWORD"):
        print("  DEMO: staff accounts use the AMONGUS_STAFF_PASSWORD you set; team T01 has PIN 1001, T02 1002, ...")
    elif demo:
        print("  DEMO: every staff password is 'demo'; team T01 has PIN 1001, T02 1002, ...")
    else:
        print("  admin password: %s" % secrets["admin"])
    print()


def serve(args):
    import uvicorn
    check_sandbox()
    app = build_app(args)
    banner(app, args.port)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", timeout_keep_alive=65, **SERVER_LIMITS)


def rehearse(args):
    """A REAL event with no bots, ready to play: teams added, roles sealed, round 1 running. For a dress rehearsal on the venue
    network (real registration, real code in the browser, real scoring in the sandbox) and for browser tests. It writes who is who
    to rehearsal.json in the data folder, which is git-ignored: a rehearsal is not an event, so printing roles here is fine."""
    import json
    import uvicorn
    check_sandbox()
    app = build_app(args)
    game = app.state.game
    if not game.db.scalar("SELECT COUNT(*) FROM teams", default=0):
        tiers = ("beginner", "intermediate", "advanced")
        for n in range(1, args.teams + 1):
            game.add_team("T%02d" % n, "Rehearsal Team %d" % n, ["Tester A%d" % n, "Tester B%d" % n], "rehearsal@example.invalid", tiers[n % 3], pin="%04d" % (1000 + n))
        game.assign_roles(seed=args.seed)
        game.open_reveal()
        game.start_round(1)
        if abs(args.scale - 1.0) > 1e-9:
            game.set_scale(args.scale, "rehearsal")
    teams = game.db.query("SELECT id, name, role, zone, pin FROM teams ORDER BY id")
    roster = {"port": args.port, "teams": [{"id": r["id"], "role": r["role"], "zone": r["zone"], "pin": "%04d" % (1000 + int(r["id"][1:]))} for r in teams],
              "staff": app.state.secrets["staff"]}
    from .main import _write_secret_file
    _write_secret_file(Path(game.data_dir) / "rehearsal.json", roster)
    banner(app, args.port)
    print("  REHEARSAL: %d real teams, roles sealed, round 1 is running. Team T01 has PIN 1001, T02 1002, ..." % len(teams))
    print("  Who is who: %s" % (Path(game.data_dir) / "rehearsal.json"))
    print("  Code you run here is scored by the %s runner.\n" % game.runner_name)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", timeout_keep_alive=65)


def seed(args):
    from .demo import import_csv, seed_demo
    from .engine import GameError
    app = build_app(args)
    game = app.state.game
    if args.csv:
        try:
            made, known = import_csv(game, args.csv)
        except (GameError, OSError) as error:
            raise SystemExit("Nothing was imported. %s" % error) from None
        print("imported %d teams%s" % (len(made), " (%s)" % ", ".join(row[0] for row in made) if made else ""))
        if known:
            print("skipped %d already in the event: %s" % (len(known), ", ".join(known)))
        if game.event()["roles_sealed"]:  # assigning again would reshuffle a role list that may already be printed
            print("Roles were already assigned and did not change; new teams joined the smallest zone as Crew. Print their cards from /admin.")
            return
        try:
            info = game.assign_roles(seed=args.seed)
        except GameError as error:
            raise SystemExit("The teams are saved, but roles are not assigned yet. %s" % error) from None
        print("roles assigned (seed %s). Do not press 'Assign zones and roles' again. Print the cards from /admin." % info["seed"])
    else:
        info = seed_demo(game, args.teams, args.seed or "demo")
        print("seeded %d demo teams, %d zones" % (info["teams"], info["zones"]))


def demo(args):
    """One machine, one command: 60 bot teams play all five rounds at high speed."""
    import uvicorn
    os.environ.setdefault("AMONGUS_RUNS", "1")
    from .demo import seed_demo
    from .main import create_app
    lite = bool(args.lite)
    if not lite:
        check_sandbox()
    app = create_app(data_dir=args.data, pack_dir=args.pack, demo=True, lite=lite or None)
    game = app.state.game
    if not game.db.scalar("SELECT COUNT(*) FROM teams", default=0):
        seed_demo(game, args.teams, "demo")
    if abs(float(game.event()["time_scale"] or 1.0) - args.scale) > 1e-9:
        game.set_scale(args.scale, "demo")  # also when a database already exists: the flag always wins
    banner(app, args.port, demo=True)
    server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port, log_level="warning", timeout_keep_alive=65, **SERVER_LIMITS))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise SystemExit("The server did not start.")
        time.sleep(0.1)
    sys.path.insert(0, str(REPO))
    if lite:
        from sim.lite import LiteEvent
        print("  Lite showcase: the bots call the game directly. No pytest runs and no submitted code is ever executed; visitors can edit code in the browser workspace (uploads are off). Ctrl-C to stop.\n")
        try:
            LiteEvent(game, loop=args.loop, dwell=args.dwell).run()
        except KeyboardInterrupt:
            pass
        server.should_exit = True
        thread.join(timeout=5)
        return
    import shutil
    from sim.bots import run_event
    data_dir = Path(args.data or REPO / "data")
    game.snapshot("demo-start")
    print("  Bots are playing. Open the projector and watch. Ctrl-C to stop.\n")
    try:
        while True:
            stats = run_event("http://127.0.0.1:%d" % args.port, args.pack or str(REPO / "pack"), str(data_dir), scale=args.scale)
            print("\n  Event finished. Bot activity: %s" % stats.counts)
            final = getattr(stats, "final", None)
            if final:
                res = final["results"]
                print("  Impostors still active: %d of %d (S = %.0f%%)" % (res["impostors_active"], res["impostors_total"], res["survival_share"] * 100))
                for prize in res["prizes"]:
                    print("    place %d  Rs %-5d %s (%s)" % (prize["place"], prize["amount"], prize["team"], prize["kind"]))
            if stats.errors:
                print("  %d bot errors, first few:\n    %s" % (len(stats.errors), "\n    ".join(stats.errors[:8])))
            if not args.loop:
                print("\n  The server stays up so you can watch the finale on the projector. Ctrl-C to stop.")
                while True:
                    time.sleep(3600)
            time.sleep(args.dwell)  # let the finale play, then start a fresh event
            game.restore_snapshot("demo-start")
            if game.event()["paused_at"]:  # the snapshot was taken mid-round: it comes back paused
                game.resume("demo")
            shutil.rmtree(data_dir / "bots", ignore_errors=True)
    except KeyboardInterrupt:
        pass
    server.should_exit = True
    thread.join(timeout=5)


def credentials(args):
    path = Path(args.data or REPO / "data") / "secrets.json"
    print(path.read_text() if path.exists() else "No secrets yet: start the server once.")


def export(args):
    app = build_app(args)
    text = app.state.game.export_csv(args.kind)
    if text is None:
        raise SystemExit("Unknown export %r. Choose scores, totals, votes, audit, roles or registrations." % args.kind)
    sys.stdout.write(text)


def recover(args):
    import sqlite3

    from .pack import Pack, PackError
    from .recovery import RecoveryError, recover_event

    try:
        pack = Pack(args.pack or config.env("PACK", REPO / "pack"))
        restored = recover_event(args.backup, args.data, args.secrets, pack, now=time.time,
                                  keep_sessions=args.keep_sessions)
    except (RecoveryError, PackError, OSError, sqlite3.Error) as error:
        raise SystemExit("Recovery stopped. %s" % error) from None
    print("Prepared %s with %d pending uploads. Start the server with this data directory and the same pack." % (args.data, restored))
    print("If a round was active, an organizer must resume its clock after checking the recovered state.")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="amongus", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--data", default=None, help="event data folder (default ./data, git-ignored)")
        p.add_argument("--pack", default=None, help="content pack folder (default ./pack, the SAMPLE pack)")

    s = sub.add_parser("serve", help="run the game server")
    common(s)
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=serve)
    r = sub.add_parser("rehearse", help="a real event with no bots: teams, roles and round 1 ready, for a dress rehearsal")
    common(r)
    r.add_argument("--host", default="0.0.0.0")
    r.add_argument("--port", type=int, default=8000)
    r.add_argument("--teams", type=int, default=12)
    r.add_argument("--seed", default="rehearsal")
    r.add_argument("--scale", type=float, default=1.0, help="round seconds per real second (1 is real time)")
    r.set_defaults(func=rehearse)
    d = sub.add_parser("seed", help="add demo teams or import a CSV, then assign roles")
    common(d)
    d.add_argument("--teams", type=int, default=60)
    d.add_argument("--csv", help="columns: name, member1, member2, contact, tier; adds teams after the highest existing code")
    d.add_argument("--seed")
    d.set_defaults(func=seed)
    m = sub.add_parser("demo", help="server + 60 bot teams on one machine")
    common(m)
    m.add_argument("--host", default="0.0.0.0")
    m.add_argument("--port", type=int, default=8000)
    m.add_argument("--teams", type=int, default=60)
    m.add_argument("--scale", type=float, default=1.0, help="round seconds per real second: 1 is real time (a 30 minute round takes 30 minutes); 20 shows a round in 90 s")
    m.add_argument("--lite", action="store_true", help="in-process bots with no git or pytest: light enough for a free hosted instance")
    m.add_argument("--loop", action="store_true", help="restart a fresh event after each finale (a permanent demo)")
    m.add_argument("--dwell", type=int, default=90, help="seconds to leave the results on screen, after the reveal wall and the replay, before a --loop restart")
    m.set_defaults(func=demo)
    c = sub.add_parser("credentials", help="print staff passwords")
    common(c)
    c.set_defaults(func=credentials)
    e = sub.add_parser("export", help="CSV export: scores totals votes audit roles registrations")
    common(e)
    e.add_argument("kind")
    e.set_defaults(func=export)
    recovery = sub.add_parser("recover", help="prepare a new event data directory from a standby backup")
    recovery.add_argument("--backup", required=True, help="path to the primary server's event-latest.sqlite")
    recovery.add_argument("--data", required=True, help="new event data directory")
    recovery.add_argument("--secrets", required=True, help="path to the primary server's secrets.json")
    recovery.add_argument("--pack", help="matching content pack (defaults to AMONGUS_PACK or ./pack)")
    recovery.add_argument("--keep-sessions", action="store_true", help="keep unexpired sessions from the backup (default: sign in again)")
    recovery.set_defaults(func=recover)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
