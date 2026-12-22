"""Publish an event backup that can be opened on a different server."""
import hashlib
import hmac
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from .db import dumps
from .sandbox import MAX_ZIP_BYTES

BACKUP_NAME = "event-latest.sqlite"
PENDING = "('queued', 'running', 'late')"


class RecoveryError(Exception):
    """The backup cannot be used for a complete recovery."""


def _identity(pack, signing_key):
    manifests = {language: pack.lang(language).manifest for language in pack.languages()}
    return (
        hashlib.sha256(json.dumps(manifests, sort_keys=True).encode()).hexdigest(),
        hashlib.sha256(signing_key.encode("utf-8")).hexdigest(),
    )


def _submission_bytes(root, row):
    path = Path(row["path"]).resolve()
    if not path.is_relative_to(root):
        raise RecoveryError("Backup submission %d is outside the event data directory." % row["id"])
    try:
        with path.open("rb") as submission:
            data = submission.read(MAX_ZIP_BYTES + 1)
    except OSError as error:
        raise RecoveryError("Backup could not read pending submission %d." % row["id"]) from error
    if len(data) > MAX_ZIP_BYTES or not hmac.compare_digest(hashlib.sha256(data).hexdigest(), row["sha256"]):
        raise RecoveryError("Backup submission %d does not match its recorded checksum." % row["id"])
    return data


def write_backup(game, destination):
    """Take one consistent database copy and add the uploads that may still need scoring."""
    with game.db.lock:
        captured = game.now()
        game._prune_sessions()
        game.db.backup(destination)

    with closing(sqlite3.connect(destination)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=DELETE")
        with connection:
            connection.execute("CREATE TABLE backup_info (version INTEGER, captured REAL, pack_id TEXT, key_id TEXT)")
            connection.execute("INSERT INTO backup_info VALUES (1, ?, ?, ?)", (captured, *_identity(game.pack, game.hmac_key)))
            connection.execute("CREATE TABLE backup_uploads (id INTEGER PRIMARY KEY, archive BLOB NOT NULL)")
            root = (game.data_dir / "submissions").resolve()
            for row in connection.execute("SELECT id, path, sha256 FROM submissions WHERE status IN " + PENDING):
                connection.execute("INSERT INTO backup_uploads VALUES (?, ?)", (row["id"], _submission_bytes(root, row)))


def publish_backup(source, directory):
    """Replace the previous backup only after the finished copy reaches the destination."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=directory, prefix=".event-", suffix=".sqlite", delete=False) as temporary:
        staged = Path(temporary.name)
    try:
        with source.open("rb") as backup, staged.open("wb") as target:
            shutil.copyfileobj(backup, target)
            target.flush()
            os.fsync(target.fileno())
        staged.replace(directory / BACKUP_NAME)
    finally:
        staged.unlink(missing_ok=True)


def recover_event(backup, destination, secrets_file, pack, *, now, keep_sessions=False):
    """Prepare a new data directory, ready for the organizer to start and inspect."""
    backup = Path(backup).resolve()
    destination = Path(destination).resolve()
    if destination.exists():
        raise RecoveryError("Choose a new data directory for the recovered event.")
    try:
        secrets = json.loads(Path(secrets_file).read_text(encoding="utf-8"))
        signing_key = secrets["hmac_key"]
        if not isinstance(signing_key, str) or not signing_key:
            raise ValueError
        pack_id, key_id = _identity(pack, signing_key)
        if not isinstance(secrets["staff"], dict) or not secrets["staff"]:
            raise ValueError
    except (KeyError, TypeError, ValueError) as error:
        raise RecoveryError("Supply the original event secrets file.") from error

    with TemporaryDirectory(dir=destination.parent, prefix=".recover-") as temporary:
        stage = Path(temporary) / "event"
        stage.mkdir(mode=0o700)
        recovered = stage / "event.sqlite"
        try:
            with closing(sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)) as source:
                with closing(sqlite3.connect(recovered)) as connection:
                    source.backup(connection)
                    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise sqlite3.DatabaseError("integrity check failed")
        except sqlite3.DatabaseError as error:
            raise RecoveryError("The backup file is damaged or missing. Use the other copy: the standby folder's or the primary's backups folder.") from error

        with closing(sqlite3.connect(recovered)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA journal_mode=DELETE")
            metadata = connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='backup_info'").fetchone()
            if not metadata:
                raise RecoveryError("This copy predates portable backups. Use a backup made by the updated server.")
            info = connection.execute("SELECT * FROM backup_info").fetchone()
            if not info or info["version"] != 1:
                raise RecoveryError("The event backup format is unsupported.")
            if not hmac.compare_digest(info["pack_id"], pack_id):
                raise RecoveryError("Use the content pack that was running on the primary server.")
            if not hmac.compare_digest(info["key_id"], key_id):
                raise RecoveryError("Use the secrets file from the primary server.")
            with connection:
                restored = _restore_submissions(connection, stage, destination)
                connection.execute("UPDATE event SET paused_at = ? WHERE status = 'running' AND paused_at IS NULL",
                                   (info["captured"],))
                if not keep_sessions:
                    connection.execute("DELETE FROM sessions")
                connection.execute("DROP TABLE backup_uploads")
                connection.execute("DROP TABLE backup_info")
                connection.execute("INSERT INTO audit_log (ts, actor, kind, data) VALUES (?, 'system', 'standby_recovered', ?)",
                                   (now(), dumps({"captured": info["captured"], "pending_uploads": restored,
                                                  "sessions_cleared": not keep_sessions})))
            connection.execute("VACUUM")
        recovered.chmod(0o600)
        with os.fdopen(os.open(stage / "secrets.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
            json.dump(secrets, out)
        if destination.exists():
            raise RecoveryError("Choose a new data directory for the recovered event.")
        stage.rename(destination)
    return restored


def _restore_submissions(connection, stage, destination):
    restored = 0
    uploads = stage / "submissions"
    uploads.mkdir(mode=0o700)
    rows = connection.execute(
        "SELECT submissions.id, sha256, archive FROM submissions LEFT JOIN backup_uploads USING (id) WHERE status IN " + PENDING)
    for row in rows:
        data = row["archive"]
        if not data or len(data) > MAX_ZIP_BYTES or not hmac.compare_digest(hashlib.sha256(data).hexdigest(), row["sha256"]):
            raise RecoveryError("Backup is missing or has a damaged archive for submission %d." % row["id"])
        relative = Path("submissions") / ("%d.zip" % row["id"])
        (stage / relative).write_bytes(data)
        connection.execute("UPDATE submissions SET path = ? WHERE id = ?", (str(destination / relative), row["id"]))
        restored += 1
    return restored
