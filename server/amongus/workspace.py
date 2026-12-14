"""The browser workspace: a team's code kept on the server, so a team can fix Orbit Mart without the ship client.

It is one more CLIENT of the game functions the ship CLI already uses, never a second rulebook:

  * the release it starts from is `ship_release`'s zip, and the visible tests it runs are the ones `ship test` runs;
  * sabotage reaches it the way it reaches a laptop (`ship_pending`'s events, applied with `git apply --3way`, reported through
    `ship_applied`), so replays, clues, forensics and the moderator console see the same deliveries;
  * a submission is the zip of the editable files that `ship submit` would send, scored by the same scorer;
  * `ship watch` uploads at the hard stop, so the server does too: a team that forgets to press Submit does not score zero.

A team is a "browser team" for a round once it opens its workspace. From then on the server applies its patches, and `ship_pending`
hands a ship client nothing, so a patch can never land twice. Opening the workspace after some patches were delivered to a laptop
re-delivers them to the fresh copy: switching client is not a way out of a sabotage.

Code never runs here. The visible tests run in the team's own browser; the hidden tests run in the scorer's sandbox.
"""
import hashlib
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

from . import config, patching
from .engine import CREW, GameError

ZIP_STAMP = (2026, 1, 1, 0, 0, 0)  # a fixed timestamp makes the same code the same bytes, so a repeat submission is recognised


def _module(path):
    return path.rsplit("/", 1)[-1].rsplit(".", 1)[0]


class WorkspaceMixin:
    # ------------------------------------------------------------------------------------ switches and release data
    @property
    def workspace_enabled(self):
        """On unless AMONGUS_WORKSPACE=0. A lite showcase has it too: a visitor can edit, run the visible tests in the browser and be
        sabotaged by the bots, while uploads stay off there, so the server never executes (or scores) what a visitor writes."""
        return config.env("WORKSPACE", "1") == "1"

    def _ws_require(self):
        if not self.workspace_enabled:
            raise GameError("The browser workspace is not available on this server.", 404)

    def _ws_release(self, number):
        """Every file of the round's release zip, as bytes."""
        cache = self.__dict__.setdefault("_ws_release_cache", {})
        if number not in cache:
            archive = zipfile.ZipFile(io.BytesIO(self.pack.release_zip(number)))
            cache[number] = {info.filename: archive.read(info) for info in archive.infolist() if not info.is_dir()}
        return cache[number]

    def _ws_editable_bytes(self, number):
        release = self._ws_release(number)
        return {path: release[path] for path in self.pack.editable if path in release}

    def _ws_executor(self):
        pool = self.__dict__.get("_ws_pool")
        if pool is None:
            pool = self.__dict__["_ws_pool"] = ThreadPoolExecutor(max_workers=max(2, config.workers() // 2), thread_name_prefix="workspace")
        return pool

    def ws_shutdown(self):
        pool = self.__dict__.get("_ws_pool")
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    def ws_active(self, team_id, number):
        """Does this team work in the browser this round?"""
        return bool(number) and bool(self.db.one("SELECT 1 FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number)))

    def ws_summary(self, team_id):
        """What the team state says about the workspace: enough to know when to refetch it. Role-free, like the rest of that payload."""
        ev = self.event()
        number = ev["round_no"]
        if not self.workspace_enabled:
            return {"enabled": False, "open": False, "rev": 0}
        rev = self.db.scalar("SELECT SUM(version) FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number), default=0) if number else 0
        return {"enabled": True, "open": bool(rev), "rev": rev}

    def _ws_locked(self, ev):
        return ev["status"] != "running" or self.rt(ev) >= config.HARD_STOP + config.WEB_SAVE_GRACE

    # ------------------------------------------------------------------------------------ the team's own endpoints
    def ws_kit(self):
        """What the in-browser test runner needs and is the same for every team: the visible tests, conftest and pytest.ini of the round."""
        self._ws_require()
        ev, _rt = self._running()
        number = ev["round_no"]
        release = self._ws_release(number)
        editable = set(self.pack.editable)
        files = {name: data.decode("utf-8") for name, data in release.items() if name not in editable and name != "README.md"}
        digest = hashlib.sha256(self.pack.release_zip(number)).hexdigest()
        return {"round": number, "etag": digest[:16], "files": files, "module_map": self.pack.module_map, "editable": list(self.pack.editable),
                "visible_ids": list(self.pack.round(number)["visible_ids"])}

    def ws_open(self, team_id):
        """Start (or resume) the team's workspace for the running round, seeded from the release."""
        self._ws_require()
        self.team(team_id)
        ev, _rt = self._running()
        number = ev["round_no"]
        if self._ws_locked(ev):
            raise GameError("The round is locked: hands off the keyboard.", 423)
        if not self.ws_active(team_id, number):
            files = self._ws_editable_bytes(number)
            with self.db.tx():
                if not self.ws_active(team_id, number):
                    stamp = self.now()
                    self.db.execute("INSERT INTO workspaces (team_id, round_no, opened_at) VALUES (?, ?, ?)", (team_id, number, stamp))
                    for path, data in files.items():
                        self.db.execute("INSERT INTO workspace_files (team_id, round_no, path, content, version, updated_at, origin) VALUES (?, ?, ?, ?, 1, ?, 'release')",
                                        (team_id, number, path, data.decode("utf-8"), stamp))
                    # Patches a laptop already took are delivered again to this fresh copy: changing client is no escape from sabotage.
                    self.db.execute("DELETE FROM deliveries WHERE team_id = ? AND event_id IN (SELECT id FROM sabotage_events WHERE round_no = ?)", (team_id, number))
                    self.db.audit(team_id, "workspace_open", str(number))
            self.touch()
        return self.ws_view(team_id)

    def ws_view(self, team_id):
        ev = self.event()
        number = ev["round_no"]
        base = {"enabled": self.workspace_enabled, "now": self.now(), "status": ev["status"], "round": number}
        if not self.workspace_enabled:
            return {**base, "open": False, "rev": 0}
        locked = self._ws_locked(ev)
        row = self.db.one("SELECT * FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number)) if number else None
        if not row:
            return {**base, "open": False, "rev": 0, "locked": locked, "available": ev["status"] == "running" and not locked}
        release = self._ws_release(number)
        files = []
        for path in self.pack.editable:
            record = self.db.one("SELECT content, version, origin, updated_at FROM workspace_files WHERE team_id = ? AND round_no = ? AND path = ?", (team_id, number, path))
            if not record:
                continue
            files.append({"path": path, "module": _module(path), "content": record["content"], "version": record["version"], "origin": record["origin"],
                          "changed": record["content"].encode("utf-8") != release.get(path), "updated_at": record["updated_at"]})
        patches = []
        for delivery in self.db.query("SELECT d.event_id, d.status, d.detail, d.at, e.window, e.kind, e.diff, e.patch_id FROM deliveries d JOIN sabotage_events e ON e.id = d.event_id "
                                      "WHERE d.team_id = ? AND e.round_no = ? ORDER BY d.at, d.event_id", (team_id, number)):
            diff = delivery["diff"] or self.pack.patch_bytes(number, delivery["patch_id"]).decode("utf-8")
            patches.append({"event": delivery["event_id"], "window": delivery["window"], "kind": delivery["kind"], "status": delivery["status"],
                            "detail": delivery["detail"] or "", "at": delivery["at"], "files": patching.patch_paths(diff), "diff": diff})
        last = self.db.one("SELECT id FROM submissions WHERE team_id = ? AND round_no = ? ORDER BY id DESC LIMIT 1", (team_id, number))
        return {**base, "open": True, "locked": locked, "rev": sum(f["version"] for f in files), "files": files, "patches": patches,
                "submission": self.submission_status(team_id, last["id"]) if last else None,
                "limits": {"max_file_bytes": config.WEB_MAX_FILE_BYTES, "save_grace": config.WEB_SAVE_GRACE, "submit_cooldown": config.WEB_SUBMIT_COOLDOWN},
                "uploads": self.allow_uploads, "hard_stop": config.HARD_STOP}

    def _ws_save_throttle(self, team_id, stamp):
        saves = self.__dict__.setdefault("_ws_saves", {})
        recent = [t for t in saves.get(team_id, []) if stamp - t < 60]
        if len(recent) >= config.WEB_SAVES_PER_MINUTE:
            raise GameError("Saving too fast. Wait a moment.", 429)
        recent.append(stamp)
        saves[team_id] = recent

    def ws_save(self, team_id, path, content, base_version):
        """Save one file. base_version is the version the editor loaded; if the file moved since (a patch landed, a teammate saved)
        the answer is 409 with the current copy, and nothing is overwritten."""
        self._ws_require()
        ev, rt = self._running()
        number = ev["round_no"]
        if rt >= config.HARD_STOP + config.WEB_SAVE_GRACE:
            raise GameError("Hands off the keyboard: the round is locked.", 423)
        if path not in self.pack.editable:
            raise GameError("Only these files can be edited: " + ", ".join(self.pack.editable))
        if not isinstance(content, str) or "\x00" in content:
            raise GameError("A source file must be text.")
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        if len(content.encode("utf-8")) > config.WEB_MAX_FILE_BYTES:
            raise GameError("That file is larger than %d KB." % (config.WEB_MAX_FILE_BYTES // 1024), 413)
        try:
            base_version = int(base_version)
        except (TypeError, ValueError):
            raise GameError("Send the version you loaded.")
        stamp = self.now()
        self._ws_save_throttle(team_id, stamp)
        with self.db.tx():
            row = self.db.one("SELECT content, version FROM workspace_files WHERE team_id = ? AND round_no = ? AND path = ?", (team_id, number, path))
            if not row:
                raise GameError("Open your workspace first.", 409)
            if row["version"] != base_version:
                raise GameError("This file changed while you were editing it: a patch landed or another screen saved it.", 409,
                                {"current": {"path": path, "content": row["content"], "version": row["version"]}})
            if row["content"] == content:
                return {"version": row["version"], "saved_at": stamp, "unchanged": True}
            version = row["version"] + 1
            self.db.execute("UPDATE workspace_files SET content = ?, version = ?, updated_at = ?, origin = 'edit' WHERE team_id = ? AND round_no = ? AND path = ?",
                            (content, version, stamp, team_id, number, path))
            self.db.execute("UPDATE workspaces SET saves = saves + 1, last_saved_at = ? WHERE team_id = ? AND round_no = ?", (stamp, team_id, number))
        return {"version": version, "saved_at": stamp}  # no touch(): a save is private, and 70 teams saving must not wake 70 screens

    def ws_revert_file(self, team_id, number, path):
        """The Revert Token's effect on a browser workspace: the file goes back to the release, edits and patches alike (like
        `git checkout HEAD -- file` on a laptop)."""
        if not self.workspace_enabled or not self.ws_active(team_id, number):
            return False
        data = self._ws_release(number).get(path)
        if data is None:
            return False
        with self.db.tx():
            self.db.execute("UPDATE workspace_files SET content = ?, version = version + 1, updated_at = ?, origin = 'revert' WHERE team_id = ? AND round_no = ? AND path = ?",
                            (data.decode("utf-8"), self.now(), team_id, number, path))
        return True

    def ws_zip(self, team_id, number):
        """The zip `ship submit` would send: the editable files only, byte-for-byte the same for the same code."""
        contents = {row["path"]: row["content"] for row in self.db.query("SELECT path, content FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
        if not contents:
            raise GameError("Open your workspace first.", 409)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in self.pack.editable:
                if path in contents:
                    info = zipfile.ZipInfo(path, date_time=ZIP_STAMP)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(info, contents[path])
        return buffer.getvalue()

    def ws_report(self, team_id, modules):
        """The visible-test results the browser got (the moderator console and the Mission panel read them, as with `ship test`)."""
        self._ws_require()
        self.ship_test_report(team_id, modules)
        return {"ok": True}

    def ws_submit(self, team_id, kind="manual"):
        self._ws_require()
        ev, rt = self._running()
        number = ev["round_no"]
        if rt >= config.HARD_STOP + config.WEB_SAVE_GRACE:
            raise GameError("The round is locked: your workspace was uploaded at the hard stop.", 423)
        if not self.ws_active(team_id, number):
            raise GameError("Open your workspace first.", 409)
        data = self.ws_zip(team_id, number)
        sha = hashlib.sha256(data).hexdigest()
        same = self.db.one("SELECT id, status, late FROM submissions WHERE team_id = ? AND round_no = ? AND sha256 = ? AND status IN ('queued', 'running', 'scored') ORDER BY id DESC LIMIT 1",
                           (team_id, number, sha))
        if same:
            return {"id": same["id"], "status": same["status"], "late": bool(same["late"]), "repeated": True}
        row = self.db.one("SELECT last_submit_at FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number))
        stamp = self.now()
        wait = (row["last_submit_at"] or 0) + config.WEB_SUBMIT_COOLDOWN - stamp
        if wait > 0:
            raise GameError("Give the sandbox a moment: you can submit again in %d seconds." % (int(wait) + 1), 429, {"retry_in": int(wait) + 1})
        reply = self.ship_submit(team_id, data, kind="final" if kind == "final" else "manual")
        self.db.execute("UPDATE workspaces SET last_submit_at = ? WHERE team_id = ? AND round_no = ?", (stamp, team_id, number))
        self.ship_event(team_id, "web_submit", {"id": reply["id"], "bytes": len(data)})
        return {**reply, "repeated": False}

    def ws_reactor(self, team_id):
        """`ship reactor` for a browser team: the server sends the team's own workspace to the check."""
        self._ws_require()
        ev, _rt = self._running()
        return self.ship_reactor_check(team_id, self.ws_zip(team_id, ev["round_no"]))

    # ------------------------------------------------------------------------------------ the server plays the ship client
    def ws_tick(self):
        """About once a second: land released sabotage patches in browser workspaces and, after the hard stop, upload every browser
        workspace. Idempotent, and it holds no lock while git works."""
        if not self.workspace_enabled:
            return 0
        ev = self.event()
        if ev["status"] != "running":
            return 0
        number = ev["round_no"]
        if not self.db.scalar("SELECT 1 FROM workspaces WHERE round_no = ? LIMIT 1", (number,)):
            return 0
        landed = self._ws_apply_round(number)
        if self.rt(ev) >= config.HARD_STOP + config.WEB_FINAL_DELAY:
            self._ws_final_round(number)
        return landed

    def _ws_apply_round(self, number):
        crews = self.db.query("SELECT w.team_id AS id FROM workspaces w JOIN teams t ON t.id = w.team_id "
                              "WHERE w.round_no = ? AND t.status = 'active' AND t.role IN ('crewmate', 'detective')", (number,))
        waiting = [row["id"] for row in crews if self._pending_events(self.team(row["id"]), number)]
        if not waiting:
            return 0
        pool = self._ws_executor()
        futures = [pool.submit(self._ws_apply_team, team_id, number) for team_id in waiting]
        landed = 0
        for future in futures:
            try:
                landed += future.result()
            except patching.GitMissing as error:
                if not self.__dict__.get("_ws_warned"):
                    self.__dict__["_ws_warned"] = True
                    print("workspace patches wait: %s" % error)
            except Exception as error:  # one team's failure must not stop the others
                print("workspace patch error:", repr(error))
        return landed

    def _event_diff(self, event, number):
        return event["diff"] if event["diff"] else self.pack.patch_bytes(number, event["patch_id"]).decode("utf-8")

    def _ws_apply_team(self, team_id, number):
        editable = self.pack.editable
        release = self._ws_editable_bytes(number)
        for _attempt in range(3):
            events = self._pending_events(self.team(team_id), number)
            if not events:
                return 0
            rows = {row["path"]: row for row in self.db.query("SELECT path, content, version FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
            if not rows:
                return 0
            diffs = [(event["id"], self._event_diff(event, number)) for event in events]
            touched = {path for _key, diff in diffs for path in patching.patch_paths(diff) if path in rows}
            changed, results = patching.apply_diffs(release, {path: row["content"].encode("utf-8") for path, row in rows.items()}, diffs, editable)
            with self.db.tx():
                latest = {row["path"]: row["version"] for row in self.db.query("SELECT path, version FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
                if any(latest.get(path) != rows[path]["version"] for path in touched):
                    continue  # the team saved one of those files while git worked: run it again on the new text
                stamp = self.now()
                for path, data in changed.items():
                    self.db.execute("UPDATE workspace_files SET content = ?, version = version + 1, updated_at = ?, origin = 'patch' WHERE team_id = ? AND round_no = ? AND path = ?",
                                    (data.decode("utf-8"), stamp, team_id, number, path))
                for event_id, status, detail in results:
                    self.ship_applied(team_id, event_id, status, detail)
                self.db.audit(team_id, "workspace_patches", str(number), {"events": [[key, status] for key, status, _detail in results]})
            return len(results)
        return 0

    def _ws_final_round(self, number):
        """`ship watch` uploads at the hard stop; for a browser team the server does it, once."""
        key = "ws_final_%d" % number
        if self.setting(key):
            return 0
        sent = 0
        for row in self.db.query("SELECT team_id FROM workspaces WHERE round_no = ? ORDER BY team_id", (number,)):
            try:
                self.ship_submit(row["team_id"], self.ws_zip(row["team_id"], number), kind="final")
                sent += 1
            except GameError as error:
                self.db.audit("system", "workspace_final_skipped", row["team_id"], {"why": error.message})
                if error.status == 403:  # uploads are switched off: no team will be accepted this round
                    break
        self.set_setting(key, "1")
        self.db.audit("system", "workspace_final", str(number), {"teams": sent})
        return sent


__all__ = ["WorkspaceMixin", "CREW"]
