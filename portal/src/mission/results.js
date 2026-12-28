// Turns what the in-browser pytest run reported into what the Mission screen shows. Pure functions: tested in Node (portal/e2e/runner.mjs).

/** rows: the runner's rows. kit: { visible_ids, module_map }. Every visible test gets exactly one entry. A module that would not
 *  import produces one collection error for the whole file: it is spread over that file's tests so the list never hides them. */
export function summarize(rows, kit) {
  const byId = new Map()
  const collectErrors = new Map()
  for (const row of rows || []) {
    if (row.outcome === 'collect-error') collectErrors.set(row.id.split('::')[0], row)
    else byId.set(row.id, row)
  }
  const tests = (kit.visible_ids || []).map((id) => {
    const file = id.split('::')[0]
    const row = byId.get(id)
    const broken = collectErrors.get(file)
    let outcome = row ? (row.outcome === 'passed' ? 'passed' : row.outcome === 'skipped' ? 'skipped' : 'failed') : 'error'
    let message = row?.message || ''
    let where = row?.where || ''
    if (!row && broken) { message = broken.message; where = broken.where }
    else if (!row) message = 'This test did not run.'
    return { id, file, name: id.split('::').slice(1).join('::'), module: kit.module_map?.[file] || null, outcome, message, where, ms: row?.ms || 0, blocked: !row && !!broken }
  })
  const modules = {}
  for (const t of tests) {
    if (!t.module) continue  // a smoke test belongs to no module: it counts in the totals only
    const m = (modules[t.module] ||= { passed: 0, failed: 0 })
    t.outcome === 'passed' ? (m.passed += 1) : (m.failed += 1)
  }
  const passed = tests.filter((t) => t.outcome === 'passed').length
  return { tests, modules, passed, failed: tests.length - passed, total: tests.length }
}

/** Failing tests first, the way a person wants to read them; stable inside each group. */
export function sortTests(tests) {
  const order = { failed: 0, error: 0, skipped: 1, passed: 2 }
  return [...tests].sort((a, b) => order[a.outcome] - order[b.outcome])
}
