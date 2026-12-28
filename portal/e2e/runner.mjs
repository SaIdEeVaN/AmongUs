// The in-browser test runner, exercised in Node with the same files the page ships: runner.py, results.js and the vendored Pyodide runtime.
// For every round of the sample pack it runs the visible tests twice, on the release as teams get it and with every organic fix applied.
// The failing set must equal the manifest's `visible_red_at_start` (which the server computed with CPython 3.13 and real pytest), so the
// browser and the scorer agree about what is broken, and a fixed release must be green.
//   node e2e/runner.mjs            (needs `python3` with the repo installed, or PYTHON=/path/to/python; the bundles come from e2e/pack_bundles.py)
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { loadPyodide } from '../public/runtime/pyodide-314.0.8/pyodide.mjs'
import { summarize } from '../src/mission/results.js'
import { START, bundle as practiceBundle, fixFirstBug, sabotage } from '../src/practice.js'

const here = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(here, '..')
const repo = path.resolve(root, '..')
let failures = 0
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failures += 1 }

const rounds = JSON.parse(execFileSync(process.env.PYTHON || 'python3', [path.join(here, 'pack_bundles.py')], { cwd: repo, maxBuffer: 1 << 28 }).toString())

const started = Date.now()
const py = await loadPyodide({ indexURL: path.join(root, 'public/runtime/pyodide-314.0.8') + '/' })
const site = py.runPython("import sysconfig; sysconfig.get_paths()['purelib']")
for (const wheel of ['iniconfig-2.3.0', 'packaging-26.1', 'pluggy-1.6.0', 'pygments-2.20.0', 'pytest-9.0.2']) {
  await py.unpackArchive(new Uint8Array(fs.readFileSync(path.join(root, `public/runtime/wheels/${wheel}-py3-none-any.whl`))), 'wheel', { extractDir: site })
}
py.runPython(fs.readFileSync(path.join(root, 'src/mission/runner.py'), 'utf8'))
const run = py.globals.get('run')
console.log(`runtime booted in ${Date.now() - started} ms (Python ${py.runPython('import sys; sys.version.split()[0]')})`)

const go = (files) => JSON.parse(run(JSON.stringify({ files })))
for (const [number, round] of Object.entries(rounds)) {
  const before = summarize(go(round.unfixed).rows, round.kit)
  const red = new Set(round.kit.red)
  const failing = new Set(before.tests.filter((t) => t.outcome !== 'passed').map((t) => t.id))
  check(before.total === round.kit.visible_ids.length, `R${number}: every visible test is accounted for (${before.total})`)
  check(failing.size === red.size && [...red].every((id) => failing.has(id)), `R${number}: the release fails exactly the ${red.size} tests the scorer says are red`)
  const after = summarize(go(round.fixed).rows, round.kit)
  check(after.failed === 0 && after.passed === after.total, `R${number}: with every organic fix applied all ${after.total} tests pass`)
  const stale = summarize(go(round.unfixed).rows, round.kit)
  check(stale.failed === before.failed, `R${number}: running the broken release again after the fixed one fails again (no stale imports)`)
  if (number === '1') {
    const broken = before.tests.find((t) => t.blocked)
    check(!!broken && /SyntaxError/.test(broken.message) && /orbitmart\/accounts\.py:\d+/.test(broken.where), `R1: a module that will not import is explained (${broken?.where} · ${broken?.message})`)
    const wrong = before.tests.find((t) => !t.blocked && t.outcome === 'failed')
    console.log(`     sample failure: ${wrong?.id} -> ${wrong?.where} · ${wrong?.message}`)
    console.log('     modules:', Object.keys(before.modules).sort().join())
    check(Object.keys(before.modules).sort().join() === 'accounts,billing,inventory,reports,shipping', 'R1: results are grouped by module for the Mission panel')
  }
}
const practice = (text) => go(practiceBundle(text).files).rows
const reds = (rows) => rows.filter((r) => r.outcome !== 'passed').map((r) => r.id.split('::')[1])
check(reds(practice(START)).join() === 'test_total_counts_every_price', 'practice: the file as handed out fails exactly one test')
const fixed = fixFirstBug(START)
check(practice(fixed).length === 3 && !reds(practice(fixed)).length, 'practice: fixing that line turns all three green')
check(reds(practice(sabotage(fixed))).join() === 'test_shipping_is_free_from_50', 'practice: the sabotage breaks a different test')
console.log(failures ? `\n${failures} FAILED` : '\nALL PASSED')
process.exit(failures ? 1 : 0)
