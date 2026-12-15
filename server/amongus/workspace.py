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

Code never runs here for Python: its visible tests run in the team's own browser and its hidden tests in the scorer's sandbox.
A team can also pick Java (or another compiled language the pack has) when it opens its workspace. A browser cannot compile those,
so their Run code goes to the server, which runs the round's VISIBLE tests in the same sandbox as the scorer (`ws_run`), never the
hidden ones. Everything else (patches, submit, revert, the Reactor) is the same game in the team's language: bug and patch ids and
test ids are shared by every language, so scoring never needs to know which one a team chose.
"""
import hashlib
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

import threading
import time

from . import config, langs, patching
from .engine import CREW, GameError
from .pack import PackError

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

    def ws_languages(self):
        return [{"id": name, "label": langs.label(name), "compiled": langs.is_compiled(name)} for name in self.pack.languages()]

    def _ws_lang_pack(self, language):
        try:
            return self.pack.lang(language or self.pack.language)
        except PackError:
            raise GameError("This server has no %s version of the code." % langs.label(language), 404)

    def ws_language(self, team_id, number):
        """The language of the team's workspace in this round (the pack's own language when it has none)."""
        row = self.db.one("SELECT language FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number)) if number else None
        return row["language"] if row and row["language"] else self.pack.language

    def _ws_pack(self, team_id, number):
        return self._ws_lang_pack(self.ws_language(team_id, number))

    def _ws_release(self, number, language=None):
        """Every file of the round's release zip in that language, as bytes."""
        lang_pack = self._ws_lang_pack(language)
        cache = self.__dict__.setdefault("_ws_release_cache", {})
        key = (lang_pack.language, number)
        if key not in cache:
            archive = zipfile.ZipFile(io.BytesIO(lang_pack.release_zip(number)))
            cache[key] = {info.filename: archive.read(info) for info in archive.infolist() if not info.is_dir()}
        return cache[key]

    def _ws_editable_bytes(self, number, language=None):
        release = self._ws_release(number, language)
        return {path: release[path] for path in self._ws_lang_pack(language).editable if path in release}

    def _ws_executor(self):
        pool = self.__dict__.get("_ws_pool")
        if pool is None:
            pool = self.__dict__["_ws_pool"] = ThreadPoolExecutor(max_workers=max(2, config.workers() // 2), thread_name_prefix="workspace")
        return pool

    def ws_shutdown(self):
        for key in ("_ws_pool", "_ws_run_executor"):
            pool = self.__dict__.get(key)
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
    def ws_kit(self, language=None):
        """What the in-browser test runner needs and is the same for every team of a language: the visible tests, conftest and pytest.ini
        of the round (for a compiled language, the visible tests and the test kit to read; the server runs them)."""
        self._ws_require()
        ev, _rt = self._running()
        number = ev["round_no"]
        lang_pack = self._ws_lang_pack(language)
        release = self._ws_release(number, lang_pack.language)
        editable = set(lang_pack.editable)
        files = {name: data.decode("utf-8") for name, data in release.items() if name not in editable and name != "README.md"}
        digest = hashlib.sha256(lang_pack.release_zip(number)).hexdigest()
        names = {}
        if lang_pack.translator:  # the file each canonical test id lives in, in this language
            for canon in lang_pack.round(number)["visible_ids"]:
                native = lang_pack.translator.native(canon)
                if native:
                    names[canon] = native.split("::")[0] + langs_ext(lang_pack)
        return {"round": number, "etag": digest[:16], "files": files, "module_map": lang_pack.module_map, "editable": list(lang_pack.editable),
                "visible_ids": list(lang_pack.round(number)["visible_ids"]), "language": lang_pack.language,
                "runs_on": "server" if langs.is_compiled(lang_pack.language) else "browser", "test_files": names}

    def ws_open(self, team_id, language=None):
        """Start (or resume) the team's workspace for the running round, seeded from the release in the team's chosen language.

        The language is chosen once a round. Until the team saves its first edit it may pick again: the copy is rebuilt from the other
        language's release and every patch that already landed is delivered again, so changing language is no way out of a sabotage."""
        self._ws_require()
        self.team(team_id)
        ev, _rt = self._running()
        number = ev["round_no"]
        if self._ws_locked(ev):
            raise GameError("The round is locked: hands off the keyboard.", 423)
        if language is None:
            language = self.ws_language(team_id, number) if self.ws_active(team_id, number) else self._ws_default_language(team_id, number)
        if language not in self.pack.languages():
            raise GameError("This server has no %s version of the code." % langs.label(language), 404)
        if self.ws_active(team_id, number) and self.ws_language(team_id, number) != language:
            row = self.db.one("SELECT saves FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number))
            if row and row["saves"]:
                raise GameError("Your team already edited this round's %s code. You can pick another language next round." % langs.label(self.ws_language(team_id, number)), 409)
            with self.db.tx():
                self.db.execute("DELETE FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))
                self.db.execute("DELETE FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number))
                self.db.audit(team_id, "workspace_language", str(number), {"language": language})
        if not self.ws_active(team_id, number):
            files = self._ws_editable_bytes(number, language)
            with self.db.tx():
                if not self.ws_active(team_id, number):
                    stamp = self.now()
                    self.db.execute("INSERT INTO workspaces (team_id, round_no, opened_at, language) VALUES (?, ?, ?, ?)", (team_id, number, stamp, language))
                    for path, data in files.items():
                        self.db.execute("INSERT INTO workspace_files (team_id, round_no, path, content, version, updated_at, origin) VALUES (?, ?, ?, ?, 1, ?, 'release')",
                                        (team_id, number, path, data.decode("utf-8"), stamp))
                    # Patches a laptop already took are delivered again to this fresh copy: changing client is no escape from sabotage.
                    self.db.execute("DELETE FROM deliveries WHERE team_id = ? AND event_id IN (SELECT id FROM sabotage_events WHERE round_no = ?)", (team_id, number))
                    self.db.audit(team_id, "workspace_open", str(number))
            self.touch()
        return self.ws_view(team_id)

    def _ws_default_language(self, team_id, number):
        """The language the team used last (a team that chose Java in round 1 starts round 2 in Java)."""
        row = self.db.one("SELECT language FROM workspaces WHERE team_id = ? AND round_no < ? ORDER BY round_no DESC LIMIT 1", (team_id, number or 0))
        return row["language"] if row and row["language"] in self.pack.languages() else self.pack.language

    def ws_view(self, team_id):
        ev = self.event()
        number = ev["round_no"]
        row = self.db.one("SELECT language, saves FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number)) if number else None
        language = (row["language"] or self.pack.language) if row else self._ws_default_language(team_id, number)
        base = {"enabled": self.workspace_enabled, "now": self.now(), "status": ev["status"], "round": number,
                "languages": self.ws_languages(), "language": language, "code_runs": self.code_runs_enabled}
        if not self.workspace_enabled:
            return {**base, "open": False, "rev": 0}
        locked = self._ws_locked(ev)
        if not row:
            return {**base, "open": False, "rev": 0, "locked": locked, "available": ev["status"] == "running" and not locked}
        lang_pack = self._ws_lang_pack(language)
        release = self._ws_release(number, language)
        module_of = {path: module for module, path in (lang_pack.manifest.get("modules") or {}).items()}
        records = {r["path"]: r for r in self.db.query(
            "SELECT path, content, version, origin, updated_at FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
        files = []
        for path in lang_pack.editable:  # preserve the pack's order and editable-file boundary
            record = records.get(path)
            if not record:
                continue
            files.append({"path": path, "module": module_of.get(path) or _module(path), "content": record["content"], "version": record["version"], "origin": record["origin"],
                          "changed": record["content"].encode("utf-8") != release.get(path), "updated_at": record["updated_at"]})
        patches = []
        for delivery in self.db.query("SELECT d.event_id, d.status, d.detail, d.at, e.window, e.kind, e.diff, e.patch_id FROM deliveries d JOIN sabotage_events e ON e.id = d.event_id "
                                      "WHERE d.team_id = ? AND e.round_no = ? ORDER BY d.at, d.event_id", (team_id, number)):
            diff = self._event_diff(delivery, number, language)
            patches.append({"event": delivery["event_id"], "window": delivery["window"], "kind": delivery["kind"], "status": delivery["status"],
                            "detail": delivery["detail"] or "", "at": delivery["at"], "files": patching.patch_paths(diff), "diff": diff})
        last = self.db.one("SELECT id FROM submissions WHERE team_id = ? AND round_no = ? ORDER BY id DESC LIMIT 1", (team_id, number))
        can_switch = not row["saves"]
        return {**base, "open": True, "locked": locked, "rev": sum(f["version"] for f in files), "files": files, "patches": patches,
                "can_switch": can_switch, "runs_on": "server" if langs.is_compiled(language) else "browser",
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
        editable = self._ws_pack(team_id, number).editable
        if path not in editable:
            raise GameError("Only these files can be edited: " + ", ".join(editable))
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
        data = self._ws_release(number, self.ws_language(team_id, number)).get(path)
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
            for path in self._ws_pack(team_id, number).editable:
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
        reply = self.ship_submit(team_id, data, kind="final" if kind == "final" else "manual", language=self.ws_language(team_id, number))
        self.db.execute("UPDATE workspaces SET last_submit_at = ? WHERE team_id = ? AND round_no = ?", (stamp, team_id, number))
        self.ship_event(team_id, "web_submit", {"id": reply["id"], "bytes": len(data)})
        return {**reply, "repeated": False}

    def ws_reactor(self, team_id):
        """`ship reactor` for a browser team: the server sends the team's own workspace to the check."""
        self._ws_require()
        ev, _rt = self._running()
        number = ev["round_no"]
        return self.ship_reactor_check(team_id, self.ws_zip(team_id, number), language=self.ws_language(team_id, number))

    # ------------------------------------------------------------------------------------ Run code for a compiled language
    @property
    def code_runs_enabled(self):
        """Run code on the server needs a server that may run what a team writes: the same rule as uploads (a lite showcase and a public
        host without Docker never run a visitor's code)."""
        return bool(self.allow_uploads) and getattr(self, "visible_runner", None) is not None

    def ws_run(self, team_id):
        """Compile the team's saved files and run the round's visible tests, on the server, for a language a browser cannot run.
        Returns what the in-browser runner returns for Python, with canonical test ids. One run at a time per team, a few seconds apart,
        and never more at once than the scorer has workers, so Run code cannot starve the scoring of submissions."""
        self._ws_require()
        ev, rt = self._running()
        number = ev["round_no"]
        if not self.ws_active(team_id, number):
            raise GameError("Open your workspace first.", 409)
        language = self.ws_language(team_id, number)
        if not langs.is_compiled(language):
            raise GameError("%s runs in your browser: press Run code there." % langs.label(language), 409)
        if not self.code_runs_enabled:
            raise GameError("This server does not run code, so %s cannot be tested here. Your code is still saved." % langs.label(language), 403)
        if rt >= config.HARD_STOP + config.WEB_SAVE_GRACE:
            raise GameError("The round is locked: hands off the keyboard.", 423)
        busy = self.__dict__.setdefault("_ws_running", set())
        lock = self.__dict__.setdefault("_ws_run_lock", threading.Lock())
        gate = self.__dict__.get("_ws_run_gate")
        if gate is None:
            gate = self.__dict__["_ws_run_gate"] = threading.BoundedSemaphore(max(1, config.workers()))
        with lock:
            if team_id in busy:
                raise GameError("Your tests are already running.", 429)
            row = self.db.one("SELECT last_run_at FROM workspaces WHERE team_id = ? AND round_no = ?", (team_id, number))
            wait = (row["last_run_at"] or 0) + config.RUN_CODE_COOLDOWN - self.now() if row else 0
            if wait > 0:
                raise GameError("Give it a moment: you can run again in %d seconds." % (int(wait) + 1), 429, {"retry_in": int(wait) + 1})
            busy.add(team_id)
            self.db.execute("UPDATE workspaces SET last_run_at = ? WHERE team_id = ? AND round_no = ?", (self.now(), team_id, number))
        try:
            files = {r["path"]: r["content"].encode("utf-8") for r in
                     self.db.query("SELECT path, content FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
            started = time.time()
            result, cached = self._ws_run_shared(language, number, files, gate)
            self.ship_event(team_id, "web_run", {"language": language, "seconds": round(time.time() - started, 2), "cached": cached})
            return result
        finally:
            with lock:
                busy.discard(team_id)

    def _ws_run_pool(self):
        pool = self.__dict__.get("_ws_run_executor")
        if pool is None:
            pool = self.__dict__["_ws_run_executor"] = ThreadPoolExecutor(max_workers=max(2, config.workers()) * 3, thread_name_prefix="run-code")
        return pool

    async def ws_run_async(self, team_id):
        import asyncio
        return await asyncio.get_running_loop().run_in_executor(self._ws_run_pool(), self.ws_run, team_id)

    def _ws_run_shared(self, language, number, files, gate):
        """Run the visible tests once per distinct code. The results hold nothing about a team, so teams with byte-identical files share
        them: at the start of a round every Java team presses Run on the same untouched release, and the server compiles it once. A run
        that is already going for the same code is waited for, not repeated."""
        digest = hashlib.sha256(repr((language, number, sorted(files.items()))).encode("utf-8")).hexdigest()
        cache = self.__dict__.setdefault("_ws_run_cache", {})
        flights = self.__dict__.setdefault("_ws_run_flights", {})
        lock = self.__dict__["_ws_run_lock"]
        with lock:
            if digest in cache:
                cache[digest] = cache.pop(digest)  # most recently used last
                return cache[digest], True
            flight = flights.get(digest)
            leader = flight is None
            if leader:
                flight = flights[digest] = {"done": threading.Event(), "result": None, "error": None}
        if not leader:
            if not flight["done"].wait(config.RUN_CODE_TIMEOUT + 40):
                raise GameError("The server is busy testing other teams' code. Try again in a few seconds.", 503)
            if flight["error"]:
                raise flight["error"]
            return flight["result"], True
        try:
            # a short queue, then an honest "busy": a long one only makes every team wait longer for the same machine
            with lock:
                waiting = self.__dict__.get("_ws_run_waiting", 0)
                if waiting >= max(1, config.workers()) * 2:
                    raise GameError("The server is testing other teams' code right now. Press Run code again in a few seconds.", 503)
                self.__dict__["_ws_run_waiting"] = waiting + 1
            try:
                entered = gate.acquire(timeout=config.RUN_CODE_QUEUE_WAIT)
            finally:
                with lock:
                    self.__dict__["_ws_run_waiting"] -= 1
            if not entered:
                raise GameError("The server is testing other teams' code right now. Press Run code again in a few seconds.", 503)
            try:
                result = self.visible_runner(language, number, files)
            except langs.ToolMissing as error:
                raise GameError(str(error), 503)
            finally:
                gate.release()
            with lock:
                if not result.get("timedOut"):
                    cache[digest] = result
                    while len(cache) > 400:
                        cache.pop(next(iter(cache)))
            flight["result"] = result
            return result, False
        except GameError as error:
            flight["error"] = error
            raise
        finally:
            flight["done"].set()
            with lock:
                flights.pop(digest, None)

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
        # Find work for the whole room in one read. Each worker rechecks pending events
        # before applying anything, since a team may have changed state in the meantime.
        waiting = self.db.query("""
            SELECT w.team_id FROM workspaces w JOIN teams t ON t.id = w.team_id
            WHERE w.round_no = ? AND t.status = 'active' AND t.role IN ('crewmate', 'detective')
              AND EXISTS (
                SELECT 1 FROM sabotage_events e
                WHERE e.round_no = w.round_no AND e.zone = t.zone AND e.status = 'released'
                  AND NOT EXISTS (SELECT 1 FROM deliveries d WHERE d.event_id = e.id AND d.team_id = w.team_id)
              )
        """, (number,))
        if not waiting:
            return 0
        pool = self._ws_executor()
        futures = [pool.submit(self._ws_apply_team, row["team_id"], number) for row in waiting]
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

    def _event_diff(self, event, number, language=None):
        """A pack patch in the team's language (every language has the same patch ids). A free-form wildcard has only the text its
        Impostor wrote, in the pack's main language."""
        if event["diff"]:
            return event["diff"]
        return self._ws_lang_pack(language).patch_bytes(number, event["patch_id"]).decode("utf-8")

    def _ws_apply_team(self, team_id, number):
        language = self.ws_language(team_id, number)
        editable = self._ws_lang_pack(language).editable
        release = self._ws_editable_bytes(number, language)
        for _attempt in range(3):
            events = self._pending_events(self.team(team_id), number)
            if not events:
                return 0
            rows = {row["path"]: row for row in self.db.query("SELECT path, content, version FROM workspace_files WHERE team_id = ? AND round_no = ?", (team_id, number))}
            if not rows:
                return 0
            skipped = [event for event in events if event["diff"] and language != self.pack.language]
            if skipped:  # a wildcard is written in the pack's main language: it cannot land in code in another one
                with self.db.tx():
                    for event in skipped:
                        self.ship_applied(team_id, event["id"], "skipped", "written for %s; your %s code was not touched" % (
                            langs.label(self.pack.language), langs.label(language)))
                events = [event for event in events if event not in skipped]
                if not events:
                    return len(skipped)
            diffs = [(event["id"], self._event_diff(event, number, language)) for event in events]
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
                self.ship_submit(row["team_id"], self.ws_zip(row["team_id"], number), kind="final", language=self.ws_language(row["team_id"], number))
                sent += 1
            except GameError as error:
                self.db.audit("system", "workspace_final_skipped", row["team_id"], {"why": error.message})
                if error.status == 403:  # uploads are switched off: no team will be accepted this round
                    break
        self.set_setting(key, "1")
        self.db.audit("system", "workspace_final", str(number), {"teams": sent})
        return sent


def langs_ext(lang_pack):
    editable = lang_pack.editable[0] if lang_pack.editable else ".py"
    return "." + editable.rsplit(".", 1)[-1]


__all__ = ["WorkspaceMixin", "CREW"]
