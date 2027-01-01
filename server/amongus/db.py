"""SQLite in WAL mode behind one lock. One process serves 60 clients, so a single connection is plenty
and keeps every read-modify-write trivially atomic. The audit log is append-only, enforced by triggers.
"""
import hashlib
import json
import sqlite3
import threading
from pathlib import Path
import time
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS event (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  status TEXT NOT NULL DEFAULT 'setup',          -- setup | running | break | finished
  round_no INTEGER NOT NULL DEFAULT 0,
  round_started_at REAL, paused_at REAL, paused_total REAL NOT NULL DEFAULT 0,
  time_scale REAL NOT NULL DEFAULT 1.0,
  finale_at REAL, finale_paused_at REAL, notice TEXT, seed TEXT, roles_sealed INTEGER NOT NULL DEFAULT 0,
  reveal_open INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS teams (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, members TEXT NOT NULL DEFAULT '[]', contact TEXT NOT NULL DEFAULT '',
  tier TEXT NOT NULL DEFAULT 'intermediate', zone INTEGER, pin TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'crewmate', ally TEXT, status TEXT NOT NULL DEFAULT 'active',
  ejected_round INTEGER, withdrawn_round INTEGER, seat TEXT NOT NULL DEFAULT '', doctor TEXT, doctor_at REAL,
  verified_at REAL, verified_by TEXT, checked_in_at REAL, checked_in_by TEXT
);
CREATE TABLE IF NOT EXISTS staff (
  username TEXT PRIMARY KEY, role TEXT NOT NULL, zone INTEGER, pw_hash TEXT NOT NULL, salt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY, kind TEXT NOT NULL, subject TEXT NOT NULL, role TEXT NOT NULL, zone INTEGER, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS rounds (
  round_no INTEGER PRIMARY KEY, started_at REAL, ended_at REAL, windows_released INTEGER NOT NULL DEFAULT 0,
  clues_drafted INTEGER NOT NULL DEFAULT 0, hard_stopped INTEGER NOT NULL DEFAULT 0,
  tallied INTEGER NOT NULL DEFAULT 0, finalized INTEGER NOT NULL DEFAULT 0,
  chaos TEXT, chaos_at REAL, chaos_rt REAL, double_test TEXT
);
CREATE TABLE IF NOT EXISTS sabotage_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER NOT NULL, zone INTEGER NOT NULL, team_id TEXT NOT NULL,
  patch_id TEXT, kind TEXT NOT NULL,              -- sabotage | wildcard | vent | reactor | red_herring
  tier TEXT, heat INTEGER NOT NULL DEFAULT 0, module TEXT, pattern TEXT, title TEXT,
  window INTEGER, status TEXT NOT NULL,           -- pending_approval | queued | released | rejected
  queued_at REAL, queued_rt REAL, release_rt REAL, released_at REAL, visible_from_round INTEGER,
  detect TEXT NOT NULL DEFAULT '[]', sha256 TEXT, diff TEXT, signature TEXT,
  budget_cost INTEGER NOT NULL DEFAULT 1, points_scale REAL NOT NULL DEFAULT 1.0,
  last_stand INTEGER NOT NULL DEFAULT 0, settled INTEGER NOT NULL DEFAULT 0, meta TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_events_round ON sabotage_events (round_no, zone, status);
CREATE TABLE IF NOT EXISTS deliveries (
  event_id INTEGER NOT NULL, team_id TEXT NOT NULL, status TEXT NOT NULL, detail TEXT, at REAL,
  resolved_by TEXT, PRIMARY KEY (event_id, team_id)
);
CREATE TABLE IF NOT EXISTS clues (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER NOT NULL, zone INTEGER NOT NULL, text TEXT NOT NULL,
  level INTEGER NOT NULL DEFAULT 0, source_event_id INTEGER, fields TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'draft',           -- draft | approved
  reroll INTEGER NOT NULL DEFAULT 0, created_at REAL, approved_at REAL, approved_by TEXT
);
CREATE TABLE IF NOT EXISTS votes (
  round_no INTEGER NOT NULL, voter TEXT NOT NULL, zone INTEGER NOT NULL, target TEXT, module TEXT, window INTEGER, at REAL,
  PRIMARY KEY (round_no, voter)
);
CREATE TABLE IF NOT EXISTS ejections (
  round_no INTEGER NOT NULL, zone INTEGER NOT NULL, team_id TEXT, status TEXT NOT NULL,   -- pending | confirmed | none
  tally TEXT NOT NULL DEFAULT '{}', confirmed_by TEXT, at REAL, PRIMARY KEY (round_no, zone)
);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, team_id TEXT NOT NULL, round_no INTEGER NOT NULL, kind TEXT NOT NULL,
  received_at REAL NOT NULL, rt REAL, path TEXT, sha256 TEXT, size INTEGER, status TEXT NOT NULL,   -- queued | running | scored | error | late
  late INTEGER NOT NULL DEFAULT 0, accepted INTEGER NOT NULL DEFAULT 0, result TEXT, scored_at REAL, runner TEXT, duration REAL, error TEXT,
  language TEXT NOT NULL DEFAULT 'python'
);
CREATE INDEX IF NOT EXISTS idx_sub_team ON submissions (team_id, round_no, status);
CREATE INDEX IF NOT EXISTS idx_sub_pending ON submissions (status) WHERE status IN ('queued', 'running');
CREATE TABLE IF NOT EXISTS scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT, team_id TEXT NOT NULL, round_no INTEGER NOT NULL, category TEXT NOT NULL,
  points REAL NOT NULL, ref TEXT, auto INTEGER NOT NULL DEFAULT 1, note TEXT, by TEXT, at REAL
);
CREATE INDEX IF NOT EXISTS idx_scores_team ON scores (team_id, round_no);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL, subject TEXT, data TEXT,
  prev_hash TEXT, entry_hash TEXT
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TABLE IF NOT EXISTS tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT, team_id TEXT NOT NULL, kind TEXT NOT NULL, round_no INTEGER NOT NULL, at REAL, data TEXT
);
CREATE INDEX IF NOT EXISTS idx_tokens ON tokens (team_id, kind);
CREATE TABLE IF NOT EXISTS backchannel (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER NOT NULL, from_team TEXT NOT NULL, to_team TEXT NOT NULL, text TEXT NOT NULL, at REAL
);
CREATE TABLE IF NOT EXISTS whispers (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER NOT NULL, zone INTEGER NOT NULL, team_id TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'whisper', text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', at REAL  -- pending | published | rejected
);
CREATE TABLE IF NOT EXISTS test_runs (
  team_id TEXT NOT NULL, round_no INTEGER NOT NULL, modules TEXT NOT NULL, passed INTEGER, failed INTEGER, at REAL,
  PRIMARY KEY (team_id, round_no)
);
CREATE TABLE IF NOT EXISTS overrides (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER NOT NULL, team_id TEXT, test_id TEXT NOT NULL,
  forced INTEGER NOT NULL, reason TEXT NOT NULL, by TEXT, at REAL
);
CREATE TABLE IF NOT EXISTS reactor (
  event_id INTEGER NOT NULL, team_id TEXT NOT NULL, passed_rt REAL NOT NULL, PRIMARY KEY (event_id, team_id)
);
CREATE TABLE IF NOT EXISTS buzzers (
  round_no INTEGER NOT NULL, team_id TEXT NOT NULL, zone INTEGER NOT NULL, at REAL, rt REAL, PRIMARY KEY (team_id)
);
CREATE TABLE IF NOT EXISTS disputes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_no INTEGER, team_id TEXT, zone INTEGER, text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', ruling TEXT, logged_by TEXT, at REAL, ruled_by TEXT, ruled_at REAL
);
CREATE TABLE IF NOT EXISTS disciplinary_incidents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id TEXT NOT NULL,
  incident_no INTEGER NOT NULL,
  round_no INTEGER NOT NULL,
  description TEXT NOT NULL,
  action TEXT NOT NULL,
  penalty_points REAL,
  suspension_rounds INTEGER,
  suspension_start_round INTEGER,
  suspension_until_round INTEGER,
  logged_by TEXT NOT NULL,
  at REAL NOT NULL,
  UNIQUE(team_id, incident_no)
);
CREATE INDEX IF NOT EXISTS idx_incidents_team
ON disciplinary_incidents (team_id, incident_no);
-- the team state counts a team's `ship test` runs for the round: without this it would scan the whole log on every poll
CREATE INDEX IF NOT EXISTS idx_audit_actor_kind ON audit_log (actor, kind, ts);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- Contact details from the public registration page. Admin-only: no team, moderator or projector view reads this table.
CREATE TABLE IF NOT EXISTS registrations (
  team_id TEXT PRIMARY KEY, college TEXT NOT NULL DEFAULT '', college_1 TEXT NOT NULL DEFAULT '', college_2 TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '', emails TEXT NOT NULL DEFAULT '[]',
  zone_pref INTEGER, consent INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT 'web', created_at REAL NOT NULL
);
-- A team's code when it works in the browser instead of with the ship client. One row per file; the version moves on every save, every
-- patch that lands and every revert, so two writers (the team and a sabotage patch) can never overwrite each other silently.
CREATE TABLE IF NOT EXISTS workspaces (
  team_id TEXT NOT NULL, round_no INTEGER NOT NULL, opened_at REAL NOT NULL, saves INTEGER NOT NULL DEFAULT 0,
  last_saved_at REAL, last_submit_at REAL, language TEXT NOT NULL DEFAULT 'python', last_run_at REAL, PRIMARY KEY (team_id, round_no)
);
CREATE TABLE IF NOT EXISTS workspace_files (
  team_id TEXT NOT NULL, round_no INTEGER NOT NULL, path TEXT NOT NULL, content TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1, updated_at REAL NOT NULL, origin TEXT NOT NULL DEFAULT 'release',   -- release | edit | patch | revert
  PRIMARY KEY (team_id, round_no, path)
);
CREATE TABLE IF NOT EXISTS security_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, team_id TEXT NOT NULL, zone INTEGER, round_no INTEGER NOT NULL DEFAULT 0,
  kind TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', created_at REAL NOT NULL,
  dismissed_at REAL, dismissed_by TEXT
);
CREATE INDEX IF NOT EXISTS idx_security_team ON security_events (team_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_security_dismissed ON security_events (dismissed_at, created_at DESC);
"""


ADDED_COLUMNS = (
    ("teams", "withdrawn_round", "INTEGER"),
    ("submissions", "source", "TEXT NOT NULL DEFAULT 'laptop'"),
    ("event", "finale_paused_at", "REAL"),
    ("submissions", "language", "TEXT NOT NULL DEFAULT 'python'"),
    ("workspaces", "language", "TEXT NOT NULL DEFAULT 'python'"),
    ("workspaces", "last_run_at", "REAL"),
    ("registrations", "college_1", "TEXT NOT NULL DEFAULT ''"),
    ("registrations", "college_2", "TEXT NOT NULL DEFAULT ''"),
    ("teams", "verified_at", "REAL"),
    ("teams", "verified_by", "TEXT"),
    ("teams", "checked_in_at", "REAL"),
    ("teams", "checked_in_by", "TEXT"),
    ("teams", "suspended_until_round", "INTEGER"),
    ("disciplinary_incidents", "suspension_start_round", "INTEGER"),
    ("disciplinary_incidents", "suspension_until_round", "INTEGER"),
    ("audit_log", "prev_hash", "TEXT"),
    ("audit_log", "entry_hash", "TEXT"),
)


def dumps(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def loads(text, default=None):
    if text in (None, ""):
        return default
    return json.loads(text)


def compute_audit_hash(prev_hash, ts, actor, kind, subject, data_json):
    """Deterministic SHA-256 chain hash over canonical audit_log fields."""
    payload = {
        "prev_hash": prev_hash,
        "ts": ts,
        "actor": actor,
        "kind": kind,
        "subject": subject,
        "data": data_json,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class Database:
    def __init__(self, path, now=time.time):
        self.path = str(path)
        self.now = now
        self.lock = threading.RLock()
        self._depth = 0
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        busy_timeout_ms = self._pragma_int("SQLITE_BUSY_TIMEOUT_MS", 30000, 1000, 120000)
        synchronous = self._env("SQLITE_SYNCHRONOUS", "FULL" if self._env("CLOUD", "0") == "1" else "NORMAL").upper()
        if synchronous not in ("FULL", "NORMAL"):
            raise ValueError("AMONGUS_SQLITE_SYNCHRONOUS must be FULL or NORMAL.")
        wal_autocheckpoint = self._pragma_int("SQLITE_WAL_AUTOCHECKPOINT", 1000, 100, 100000)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None,
                                    timeout=busy_timeout_ms / 1000)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            journal = self.conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            if str(journal).lower() != "wal":
                self.conn.close()
                raise RuntimeError("SQLite could not enable WAL mode for %s (got %s). Use a local persistent filesystem." % (self.path, journal))
            self.conn.execute("PRAGMA synchronous=%s" % synchronous)
            self.conn.execute("PRAGMA busy_timeout=%d" % busy_timeout_ms)
            self.conn.execute("PRAGMA wal_autocheckpoint=%d" % wal_autocheckpoint)
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.ensure_schema()

    @staticmethod
    def _env(name, default):
        import os
        return os.environ.get("AMONGUS_" + name, str(default))

    @classmethod
    def _pragma_int(cls, name, default, minimum, maximum):
        try:
            value = int(cls._env(name, default))
        except (TypeError, ValueError):
            raise ValueError("AMONGUS_%s must be an integer." % name) from None
        if not minimum <= value <= maximum:
            raise ValueError("AMONGUS_%s must be between %d and %d." % (name, minimum, maximum))
        return value

    def diagnostics(self):
        """Low-cost diagnostics safe for a readiness check; never exposes paths or data."""
        with self.lock:
            return {
                "journal_mode": self.conn.execute("PRAGMA journal_mode").fetchone()[0],
                "synchronous": self.conn.execute("PRAGMA synchronous").fetchone()[0],
                "foreign_keys": bool(self.conn.execute("PRAGMA foreign_keys").fetchone()[0]),
                "quick_check": self.conn.execute("PRAGMA quick_check(1)").fetchone()[0],
            }

    def ensure_schema(self):
        """Create any table that is missing. Also run after a snapshot restore: a snapshot saved by an older build has no
        registrations or settings table, and restoring it replaces the whole database file."""
        with self.lock:
            self.conn.executescript(SCHEMA)
            self.conn.execute("INSERT OR IGNORE INTO event (id) VALUES (1)")
            # columns added after the first events: a database (or snapshot) from an older build gains them with their defaults
            for table, column, definition in ADDED_COLUMNS:
                have = {row[1] for row in self.conn.execute("PRAGMA table_info(%s)" % table)}
                if column not in have:
                    self.conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, definition))

    def execute(self, sql, params=()):
        with self.lock:
            return self.conn.execute(sql, params)

    def query(self, sql, params=()):
        with self.lock:
            return [dict(row) for row in self.conn.execute(sql, params).fetchall()]

    def one(self, sql, params=()):
        with self.lock:
            row = self.conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def scalar(self, sql, params=(), default=None):
        with self.lock:
            row = self.conn.execute(sql, params).fetchone()
            return row[0] if row and row[0] is not None else default

    @contextmanager
    def tx(self):
        """Atomic block; nested use joins the outer transaction."""
        with self.lock:
            if self._depth == 0:
                self.conn.execute("BEGIN IMMEDIATE")
            self._depth += 1
            try:
                yield self
            except BaseException:
                self._depth -= 1
                if self._depth == 0:
                    self.conn.execute("ROLLBACK")
                raise
            else:
                self._depth -= 1
                if self._depth == 0:
                    self.conn.execute("COMMIT")

    def audit(self, actor, kind, subject=None, data=None):
        with self.lock:
            row = self.conn.execute(
                "SELECT entry_hash FROM audit_log WHERE entry_hash IS NOT NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = row[0] if row else None
            ts = self.now()
            data_json = dumps(data) if data is not None else None
            entry_hash = compute_audit_hash(prev_hash, ts, actor, kind, subject, data_json)
            self.conn.execute(
                "INSERT INTO audit_log (ts, actor, kind, subject, data, prev_hash, entry_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ts, actor, kind, subject, data_json, prev_hash, entry_hash),
            )

    def verify_audit_chain(self, limit=None):
        """Verify SHA-256 linkage across chained audit_log rows (or the newest `limit` rows).
        Legacy rows written before hash-chaining (entry_hash IS NULL) are counted separately.
        """
        with self.lock:
            if limit is None:
                rows = self.conn.execute(
                    "SELECT id, ts, actor, kind, subject, data, prev_hash, entry_hash "
                    "FROM audit_log ORDER BY id ASC"
                ).fetchall()
            else:
                tail = self.conn.execute(
                    "SELECT id, ts, actor, kind, subject, data, prev_hash, entry_hash "
                    "FROM audit_log ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
                rows = list(reversed(tail))

        legacy_unhashed = 0
        checked = 0
        expected_prev = None
        seen_chain_start = False

        for row in rows:
            row_id, ts, actor, kind, subject, data_json, prev_hash, entry_hash = tuple(row)
            if entry_hash is None:
                if seen_chain_start:
                    return {
                        "valid": False,
                        "checked": checked,
                        "legacy_unhashed": legacy_unhashed,
                        "broken_id": row_id,
                        "reason": "unhashed row after chain started",
                    }
                legacy_unhashed += 1
                continue

            if not seen_chain_start:
                seen_chain_start = True
                if limit is None and prev_hash is not None:
                    return {
                        "valid": False,
                        "checked": checked,
                        "legacy_unhashed": legacy_unhashed,
                        "broken_id": row_id,
                        "reason": "chain genesis prev_hash is not null",
                    }
            elif prev_hash != expected_prev:
                return {
                    "valid": False,
                    "checked": checked,
                    "legacy_unhashed": legacy_unhashed,
                    "broken_id": row_id,
                    "reason": "prev_hash mismatch",
                }

            recomputed = compute_audit_hash(prev_hash, ts, actor, kind, subject, data_json)
            if entry_hash != recomputed:
                return {
                    "valid": False,
                    "checked": checked,
                    "legacy_unhashed": legacy_unhashed,
                    "broken_id": row_id,
                    "reason": "entry_hash mismatch",
                }
            expected_prev = entry_hash
            checked += 1

        return {
            "valid": True,
            "checked": checked,
            "legacy_unhashed": legacy_unhashed,
            "broken_id": None,
            "reason": None,
        }

    def backup(self, destination):
        """Consistent online copy: safe while the server is running."""
        target = sqlite3.connect(str(destination))
        try:
            with self.lock:
                self.conn.backup(target)
        finally:
            target.close()

    def close(self):
        with self.lock:
            self.conn.close()
