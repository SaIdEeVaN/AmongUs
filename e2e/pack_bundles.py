"""For the Node browser tests: every round's release files as teams get them, and the same files with every organic fix applied.
Prints one JSON object: { "<round>": { unfixed: {path: text}, fixed: {path: text}, kit: {visible_ids, module_map, red} } }.
Run from the repository root:  python e2e/pack_bundles.py"""
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from amongus import patching  # noqa: E402
from amongus.pack import Pack  # noqa: E402

pack = Pack(ROOT / "pack")
out = {}
for number in pack.rounds():
    info = pack.round(number)
    archive = zipfile.ZipFile(io.BytesIO(pack.release_zip(number)))
    files = {i.filename: archive.read(i).decode() for i in archive.infolist() if not i.is_dir()}
    release = {name: files[name].encode() for name in pack.editable}
    fixes = [(bug["id"], (ROOT / "pack" / bug["fix"]).read_text()) for bug in pack.organic(number)]
    changed, results = patching.apply_diffs(release, release, fixes, pack.editable)
    assert all(status == "applied" for _key, status, _detail in results), results
    fixed = dict(files)
    fixed.update({name: data.decode() for name, data in changed.items()})
    out[str(number)] = {
        "unfixed": files,
        "fixed": fixed,
        "kit": {"visible_ids": info["visible_ids"], "module_map": pack.module_map, "red": info["visible_red_at_start"]},
    }
print(json.dumps(out))
