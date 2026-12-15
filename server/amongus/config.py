"""Every number from the Implementation Playbook, in one place.

Times inside a round are "round seconds" (0-1800). The server clock maps real time onto
round seconds through a time scale, so the whole 30-minute script can run in minutes for demos.
"""
import os

# ---------------------------------------------------------------- the 30-minute round script
ROUND_SECONDS = 1800
DROP_WINDOWS = (240, 540, 840)  # minutes 4, 9, 14: queued patches are released
CLUE_DRAFT_AT = 1200  # 20:00 clue draft appears for the moderator
HARD_STOP = 1320  # 22:00 auto-submit, sandbox scoring, clue reveal starts
DISCUSSION_AT = 1500  # 25:00
VOTING_AT = 1650  # 27:30
VOTING_LOCK = 1740  # 29:00 vote form locks, tally runs
SUBMIT_GRACE = 60  # seconds after the hard stop before a final submission is flagged late

PHASES = (
    ("live", 0, HARD_STOP),
    ("clue", HARD_STOP, DISCUSSION_AT),
    ("discussion", DISCUSSION_AT, VOTING_AT),
    ("voting", VOTING_AT, VOTING_LOCK),
    ("resolution", VOTING_LOCK, ROUND_SECONDS),
)

ROUND_TITLES = {1: "System Boot", 2: "Hidden Sabotage", 3: "Suspicion Rising", 4: "Critical Breakdown", 5: "Final Showdown"}
# What a team is told about each release, in three lines. Written for every team alike: it names no module, bug or test.
ROUND_BRIEFS = {
    1: ("Boot the Orbit Mart release: fix the syntax slips and simple defects across the five modules.",
        "Run `ship test` often. It is a hint, not the score.",
        "Hands off at 22:00. `ship watch` uploads your work for the hidden tests."),
    2: ("The defects are logic errors now, and patches from other teams start to land on your laptop.",
        "Read every diff before you trust it: a patch may hide a sabotage.",
        "Your moderator reads the zone clue at 22:00."),
    3: ("Validation and edge cases: empty carts, zero quantities, odd amounts.",
        "A Reactor Meltdown can strike your zone. Run `ship reactor` when you think it is fixed.",
        "Decide who in the zone you trust before the vote."),
    4: ("Cross-module defects: a fix in one module can break another. Run the visible tests after every change.",
        "Watch the clue for the module an Impostor touched.",
        "Vote with evidence, not hunches."),
    5: ("The final showdown: the last release, the last clue, the last vote.",
        "Impostors may spend their Last Stand now.",
        "Every team: hands off at 22:00."),
}
# The same briefs for a team that works in the browser: where a laptop team is told to run `ship test` or `ship watch`, these say what the page offers.
ROUND_BRIEFS_WEB = {
    **ROUND_BRIEFS,
    1: ("Boot the Orbit Mart release: fix the syntax slips and simple defects across the five modules.",
        "Press Run code often. It is a hint, not the score.",
        "Hands off at 22:00. Your workspace uploads itself for the hidden tests."),
    2: ("The defects are logic errors now, and patches from other teams start to land in your code.",
        "Read every diff before you trust it: a patch may hide a sabotage.",
        "Your moderator reads the zone clue at 22:00."),
    3: ("Validation and edge cases: empty carts, zero quantities, odd amounts.",
        "A Reactor Meltdown can strike your zone. Press Check the fix when you think it is fixed.",
        "Decide who in the zone you trust before the vote."),
}
CHAOS_CARDS = {2: "comms_down", 3: "driver_swap", 4: "radio_silence", 5: "double_time"}
CHAOS_TEXT = {
    "comms_down": "Comms Down: ship test is disabled for 5 minutes.",
    "driver_swap": "Driver Swap: the typist switches every 7 minutes.",
    "radio_silence": "Radio Silence: no talking between teams.",
    "double_time": "Double Time: one hidden test counts double.",
}
COMMS_DOWN_SECONDS = 300
DRIVER_SWAP_SECONDS = 420

# ---------------------------------------------------------------- roles per zone
IMPOSTORS_PER_ZONE = 3
DETECTIVES_PER_ZONE = 1
ZONES = 5  # the playbook's default: five zones, five moderators
MAX_ZONES = 8  # the most the admin may choose; mod1..mod8 accounts exist for them
MAX_TEAMS = 99  # team codes are T01..T99
BIG_ZONE = 16  # from this many teams in a zone the recommended Impostor count goes up by one

# ---------------------------------------------------------------- sabotage
TIER_POINTS = {"minor": 10, "major": 20, "critical": 35}
TIER_HEAT = {"minor": 1, "major": 2, "critical": 3}
SABOTAGE_BUDGET = 2  # per round
SABOTAGE_COOLDOWN = 360  # 6 minutes
WILDCARD_TIER = "major"
WILDCARD_MAX_LINES = 15
REACTOR_COUNTDOWN = 240  # 4 minutes
REACTOR_ROUNDS = (3, 4, 5)
REACTOR_PENALTY = 10
REACTOR_FIX_BONUS = 10
REACTOR_FIRST_N = 3
VENT_ROUND_DELAY = 1
RED_HERRING_COST = 1
LAST_STAND_ROUND = 5
SMEAR_COST = 15
BACKCHANNEL_PER_ROUND = 3
WHISPER_WORDS = 10
BUZZER_HUDDLE = 60

# ---------------------------------------------------------------- scoring
ORGANIC_POINTS_PER_SEVERITY = 10
SABOTAGE_FIX_POINTS = 15
SABOTAGE_FIRST_FIXERS = 3
SABOTAGE_FIRST_FIX_BONUS = 5
VISIBLE_GREEN_POINTS = 5
LINT_CLEAN_POINTS = 5
VOTE_IMPOSTOR_POINTS = 20
VOTE_EVIDENCE_BONUS = 5
CREW_SURVIVE_POINTS = 5
IMPOSTOR_SURVIVE_POINTS = 20
MISDIRECTION_POINTS = 15
MIN_SURVIVAL_SHARE = 0.3
COVER_FIX_WEIGHT = 0.5
GHOST_FIX_WEIGHT = 0.5
HINT_COST = 5
STRATEGY_MAX = 10
VOTE_FLOOR_NUMERATOR, VOTE_FLOOR_DENOMINATOR = 1, 3

PRIZES = (5000, 3000, 2000)  # rupees

# ---------------------------------------------------------------- operations
RUNS_PER_SUBMISSION = 3  # the median of three runs ignores flaky results
SANDBOX_WORKERS = 4  # fallback when the CPU count is unknown; see workers()
SANDBOX_TIMEOUT = 20
SANDBOX_MEMORY_MB = 256
SANDBOX_MEMORY_MB_COMPILED = 640  # a JVM that compiles and runs the tests needs more room than pytest
SANDBOX_CPUS_COMPILED = 2  # a JVM on one CPU spends most of a run starting up (2.5 s against 1.5 s with two); the run is still capped
RUN_CODE_TIMEOUT = 20  # Run code for a compiled language: compile and run the visible tests on the server
RUN_CODE_COOLDOWN = 4  # seconds between two Run code presses of one team
RUN_CODE_QUEUE_WAIT = 10  # a press waits this long for a free sandbox slot, then the team is told the server is busy
SHIP_POLL_SECONDS = 10
BACKUP_SECONDS = 60

# ---------------------------------------------------------------- browser workspace (a team that works without the ship client)
WEB_MAX_FILE_BYTES = 120 * 1024  # one editable file; the real ones are 3 to 6 KB
WEB_SAVE_GRACE = 3  # seconds after the hard stop in which an autosave that was already on its way still lands
WEB_FINAL_DELAY = 3  # the server uploads every browser workspace this long after the hard stop
WEB_SUBMIT_COOLDOWN = 15  # seconds between two manual submissions of different code from the browser
WEB_SAVES_PER_MINUTE = 90


def env(name, default=None):
    return os.environ.get("AMONGUS_" + name, default)


def workers():
    """Scoring threads: one per core but one, between 2 and 8, unless AMONGUS_WORKERS says otherwise.
    At the hard stop every team uploads at once (60 to 70), and each upload is run three times."""
    try:
        wanted = int(env("WORKERS", 0))
    except ValueError:
        wanted = 0
    if wanted > 0:
        return min(wanted, 32)
    cores = os.cpu_count()
    return SANDBOX_WORKERS if not cores else max(2, min(8, cores - 1))
