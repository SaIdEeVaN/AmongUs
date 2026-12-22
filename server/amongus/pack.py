"""Loader for a content pack (releases, patches, hidden tests). The sample pack lives in ./pack;
a real event points AMONGUS_PACK at its own private pack.
"""
import json
from pathlib import Path

from . import langs


class PackError(Exception):
    pass


class Pack:
    def __init__(self, path):
        self.path = Path(path)
        manifest_path = self.path / "manifest.json"
        if not manifest_path.exists():
            raise PackError("no manifest.json in %s. Run: python -m challenge.build" % self.path)
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.editable = list(self.manifest["editable_files"])
        self.module_map = dict(self.manifest.get("module_map", {}))
        self.allowlist = dict(self.manifest.get("allowlist", {}))
        self.language = self.manifest.get("language", langs.DEFAULT)
        self.translator = langs.Translator(self.manifest["test_files"]) if self.manifest.get("test_files") else None
        self._zips = {}
        self._langs = {self.language: self}

    # ------------------------------------------------------------------ languages
    def languages(self):
        """The languages this pack can be played in: the root pack's own, then every complete pack under langs/ that the server
        knows how to run, in a fixed order."""
        found = [self.language]
        folder = self.path / "langs"
        for name in langs.LANGUAGES:
            if name not in found and (folder / name / "manifest.json").exists():
                found.append(name)
        return found

    def lang(self, name=None):
        """The pack for one language (the root pack for its own language). Raises PackError for a language it does not have."""
        name = name or self.language
        if name not in self._langs:
            if name not in self.languages():
                raise PackError("this pack has no %s version" % langs.label(name))
            sub = Pack(self.path / "langs" / name)
            if sub.rounds() != self.rounds():
                raise PackError("the %s pack has rounds %s, the main pack %s" % (name, sub.rounds(), self.rounds()))
            self._langs[name] = sub
        return self._langs[name]

    @property
    def kit_dir(self):
        return self.path / "kit"

    def rounds(self):
        return sorted(int(key) for key in self.manifest["rounds"])

    def last_round(self):
        return max(self.rounds())

    def round(self, number):
        return self.manifest["rounds"].get(str(number))

    def release_zip(self, number):
        if number not in self._zips:
            info = self.round(number)
            self._zips[number] = (self.path / info["zip"]).read_bytes()
        return self._zips[number]

    def patch_bytes(self, number, patch_id):
        for entry in self.menu(number) + self.cascades(number) + self.herrings(number):
            if entry["id"] == patch_id:
                return (self.path / entry["patch"]).read_bytes()
        raise PackError("unknown patch %s in round %d" % (patch_id, number))

    def menu(self, number):
        return list(self.round(number)["sabotage"])

    def herrings(self, number):
        return list(self.round(number).get("herring", []))

    def cascades(self, number):
        """Linked pairs: one patch that edits two modules and only fails as a whole. A language without them has none."""
        return list(self.round(number).get("cascade", []))

    def suite(self, number):
        """Every hidden test a submission in this language is scored on. The cascade detectors are listed apart in the manifest, because
        `hidden_suite` is the same in every language."""
        extra = [test for entry in self.cascades(number) for test in entry["detect"]]
        return list(self.round(number)["hidden_suite"]) + extra

    def organic(self, number):
        return list(self.round(number)["organic"])

    def find(self, number, patch_id):
        for entry in self.menu(number):
            if entry["id"] == patch_id:
                return "sabotage", entry
        for entry in self.cascades(number):
            if entry["id"] == patch_id:
                return "cascade", entry
        for entry in self.herrings(number):
            if entry["id"] == patch_id:
                return "herring", entry
        return None, None

    @property
    def hidden_dir(self):
        return self.path / "hidden"

    def visible_dir(self, number):
        return self.path / self.round(number)["visible_dir"]

    @property
    def clean_dir(self):
        return self.path / "clean"

    def allowlist_for(self, number):
        prefix = "R%d:" % number
        return {key[len(prefix):]: value for key, value in self.allowlist.items() if key.startswith(prefix)}
