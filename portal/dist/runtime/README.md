# In-browser test runner: vendored runtime

These files let a team's browser run the visible tests (`pytest`, real CPython) with no server round trip and no internet,
which is what makes **Run code** work on a venue LAN. They are served by the game server as static files; nothing here is built.

| Path | What | Source | License |
| --- | --- | --- | --- |
| `pyodide-314.0.8/` | CPython 3.14 for WebAssembly: `pyodide.mjs`, `pyodide.asm.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json` | npm package `pyodide@314.0.8`, unmodified | MPL-2.0 |
| `wheels/pytest-9.0.2-py3-none-any.whl` | the test runner | PyPI, unmodified | MIT |
| `wheels/pluggy-1.6.0`, `iniconfig-2.3.0` | pytest's dependencies | PyPI, unmodified | MIT |
| `wheels/packaging-26.1` | pytest's dependency | PyPI, unmodified | Apache-2.0 or BSD-2-Clause |
| `wheels/pygments-2.20.0` | pytest 9 imports it at load time | PyPI, unmodified | BSD-2-Clause |

`SHA256SUMS` lists the digests. The directory name carries the Pyodide version, so the server can cache these files forever (`immutable`):
to upgrade, add a new `pyodide-<version>/`, update `RUNTIME` in `portal/src/mission/runner.js` and delete the old folder.
Only the code that runs the tests lives here. The **hidden** tests never leave the scorer's sandbox, and the score never depends on this runner.
