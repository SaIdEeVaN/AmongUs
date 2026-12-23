// The Mission console against a REAL event server (no bots, no demo flag, the real sandbox):
//   python -m amongus rehearse --teams 12 --port 8210 --data /tmp/rehearsal     (AMONGUS_RUNS=1 AMONGUS_RUNNER=local)
//   BASE_URL=http://127.0.0.1:8210 ROSTER=/tmp/rehearsal/rehearsal.json node e2e/mission.mjs
// A crew team opens its browser workspace, the visible tests run in the browser (real pytest on Pyodide) and agree with the scorer,
// the team fixes a bug by typing, an Impostor sabotages the zone and the patch lands in the editor, the team submits and the real
// sandbox scores it. Every check asserts that something is there; the run fails on any console error or HTTP error.
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const repo = path.resolve(here, '../..')
const base = process.env.BASE_URL || 'http://127.0.0.1:8210'
const roster = JSON.parse(fs.readFileSync(process.env.ROSTER || path.join(repo, 'data/rehearsal.json'), 'utf8'))
const bundles = JSON.parse(execFileSync(process.env.PYTHON || 'python3', [path.join(here, 'pack_bundles.py')], { cwd: repo, maxBuffer: 1 << 28 }).toString())['1']

const failures = []
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failures.push(what) }
const post = async (url, body, token) => (await fetch(base + url, { method: 'POST', headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) }, body: JSON.stringify(body || {}) })).json()
const get = async (url, token) => (await fetch(base + url, { headers: { Authorization: 'Bearer ' + token } })).json()

const crew = roster.teams.find((t) => t.role === 'crewmate')
const impostor = roster.teams.find((t) => t.role === 'impostor')
const login = await post('/api/login', { code: crew.id, pin: crew.pin })
const impostorToken = (await post('/api/login', { code: impostor.id, pin: impostor.pin })).token
const adminToken = (await post('/api/staff/login', { username: 'admin', password: roster.staff.admin })).token

const browser = await chromium.launch()
const problems = []
const open = async (viewport, identity = login) => {
  const context = await browser.newContext({ viewport, deviceScaleFactor: 1 })
  await context.addInitScript((v) => localStorage.setItem('amongus.team', v), JSON.stringify({ token: identity.token, team: identity.team }))
  const page = await context.newPage()
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) problems.push(`console.${m.type()}: ${m.text().slice(0, 160)}`) })
  page.on('pageerror', (e) => problems.push('pageerror: ' + e.message.slice(0, 160)))
  page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()} ${r.url().replace(base, '')}`) })
  return page
}
const outputText = (page) => page.locator('[aria-label="Test output"]').innerText().then((t) => t.replace(/\s+/g, ' '))
const waitForRun = (page, pattern) => page.waitForFunction((p) => new RegExp(p).test(document.querySelector('[aria-label="Test output"]')?.innerText || ''), pattern, { timeout: 90000 })

try {
  const page = await open({ width: 1440, height: 900 })
  await page.goto(base + '/mission')

  // 1. nothing is open yet: the team chooses to code in the browser
  await page.getByRole('button', { name: /start coding/i }).waitFor({ timeout: 15000 })
  check(await page.getByText(/prefer your own editor/i).count() > 0, 'before opening, the team is told it can keep using the ship client')
  await page.getByRole('button', { name: /start coding/i }).click()
  await page.getByRole('tab').first().waitFor({ timeout: 15000 })
  check(await page.getByRole('tab').count() === 5, 'the workspace has the five Orbit Mart files as tabs')
  check((await page.locator('.cm-content').innerText()).includes('"""Accounts: registration'), 'the editor shows the first file')
  await page.waitForFunction(() => /Press Run code often/.test(document.body.innerText), null, { timeout: 15000 })  // the team state refetches a moment after opening
  check(!/ship test|ship watch/.test(await page.locator('section:has-text("Task & objectives")').first().innerText()), 'the brief speaks to a browser team (no ship commands)')

  // 2. the visible tests run on open, in the browser, and agree with the scorer's own list of red tests
  const manifest = JSON.parse(fs.readFileSync(path.join(repo, 'pack/manifest.json'), 'utf8')).rounds['1']
  const red = manifest.visible_red_at_start.length
  await waitForRun(page, 'failed|visible tests pass')
  const first = await outputText(page)
  check(new RegExp(`${red} failed, ${manifest.visible_ids.length - red} passed`).test(first), `the first run reports exactly the ${red} red tests the scorer expects (${first.slice(0, 60)})`)
  check(/accounts\.py:30/.test(first) && /SyntaxError/.test(await page.locator('body').innerText()), 'a module that will not import is explained with its file and line')

  // the ship map shows this run and its rooms open their files
  const billingRoom = page.getByRole('button', { name: /Open billing\.py, \d+ (failing|pass)/ })
  await billingRoom.click()
  check(await billingRoom.getAttribute('aria-pressed') === 'true' && /orbitmart\/billing\.py/.test(await page.locator('.mission-editor').innerText()), 'pressing a room on the ship map opens its file')

  // 3. jump to the failing line, type the missing bracket: autosave, run again, fewer failures, and it survives a reload
  await page.getByRole('button', { name: /Go to the code/ }).first().click()
  await page.waitForTimeout(400)
  await page.keyboard.press('End')
  await page.keyboard.type(')')
  await page.waitForFunction(() => /saved just now|saved \d+s ago/i.test([...document.querySelectorAll('[role=status]')].map((e) => e.innerText).join(' ')), null, { timeout: 15000 })
  check(true, 'typing in the editor autosaves (the badge says Saved)')
  await page.keyboard.press('Control+Enter')
  await page.waitForFunction((n) => { const m = /(\d+) failed/.exec(document.querySelector('[aria-label="Test output"]')?.innerText || ''); return m && Number(m[1]) < n }, red, { timeout: 60000 })
  const after = Number(/(\d+) failed/.exec(await outputText(page))[1])
  check(after < red, `Ctrl+Enter reruns the tests and the fix counts (${red} failing -> ${after})`)
  await page.reload()
  await page.getByRole('tab', { name: /accounts/ }).click()
  await page.waitForTimeout(500)
  check((await page.locator('.cm-content').innerText()).includes('email or "")'), 'after a reload the typed fix is still there (it lives on the server)')
  await waitForRun(page, `${after} failed`)
  check(true, 'the reloaded page runs the tests again and shows the same numbers')

  // switching tabs sends the draft on the way out: the autosave that follows must not call our own copy a conflict
  // (the editor draws only the lines in view, so whole files are read from the server)
  await page.locator('.cm-content').click()
  await page.keyboard.press('Control+Home')
  await page.keyboard.type('# away\n')
  await page.evaluate(() => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' }); document.dispatchEvent(new Event('visibilitychange')); delete document.visibilityState })
  await page.waitForTimeout(3000)
  check(await page.getByRole('button', { name: /keep mine/i }).count() === 0 && /saved/i.test(await page.locator('.mission-editor [role=status]').first().innerText()), 'leaving the tab while typing raises no false conflict')
  problems.splice(0, problems.length, ...problems.filter((p) => !/409/.test(p)))  // the refused second copy is expected

  // a loop that never ends, then the fix at once: the fixed code gets its own run
  const good = (await get('/api/workspace', login.token)).files.find((f) => f.path === 'orbitmart/accounts.py').content
  const setCode = async (code) => { await page.locator('.cm-content').click(); await page.keyboard.press('Control+a'); await page.keyboard.insertText(code) }
  await setCode('while True:\n    pass\n')
  await page.keyboard.press('Control+Enter')
  await page.waitForTimeout(2000)
  await setCode(good)
  await page.keyboard.press('Control+Enter')
  await waitForRun(page, `${after} failed`)
  check(true, 'fixing an endless loop and running again reports the fixed code, not a timeout')
  await page.reload()  // the next steps start from a freshly loaded page
  await waitForRun(page, `${after} failed`)

  // 4. an Impostor sabotages the zone; the clock passes the first drop window; the patch lands in the editor
  const queued = await post('/api/role/sabotage', { patch: 'S1-01' }, impostorToken)
  check(queued.window === 1, 'an Impostor queued a sabotage for the first drop window')
  await post('/api/admin/round/skip', { rt: 245 }, adminToken)
  await page.waitForSelector('[aria-label="Incoming patch"]', { timeout: 30000 })
  const card = await page.locator('[aria-label="Incoming patch"]').innerText()
  check(/billing\.py/.test(card) && /0\.07/.test(card) && /0\.08/.test(card) && /applied/i.test(card), 'the incoming-patch card shows which file changed and the red and green lines')
  check(await page.getByText('PATCH LANDED').count() > 0, 'a toast announces the patch')
  await page.getByRole('button', { name: /show in editor/i }).click()
  await page.waitForSelector('.cm-patch-tag', { timeout: 10000 })
  check(await page.locator('.cm-patched-line').count() === 1 && /0\.08/.test(await page.locator('.cm-patched-line').innerText()), 'the editor marks the patched line and tags it PATCH')
  await page.getByRole('button', { name: /understood/i }).click()
  check(await page.locator('[aria-label="Incoming patch"]').count() === 0, 'acknowledging the patch dismisses the card')
  await page.locator('.cm-content').click()
  await page.keyboard.press('Control+z')
  check(/0\.08/.test(await page.locator('.cm-patched-line').innerText()), 'Ctrl+Z does not take a landed patch back out')
  const view = await get('/api/workspace', login.token)
  check(view.patches.length === 1 && view.patches[0].status === 'applied', 'the server recorded one applied delivery for this browser team')
  const laptopFeed = await get('/api/ship/pending', login.token)
  check(laptopFeed.patches.length === 0, 'the ship API hands a browser team no patches (none can land twice)')

  // 5. fix everything, submit, and let the real sandbox score it
  const files = Object.fromEntries(view.files.map((f) => [f.path, f]))
  for (const [name, file] of Object.entries(files)) {
    if (file.content === bundles.fixed[name]) continue
    const reply = await fetch(base + '/api/workspace/file', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + login.token }, body: JSON.stringify({ path: name, content: bundles.fixed[name], base_version: file.version }) })
    if (reply.status !== 200) failures.push('could not store the fixed ' + name + ': ' + (await reply.text()))
  }
  await page.reload()
  await page.getByRole('tab').first().waitFor({ timeout: 15000 })
  await waitForRun(page, 'visible tests pass')
  check(/All 30 visible tests pass/.test(await outputText(page)), 'with every organic fix in place all 30 visible tests pass in the browser')
  await page.getByRole('button', { name: /submit fix/i }).click()
  await page.getByText('TASK COMPLETED').waitFor({ timeout: 90000 })
  check(true, 'Submit fix goes to the sandbox and the toast says TASK COMPLETED once it is scored')
  const scored = (await get('/api/workspace', login.token)).submission
  check(scored.status === 'scored' && scored.summary.visible_green && scored.summary.hidden_passed > 0, `the real scorer ran the hidden tests (${scored.summary?.hidden_passed} passed, visible green)`)
  check((await get('/api/state', login.token)).scores.total > 0, 'the team earned points for the fixes, like a laptop team does')
  await page.getByRole('button', { name: /submit fix/i }).click()
  await page.getByText('ALREADY SENT').waitFor({ timeout: 10000 })
  check(true, 'submitting the same code again is recognised, not scored twice')

  // Use the Impostor's C workspace so the pending patch from this test cannot change its revision.
  const compiledTeam = impostor
  const compiledLogin = await post('/api/login', { code: compiledTeam.id, pin: compiledTeam.pin })
  const compiled = await open({ width: 390, height: 844 }, compiledLogin)
  const starts = []
  const polls = []
  compiled.on('response', (r) => {
    const url = new URL(r.url())
    if (url.pathname === '/api/workspace/run' && r.request().method() === 'POST') starts.push(r.status())
    if (url.pathname.startsWith('/api/workspace/run/')) polls.push(r.status())
  })
  await compiled.goto(base + '/mission')
  await compiled.getByRole('radio', { name: 'C', exact: true }).click()
  await compiled.getByRole('button', { name: /start coding/i }).click()
  await compiled.getByRole('tab').first().waitFor()
  const run = compiled.getByRole('button', { name: /run code/i }).first()
  await run.click()
  await compiled.waitForFunction(() => ['done', 'error', 'stale', 'timeout'].includes(
    document.querySelector('[aria-label="Test output"] > div > span')?.textContent?.split(' ')[0]?.replace('finished', 'done')
  ), null, { timeout: 90000 })
  const compiledOutput = await outputText(compiled)
  check(starts.length === 1 && starts[0] === 202 && polls.at(-1) === 200 && /\d+ (passed|failed)/.test(compiledOutput),
    'C gets a build ticket and reads the actual result with one Run press (' + compiledOutput.slice(0, 160) + ')')
  await compiled.context().close()

  // 6. the hard stop: the editor locks, and the server uploads the work of a team that never pressed Submit
  const second = roster.teams.filter((t) => t.role === 'crewmate')[1]
  const secondToken = (await post('/api/login', { code: second.id, pin: second.pin })).token
  await fetch(base + '/api/workspace/open', { method: 'POST', headers: { Authorization: 'Bearer ' + secondToken } })
  check((await get('/api/workspace', secondToken)).submission === null, 'a second team opened its workspace and has never submitted')
  // a conflict nobody answers: a teammate saves first, so this screen's autosave is refused and asks which copy to keep
  const third = roster.teams.filter((t) => t.role === 'crewmate')[2]
  const thirdLogin = await post('/api/login', { code: third.id, pin: third.pin })
  const clash = await open({ width: 1440, height: 900 }, thirdLogin)
  await clash.goto(base + '/mission')
  await clash.getByRole('button', { name: /start coding/i }).click()
  await clash.getByRole('tab').first().waitFor()
  const serverFile = async () => (await get('/api/workspace', thirdLogin.token)).files[0]
  let teammate = true
  await clash.route('**/api/workspace/file', async (route) => {
    if (teammate) {
      teammate = false
      const file = await serverFile()
      await fetch(base + '/api/workspace/file', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + thirdLogin.token }, body: JSON.stringify({ path: file.path, content: file.content + '\n# teammate', base_version: file.version }) })
    }
    await route.continue()
  })
  await clash.locator('.cm-content').click()
  await clash.keyboard.type('# on my screen\n')
  await clash.getByRole('button', { name: /keep mine/i }).waitFor({ timeout: 15000 })
  await post('/api/admin/round/skip', { rt: 1318 }, adminToken)
  let kept = false
  for (let i = 0; i < 16 && !kept; i++) { kept = (await serverFile()).content.includes('# on my screen'); if (!kept) await new Promise((r) => setTimeout(r, 250)) }
  check(kept, 'a conflict still open at the hard stop uploads what is on the screen')
  problems.splice(0, problems.length, ...problems.filter((p) => !/409|423/.test(p)))
  await clash.context().close()
  await post('/api/admin/round/skip', { rt: 1326 }, adminToken)
  await page.getByText(/Hands off: locked at 22:00/).waitFor({ timeout: 20000 })
  check(true, 'at 22:00 the editor locks with a visible notice')
  check((await get('/api/workspace', login.token)).locked === true, 'the server agrees the workspace is locked')
  const late = await fetch(base + '/api/workspace/file', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + login.token }, body: JSON.stringify({ path: 'orbitmart/accounts.py', content: 'x = 1\n', base_version: 1 }) })
  check(late.status === 423, 'a save after the buzzer is refused (423)')
  let forced = null
  for (let i = 0; i < 40 && !forced; i++) { forced = (await get('/api/workspace', secondToken)).submission; if (!forced) await new Promise((r) => setTimeout(r, 750)) }
  check(!!forced && ['queued', 'running', 'scored'].includes(forced.status) && !forced.late, `the server uploaded that team's work at the hard stop by itself (${forced?.status})`)
  await page.getByText(/Last upload: scored/).waitFor({ timeout: 30000 })
  check(true, 'and the first team\'s page shows its upload')

  // 7. a phone
  const phone = await open({ width: 390, height: 844 })
  await phone.goto(base + '/mission')
  await phone.getByRole('tab').first().waitFor({ timeout: 20000 })
  check(await phone.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, 'on a phone nothing scrolls sideways')
  const bar = await phone.getByRole('button', { name: /submit fix/i }).boundingBox()
  check(!!bar && bar.y > 600 && bar.y < 844, 'the Run and Submit bar is pinned above the bottom navigation on a phone')
  check(await phone.getByRole('tab').count() === 5, 'the phone has the five file tabs too')

  check(problems.length === 0, 'no console errors, warnings or failed requests' + (problems.length ? ': ' + problems.slice(0, 3).join(' | ') : ''))
} catch (error) {
  failures.push('crashed: ' + String(error.message || error).split('\n')[0])
  console.log('FAIL crashed:', error.message)
} finally {
  await browser.close()
}
console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PASSED')
process.exit(failures.length ? 1 : 0)
