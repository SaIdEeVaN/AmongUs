# Member 5 — Orbit Mart content and tooling

This folder documents the Member 5 deliverables. Work is confined to `challenge/`, `pack/`, and this note; do not edit other members' application modules.

## Included deliverables

- Clean Orbit Mart source: `challenge/orbitmart/` (accounts, inventory, shipping, billing and reports).
- Organic bug catalogue: `challenge/catalogue/organic.py`, with round, module, category, severity and detector metadata.
- Five student releases: `pack/releases/R1.zip` through `R5.zip`.
- Ghost copies: `pack/ghosts/R1.zip` through `R5.zip`. These are byte-for-byte copies of the organic-bug releases and receive no sabotage drops.
- 40 sabotage patches with matching revert diffs, hidden detectors, module and change-pattern tags: `pack/patches/` and `pack/manifest.json`.
- Reusable clue wording for all eight patterns: `challenge/catalogue/clues.py` and `pack/clue_templates.json`.
- Red Herrings and cross-module Cascade pairs: `challenge/catalogue/herring.py` and `challenge/catalogue/cascade.py`.
- Patch verification: `python -m challenge.verify`.
- Wildcard vet: `python -m challenge.vet --round 5 --patch path/to/wildcard.diff`.
- Offline dependency checklist: `pack/offline/`.
- Student-facing workshop archive: `pack/workshop.zip` (releases and visible tests only; no hidden tests or answer-key diffs).

## Python 3.12 setup

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3.12 -m pip install -e ".[dev]"
```

## Checks

```powershell
python -m pytest challenge/tests -q
python -m challenge.verify --quick --copies 10
python -m challenge.verify --copies 10
```

The quick verifier checks patch application/reversion and ten randomly edited copies per round. The full verifier additionally runs the detector tests after each patch and its revert; it takes substantially longer.

## Regenerate the pack

```powershell
python -m challenge.build
```

The builder regenerates the releases, ghost copies, patch/revert files, manifest, clue templates, offline wheel checklist and workshop archive. Re-run the verification commands after rebuilding.

## Offline wheelhouse

The repository contains the dependency checklist, not platform-specific wheel binaries. On an internet-connected machine matching the event laptops, follow `pack/offline/WHEEL_LIST.md` to download the wheels before going offline.
