"""The organizer's pre-flight check: what would go wrong if the event started now, said before 140 people are in the room.

Every check answers "ok", "warn" (the event can run, someone should look) or "fail" (do not start). The quick checks only read;
`scorer_selftest` scores round 1 with the pack's own fixes in the real sandbox, which proves that uploads will be scored.
"""
import io
import shutil
import zipfile
from pathlib import Path

from . import config, patching

SAMPLE_PACK = Path(__file__).resolve().parents[2] / "pack"
DISK_WARN_BYTES, DISK_FAIL_BYTES = 2 * 1024 ** 3, 512 * 1024 ** 2


def _check(key, label, state, detail):
    return {"key": key, "label": label, "state": state, "detail": detail}


class PreflightMixin:
    standby_dir = None  # set by the app when AMONGUS_STANDBY_DIR names a second place for backups

    def preflight(self):
        ev = self.event()
        teams = self.db.query("SELECT id, zone, doctor FROM teams ORDER BY id")
        zones = sorted({t["zone"] for t in teams if t["zone"]})
        checks = [
            self._pf_runner(), self._pf_pack(), self._pf_passwords(), self._pf_disk(), self._pf_backup(),
            self._pf_teams(teams, ev), self._pf_signed_in(teams), self._pf_ready(teams), self._pf_moderators(zones), self._pf_clock(ev),
        ]
        states = [c["state"] for c in checks]
        return {"checks": checks, "overall": "fail" if "fail" in states else ("warn" if "warn" in states else "ok")}

    def _pf_runner(self):
        label = "Scoring sandbox"
        if self.runner_name == "docker":
            return _check("runner", label, "ok" if self.allow_uploads else "fail",
                          "Docker sandbox." if self.allow_uploads else "Uploads are switched off, so nothing a team sends is scored.")
        if self.runner_name == "lite":
            return _check("runner", label, "fail", "This is the showcase server. It runs no code and takes no uploads.")
        return _check("runner", label, "fail" if not self.allow_uploads else "warn",
                      "Team code runs on this machine without isolation. For an event, start with AMONGUS_RUNNER=docker.")

    def _pf_pack(self):
        sample = self.pack.path.resolve() == SAMPLE_PACK
        return _check("pack", "Content pack", "warn" if sample else "ok",
                      "This is the public sample pack: anyone can read its hidden tests. Set AMONGUS_PACK to a private one."
                      if sample else "A pack of your own.")

    def _pf_passwords(self):
        return _check("passwords", "Staff passwords", "fail" if self.demo else "ok",
                      "Demo mode: every staff password is the same well-known one." if self.demo else "Random, in secrets.json.")

    def _pf_disk(self):
        free = shutil.disk_usage(self.data_dir).free
        state = "fail" if free < DISK_FAIL_BYTES else ("warn" if free < DISK_WARN_BYTES else "ok")
        return _check("disk", "Disk space", state, "%.1f GB free." % (free / 1024 ** 3))

    def _pf_backup(self):
        label, status = "Backup", self.backup_status
        if status.get("error"):
            return _check("backup", label, "fail", "The last backup failed: %s" % status["error"])
        last = status.get("last")
        if not last or self.now() - last > 3 * config.BACKUP_SECONDS:
            return _check("backup", label, "warn", "No backup in the last %d minutes." % (3 * config.BACKUP_SECONDS // 60))
        if not self.standby_dir:
            return _check("backup", label, "warn", "Backups stay on this machine. Set AMONGUS_STANDBY_DIR to copy them to another.")
        return _check("backup", label, "ok", "Copied to the standby folder within the last %d seconds." % int(self.now() - last))

    def _pf_teams(self, teams, ev):
        unzoned = [t["id"] for t in teams if not t["zone"]]
        if not teams:
            return _check("roles", "Teams and roles", "fail", "No teams yet.")
        if not ev["roles_sealed"]:
            return _check("roles", "Teams and roles", "fail", "%d teams, roles not assigned yet." % len(teams))
        if unzoned:
            return _check("roles", "Teams and roles", "fail", "No zone or role: %s." % _some(unzoned))
        return _check("roles", "Teams and roles", "ok", "%d teams, roles sealed." % len(teams))

    def _pf_signed_in(self, teams):
        seen = {r["subject"] for r in self.db.query("SELECT DISTINCT subject FROM sessions WHERE kind = 'team' AND created_at > ?",
                                                    (self.now() - config.session_seconds(),))}
        missing = [t["id"] for t in teams if t["id"] not in seen]
        if not teams or missing:
            return _check("signed_in", "Teams signed in", "warn",
                          "%d of %d. Still to sign in: %s." % (len(teams) - len(missing), len(teams), _some(missing)) if teams else "No teams yet.")
        return _check("signed_in", "Teams signed in", "ok", "All %d." % len(teams))

    def _pf_ready(self, teams):
        from .db import loads

        bad = [t["id"] for t in teams if not (loads(t["doctor"], None) or {}).get("ok")]
        if not teams or bad:
            return _check("ready", "Editors and laptops ready", "warn",
                          "%d of %d passed. Not ready: %s." % (len(teams) - len(bad), len(teams), _some(bad)) if teams else "No teams yet.")
        return _check("ready", "Editors and laptops ready", "ok", "All %d." % len(teams))

    def _pf_moderators(self, zones):
        here = {r["zone"] for r in self.db.query("SELECT DISTINCT zone FROM sessions WHERE kind = 'staff' AND role = 'moderator' AND created_at > ?",
                                                 (self.now() - config.session_seconds(),))}
        missing = [z for z in zones if z not in here]
        if not zones or missing:
            return _check("moderators", "Moderators signed in", "warn",
                          "No desk open for zone %s." % ", ".join(map(str, missing)) if zones else "No zones yet.")
        return _check("moderators", "Moderators signed in", "ok", "All %d zones have a desk open." % len(zones))

    def _pf_clock(self, ev):
        if ev["time_scale"] != 1:
            return _check("clock", "Round clock", "warn", "Running at %g times real speed." % ev["time_scale"])
        if ev["status"] != "setup":
            return _check("clock", "Round clock", "warn", "The event has already started (round %d)." % ev["round_no"])
        return _check("clock", "Round clock", "ok", "Real time, not started.")

    def scorer_selftest(self):
        """Score round 1 with every fix from the pack applied. Every test must pass: anything else is the sandbox or the pack, not a team."""
        if self.runner_name == "lite":
            return {"ok": False, "detail": "The showcase server runs no code."}
        number = self.pack.rounds()[0]
        started = self.now()
        try:
            archive = zipfile.ZipFile(io.BytesIO(self.pack.release_zip(number)))
            release = {name: archive.read(name) for name in self.pack.editable}
            fixes = [(bug["id"], (self.pack.path / bug["fix"]).read_text(encoding="utf-8")) for bug in self.pack.organic(number)]
            changed, _results = patching.apply_diffs(release, release, fixes, self.pack.editable)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as upload:
                for name in self.pack.editable:
                    upload.writestr(name, changed.get(name, release[name]))
            result = self.scorer(number, buffer.getvalue())
        except Exception as error:  # the organizer needs to read whatever Docker or the pack said
            return {"ok": False, "detail": "Scoring failed: %s" % str(error)[:300]}
        passed, failed = len(result.get("passed", [])), len(result.get("failed", []))
        ok = passed > 0 and failed == 0
        detail = "Round %d with every fix applied: %d tests pass, %d fail, in %.0f s." % (number, passed, failed, self.now() - started)
        if not ok:
            detail += " All of them should pass: check the sandbox image and the pack."
        self.db.audit("admin", "scorer_selftest", None, {"ok": ok})
        return {"ok": ok, "detail": detail}


def _some(ids, limit=8):
    return ", ".join(ids[:limit]) + (" and %d more" % (len(ids) - limit) if len(ids) > limit else "")
