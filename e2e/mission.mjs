// The Mission console against a REAL event server (no bots, no demo flag, the real sandbox):
//   .\.venv\Scripts\python.exe -m amongus rehearse --teams 12 --port 8210 --data <tmp>
//   BASE_URL=http://127.0.0.1:8210 ROSTER=<tmp>/rehearsal.json node e2e/mission.mjs
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const repo = path.resolve(here, '..')
const venvWin = path.join(repo, '.venv', 'Scripts', 'python.exe')
const venvUnix = path.join(repo, '.venv', 'bin', 'python')
const pythonBin = process.env.PYTHON || (fs.existsSync(venvWin) ? venvWin : fs.existsSync(venvUnix) ? venvUnix : 'python3')
const shotDir = process.env.SHOT_DIR ? path.resolve(process.env.SHOT_DIR) : null
if (shotDir) fs.mkdirSync(shotDir, { recursive: true })

const base = process.env.BASE_URL || 'http://127.0.0.1:8210'
const roster = JSON.parse(fs.readFileSync(process.env.ROSTER || path.join(repo, 'data/rehearsal.json'), 'utf8'))
const bundles = JSON.parse(execFileSync(pythonBin, [path.join(here, 'pack_bundles.py')], { cwd: repo, maxBuffer: 1 << 28 }).toString())['1']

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

  // 1. Choose browser Monaco IDE
  await page.getByRole('button', { name: /start coding/i }).waitFor({ timeout: 15000 })
  check(await page.getByText(/ship/i).count() > 0, 'before opening, the team is briefed about ship CLI parity')
  await page.getByRole('button', { name: /start coding/i }).click()
  await page.getByRole('tab').first().waitFor({ timeout: 15000 })
  await page.locator('.monaco-editor .view-lines').waitFor({ timeout: 20000 })
  check(await page.getByRole('tab').count() === 5, 'the workspace has the five Orbit Mart files as tabs')
  await page.waitForFunction(() => (document.querySelector('.monaco-editor .view-lines')?.innerText || '').includes('Accounts'), null, { timeout: 15000 })
  check(true, 'local offline Monaco editor renders Orbit Mart file content')

  // 2. Visible tests auto-run in browser Pyodide and agree with scorer
  const manifest = JSON.parse(fs.readFileSync(path.join(repo, 'pack/manifest.json'), 'utf8')).rounds['1']
  const red = manifest.visible_red_at_start.length
  await waitForRun(page, 'failed|visible tests pass')
  const first = await outputText(page)
  check(new RegExp(`${red} failed, ${manifest.visible_ids.length - red} passed`).test(first), `first browser run reports ${red} red tests (${first.slice(0, 60)})`)
  check(/accounts\.py:30/.test(first) && /SyntaxError/.test(await page.locator('body').innerText()), 'import syntax error is explained with file and line')
  if (shotDir) await page.screenshot({ path: path.join(shotDir, '07-gameplay-monaco.png'), fullPage: false })

  // 3. Jump to failing line, fix bracket, autosave, re-run via Ctrl+Enter, survive reload
  await page.getByRole('button', { name: /Go to the code/ }).first().click()
  await page.waitForTimeout(500)
  await page.keyboard.press('End')
  await page.keyboard.type(')')
  await page.waitForFunction(() => /saved just now|saved \d+s ago/i.test([...document.querySelectorAll('[role=status]')].map((e) => e.innerText).join(' ')), null, { timeout: 15000 })
  check(true, 'typing in Monaco autosaves to server workspace')
  await page.keyboard.press('Control+Enter')
  await page.waitForFunction((n) => { const m = /(\d+) failed/.exec(document.querySelector('[aria-label="Test output"]')?.innerText || ''); return m && Number(m[1]) < n }, red, { timeout: 60000 })
  const after = Number(/(\d+) failed/.exec(await outputText(page))[1])
  check(after < red, `Ctrl+Enter reruns tests and defect fix counts (${red} failing -> ${after})`)
  await page.reload()
  await page.getByRole('tab', { name: /accounts/ }).click()
  await page.locator('.monaco-editor .view-lines').waitFor({ timeout: 20000 })
  await page.locator('.monaco-editor .view-lines').click()
  await page.keyboard.press('PageDown')
  await page.waitForTimeout(400)
  const monacoAfterReload = (await page.locator('.monaco-editor .view-lines').innerText()).replace(/\u00a0/g, ' ')
  check(monacoAfterReload.includes('email or "")'), 'after reload server-stored fix remains in Monaco' + (monacoAfterReload.includes('email or "")') ? '' : ' :: GOT -> ' + monacoAfterReload.slice(0, 260)))
  await waitForRun(page, `${after} failed`)
  check(true, 'reloaded workspace reruns tests consistently')

  // 4. Impostor sabotages zone; clock hits window 1; patch lands in editor & highlights line
  const queued = await post('/api/role/sabotage', { patch: 'S1-01' }, impostorToken)
  check(queued.window === 1, 'Impostor queued sabotage for window 1')
  await post('/api/admin/round/skip', { rt: 245 }, adminToken)
  await page.waitForSelector('[aria-label="Incoming patch"]', { timeout: 30000 })
  const card = await page.locator('[aria-label="Incoming patch"]').innerText()
  check(/billing\.py/.test(card) && /0\.07/.test(card) && /0\.08/.test(card) && /applied/i.test(card), 'Incoming Patch panel shows file + diff lines + applied')
  check(await page.getByText('PATCH LANDED').count() > 0, 'PATCH LANDED toast announced')
  await page.getByRole('button', { name: /show in editor/i }).click()
  await page.waitForSelector('.monaco-patch-tag', { timeout: 10000 })
  check((await page.locator('.monaco-patched-line').count()) >= 1, 'Monaco decorates patched line with PATCH tag')
  await page.getByRole('button', { name: /understood/i }).click()
  check(await page.locator('[aria-label="Incoming patch"]').count() === 0, 'Understood dismisses Incoming Patch card')
  const view = await get('/api/workspace', login.token)
  check(view.patches.length === 1 && view.patches[0].status === 'applied', 'server recorded applied patch for browser team')
  const laptopFeed = await get('/api/ship/pending', login.token)
  check(laptopFeed.patches.length === 0, 'ship API never redelivers browser-applied patches')

  // 5. Fix everything, submit, verify real sandbox score & duplicate rejection
  const files = Object.fromEntries(view.files.map((f) => [f.path, f]))
  for (const [name, file] of Object.entries(files)) {
    if (file.content === bundles.fixed[name]) continue
    const reply = await fetch(base + '/api/workspace/file', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + login.token }, body: JSON.stringify({ path: name, content: bundles.fixed[name], base_version: file.version }) })
    if (reply.status !== 200) failures.push('could not store fixed ' + name + ': ' + (await reply.text()))
  }
  await page.reload()
  await page.getByRole('tab').first().waitFor({ timeout: 15000 })
  await waitForRun(page, 'visible tests pass')
  check(/All 30 visible tests pass/.test(await outputText(page)), 'all 30 visible tests pass in browser Pyodide')
  await page.getByRole('button', { name: /submit fix/i }).click()
  await page.getByText('TASK COMPLETED').waitFor({ timeout: 90000 })
  check(true, 'Submit Fix scored cleanly by backend sandbox')
  const scored = (await get('/api/workspace', login.token)).submission
  check(scored.status === 'scored' && scored.summary.visible_green && scored.summary.hidden_passed > 0, `sandbox hidden suite scored (${scored.summary?.hidden_passed} passed)`)
  check((await get('/api/state', login.token)).scores.total > 0, 'team earned live fix points on backend')
  await page.getByRole('button', { name: /submit fix/i }).click()
  await page.getByText('ALREADY SENT').waitFor({ timeout: 10000 })
  check(true, 'duplicate identical submission prevented')

  // Compiled language build ticket (Java on win32 where MinGW lacks POSIX fork/sys/wait, C on POSIX/Linux)
  const compiledLang = process.platform === 'win32' ? 'Java' : 'C'
  const compiledLogin = await post('/api/login', { code: impostor.id, pin: impostor.pin })
  const compiled = await open({ width: 390, height: 844 }, compiledLogin)
  const starts = [], polls = []
  compiled.on('response', (r) => {
    const url = new URL(r.url())
    if (url.pathname === '/api/workspace/run' && r.request().method() === 'POST') starts.push(r.status())
    if (url.pathname.startsWith('/api/workspace/run/')) polls.push(r.status())
  })
  await compiled.goto(base + '/mission')
  await compiled.getByRole('radio', { name: compiledLang, exact: true }).click()
  await compiled.getByRole('button', { name: /start coding/i }).click()
  await compiled.getByRole('tab').first().waitFor()
  await compiled.getByRole('button', { name: /run code/i }).first().click()
  await compiled.waitForFunction(() => ['done', 'error', 'stale', 'timeout'].includes(
    document.querySelector('[aria-label="Test output"] > div > span')?.textContent?.split(' ')[0]?.replace('finished', 'done')
  ), null, { timeout: 90000 })
  const compiledOutput = await outputText(compiled)
  check(starts.length === 1 && starts[0] === 202 && polls.at(-1) === 200 && /\d+ (passed|failed)/.test(compiledOutput),
    `compiled ${compiledLang} workspace queues build ticket and renders test count (` + compiledOutput.slice(0, 80) + ')')
  await compiled.context().close()

  // 6. Hard stop at 22:00: editor locks & unsubmitted open workspace auto-uploads
  const second = roster.teams.filter((t) => t.role === 'crewmate')[1]
  const secondToken = (await post('/api/login', { code: second.id, pin: second.pin })).token
  await fetch(base + '/api/workspace/open', { method: 'POST', headers: { Authorization: 'Bearer ' + secondToken } })
  await post('/api/admin/round/skip', { rt: 1326 }, adminToken)
  await page.getByText(/Hands off: locked at 22:00/).waitFor({ timeout: 20000 })
  check(true, 'at 22:00 editor locks with visible hard-stop banner')
  check((await get('/api/workspace', login.token)).locked === true, 'server workspace locked at 22:00')
  const late = await fetch(base + '/api/workspace/file', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + login.token }, body: JSON.stringify({ path: 'orbitmart/accounts.py', content: 'x = 1\n', base_version: 1 }) })
  check(late.status === 423, 'late save after hard stop rejected with HTTP 423')
  let forced = null
  for (let i = 0; i < 40 && !forced; i++) { forced = (await get('/api/workspace', secondToken)).submission; if (!forced) await new Promise((r) => setTimeout(r, 750)) }
  check(!!forced && ['queued', 'running', 'scored'].includes(forced.status) && !forced.late, `server auto-uploaded unsubmitted workspace (${forced?.status})`)
  await page.getByText(/Last upload: scored/).waitFor({ timeout: 30000 })
  check(true, 'team mission console displays latest scored upload')

  // 7. Phone layout check
  const phone = await open({ width: 390, height: 844 })
  await phone.goto(base + '/mission')
  await phone.getByRole('tab').first().waitFor({ timeout: 20000 })
  check(await phone.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, 'phone mission page has zero horizontal scroll')
  check(await phone.getByRole('tab').count() === 5, 'phone mission view has all 5 file tabs')

  check(problems.length === 0, 'zero console errors, warnings or unexpected HTTP errors' + (problems.length ? ': ' + problems.slice(0, 3).join(' | ') : ''))
} catch (error) {
  failures.push('crashed: ' + String(error.message || error).split('\n')[0])
  console.log('FAIL crashed:', error.message)
} finally {
  await browser.close()
}
console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PASSED')
process.exit(failures.length ? 1 : 0)
