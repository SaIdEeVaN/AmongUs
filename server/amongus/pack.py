"""Loader for a content pack (releases, patches, hidden tests). The sample pack lives in ./pack;
a real event points AMONGUS_PACK at its own private pack.
"""
import json
from pathlib import Path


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
        self._zips = {}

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
        for entry in self.menu(number) + self.herrings(number):
            if entry["id"] == patch_id:
                return (self.path / entry["patch"]).read_bytes()
        raise PackError("unknown patch %s in round %d" % (patch_id, number))

    def menu(self, number):
        return list(self.round(number)["sabotage"])

    def herrings(self, number):
        return list(self.round(number).get("herring", []))

    def organic(self, number):
        return list(self.round(number)["organic"])

    def find(self, number, patch_id):
        for entry in self.menu(number):
            if entry["id"] == patch_id:
                return "sabotage", entry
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
