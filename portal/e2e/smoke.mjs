// Browser smoke test against a running demo server: node e2e/smoke.mjs  (BASE_URL=http://127.0.0.1:8100)
// It registers a team, signs in, visits every game screen, tours the 12 sample-data screens and checks a phone width,
// and fails on any console error, failed request, missing navigation or sideways scrolling. It cannot pass by finding nothing:
// every check asserts that something is there.
import { chromium } from 'playwright'

const base = process.env.BASE_URL || 'http://127.0.0.1:8100'
const failures = []
const fail = (msg) => { failures.push(msg); console.log('FAIL ' + msg) }
const ok = (msg) => console.log('ok   ' + msg)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch()
const watch = (page, label) => {
  const checkUrl = (url) => {
    if (new URL(url).searchParams.has('token')) fail(`[${label}] credential in URL`)
  }
  page.on('request', (r) => checkUrl(r.url()))
  page.on('websocket', (ws) => checkUrl(ws.url()))
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) fail(`[${label}] console.${m.type()}: ${m.text().slice(0, 160)}`) })
  page.on('pageerror', (e) => fail(`[${label}] pageerror: ${e.message.slice(0, 160)}`))
  page.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url()) && !/\/api\/login$/.test(r.url())) fail(`[${label}] HTTP ${r.status()} ${r.url().replace(base, '')}`) })
}
async function checkSignOut(page, kind) {
  const response = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/logout')
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  if (!(await response).ok()) fail(kind + ' logout request failed')
  await page.waitForFunction((key) => !localStorage.getItem(key), 'amongus.' + kind)
  ok(kind + ' signed out')
}
const text = async (page) => (await page.locator('body').innerText()).replace(/\s+/g, ' ')
const expectText = async (page, label, needle) => { const t = await text(page); if (t.toLowerCase().includes(needle.toLowerCase())) ok(`${label} shows "${needle}"`); else fail(`${label} does not show "${needle}"`) }

try {
  // 1. a visitor: landing, then registration
  let ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  let page = await ctx.newPage(); watch(page, 'visitor')
  await page.goto(base + '/'); await sleep(1200)
  await expectText(page, 'landing', 'Code. Confuse. Detect. Dominate.')
  if (await page.locator('header nav a').count() >= 5) ok('landing nav has its links'); else fail('landing nav is missing its links')
  await page.getByRole('link', { name: 'Join game' }).click()
  await page.waitForURL('**/register')
  const name = 'Smoke ' + String(Date.now()).slice(-6)
  await page.fill('input[placeholder="e.g. ByteBandits"]', name)
  await page.selectOption('select >> nth=0', 'intermediate')
  await page.fill('input[aria-label="Participant 1 (squad lead) name"]', 'Ada'); await page.fill('input[aria-label="Participant 1 (squad lead) e-mail"]', 'ada@example.edu')
  await page.fill('input[aria-label="Participant 2 (co-pilot) name"]', 'Lin'); await page.fill('input[type=tel]', '+91 98765 43210')
  await page.check('input[type=checkbox]'); await page.click('button[type=submit]'); await sleep(1500)
  await expectText(page, 'registration', 'Registration confirmed')
  const pin = (await page.locator('dd').nth(1).innerText()).trim()
  if (/^\d{6}$/.test(pin)) ok('registration shows a 6-digit PIN'); else fail('registration shows no PIN: ' + pin)
  await page.getByRole('button', { name: /enter the lobby/i }).click(); await sleep(1800)
  if (new URL(page.url()).pathname === '/lobby') ok('registered team lands in the lobby'); else fail('registered team did not reach /lobby: ' + page.url())
  await ctx.close()

  // 2. a team: login, every game screen
  ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  page = await ctx.newPage(); watch(page, 'team')
  await page.goto(base + '/login'); await sleep(800)
  await page.getByLabel('Team code').fill('T05')
  const field = page.getByLabel('PIN', { exact: true })
  await field.fill('1005')
  await page.getByRole('button', { name: 'Show PIN' }).click()
  if (await field.getAttribute('type') === 'text') ok('PIN can be checked before sign-in'); else fail('PIN did not become visible')
  await page.getByRole('button', { name: 'Hide PIN' }).click()
  if (await field.getAttribute('type') !== 'password') fail('PIN did not become hidden again')
  await page.click('button[type=submit]'); await sleep(1800)
  if (new URL(page.url()).pathname === '/lobby') ok('T05 signs in'); else fail('T05 did not reach /lobby: ' + page.url())
  const navCount = await page.locator('header nav a').count()
  if (navCount === 6) ok('game nav has its six links'); else fail(`game nav has ${navCount} links, expected 6`)
  if ((await page.locator('ul li').count()) > 5) ok('lobby lists the zone roster'); else fail('lobby roster is empty')
  for (const [route, needle] of [['/mission', 'Round'], ['/role', 'Role'], ['/clues', 'Clue'], ['/voting', 'Voting'], ['/leaderboard', 'Leaderboard'], ['/result', 'vote result']]) {
    await page.goto(base + route); await sleep(1300); await expectText(page, route, needle)
  }
  // the header clock counts up like the projector and the rules ("hands off at 22:00")
  const shown = (await page.getByLabel('Round clock').innerText()).match(/R\d·(\d+):(\d+)/)
  if (shown) {
    const { event } = await (await fetch(base + '/api/projector')).json()
    const apart = Math.abs(event.rt - (Number(shown[1]) * 60 + Number(shown[2])))
    if (apart <= 5 * event.scale) ok('the header clock agrees with the round clock'); else fail(`the header clock is ${Math.round(apart)} s off the round clock`)
  }
  // a held key repeats: the role must open while the key is down, and never after it was let go
  await page.goto(base + '/role')
  const hold = page.locator('button[aria-describedby=reveal-rules]')
  await hold.focus()
  await page.keyboard.down('Space'); await sleep(250)
  await page.keyboard.down('Space'); await page.keyboard.up('Space'); await sleep(1200)
  if (await hold.isVisible()) ok('a short key press reveals nothing'); else fail('the role opened after the key was released')
  await page.keyboard.down('Space')
  for (let i = 0; i < 12; i++) { await sleep(100); await page.keyboard.down('Space') }
  if (await hold.isVisible()) fail('holding Space does not reveal the role'); else ok('holding Space reveals the role')
  await page.keyboard.up('Space')
  await page.goto(base + '/lobby'); await sleep(900)
  await checkSignOut(page, 'team')
  await ctx.close()

  // Private downloads must still work without handing a bearer token to the address bar.
  ctx = await browser.newContext()
  page = await ctx.newPage(); watch(page, 'admin')
  await page.goto(base + '/admin')
  await page.fill('input[type=text]', 'admin')
  await page.fill('input[type=password]', process.env.AMONGUS_STAFF_PASSWORD || 'demo')
  await page.click('button[type=submit]')
  const showPin = page.getByRole('button', { name: 'Show PIN for T01', exact: true })
  await showPin.waitFor()
  const roleCells = async () => (await page.locator('table tbody tr td:nth-child(5)').allInnerTexts()).join(' ')
  if (/impostor/i.test(await roleCells())) fail('staff roster has exposed roles'); else ok('staff roster hides roles by default')
  await page.getByRole('button', { name: 'Show roles' }).click()
  if (/impostor/i.test(await roleCells())) ok('the admin can show the roles'); else fail('Show roles shows nothing')
  if (/^[^0-9]+$/.test((await showPin.innerText()).trim())) ok('staff roster hides PINs by default'); else fail('staff roster has an exposed PIN')
  await showPin.click()
  const hidePin = page.getByRole('button', { name: /Hide PIN .* for T01/ })
  await hidePin.waitFor()
  await hidePin.click()
  await showPin.waitFor()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'totals.csv' }).click()
  const file = await download
  if (file.suggestedFilename() === 'totals.csv' && !(await file.failure())) ok('admin CSV downloaded')
  else fail('admin CSV download failed')
  const popup = page.waitForEvent('popup')
  await page.getByRole('button', { name: 'Print team cards and ballots' }).click()
  const cards = await popup
  await cards.getByRole('heading', { name: 'Team cards' }).waitFor()
  if (cards.url().startsWith('blob:') && await cards.locator('.card').count()) ok('printable team cards opened')
  else fail('printable cards missing')
  await cards.close()
  const scoring = page.getByRole('region', { name: 'Round scoring' })
  await scoring.getByText('Uploads are off for this event.').waitFor()
  await page.setViewportSize({ width: 390, height: 844 })
  // The showcase has no sandbox uploads. Feed the console a synthetic snapshot to exercise the live queue UI.
  await page.route('**/api/admin/overview', async (route) => {
    const response = await route.fetch()
    const data = await response.json()
    data.uploads = true
    data.scoring = { round: 1, teams: 12, received: 10, missing: 2, scored: 7, queued: 1, running: 0, errors: 1, late: 1 }
    data.queue = { running: 1, queued: 2 }
    data.compiler = { enabled: true, workers: 2, running: 0, queued: 3, teams: 3, completed: 0, cache_hits: 0, waiting_for_scoring: true }
    await route.fulfill({ response, json: data })
  })
  await scoring.getByText('Scoring in progress').waitFor()
  const progress = scoring.getByRole('progressbar', { name: 'Teams whose latest upload was scored' })
  if (await progress.getAttribute('value') === '7' && await progress.getAttribute('max') === '12'
      && await scoring.getByText('1 running · 2 queued').isVisible()
      && await scoring.getByRole('link', { name: 'Review late uploads' }).isVisible()
      && await page.getByText('Waiting for scoring', { exact: true }).isVisible()
      && await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1) {
    ok('admin distinguishes team scoring, worker backlog and paused compiler jobs on a phone')
  } else fail('admin scoring progress or mobile layout is incorrect')
  await page.unroute('**/api/admin/overview')
  await checkSignOut(page, 'staff')
  await ctx.close()

  // 3. the screen tour: twelve screens of sample data
  ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  page = await ctx.newPage(); watch(page, 'tour')
  await page.goto(base + '/'); await sleep(1200)
  const expects = ['AMONG', 'Team registration', 'Team login', 'Game lobby', 'Crewmate', 'Impostor', 'Round 4', 'Impostor', 'Clue reveal', 'Voting', 'was ejected', 'Victory podium']
  for (let n = 1; n <= 12; n++) {
    await page.getByRole('button', { name: /screen tour/i }).click(); await sleep(200)
    await page.getByRole('dialog').locator('li button').nth(n - 1).click(); await sleep(n === 5 || n === 6 || n === 8 ? 2400 : 1500)
    await expectText(page, `tour screen ${n}`, expects[n - 1])
  }
  // the tour also answers the registration form (it once threw while rendering and blanked the page) ...
  await page.getByRole('button', { name: /screen tour/i }).click(); await sleep(200)
  await page.getByRole('dialog').locator('li button').nth(1).click(); await sleep(900)
  await page.fill('input[placeholder="e.g. ByteBandits"]', 'Tour Team'); await page.selectOption('select >> nth=0', 'beginner')
  await page.fill('input[aria-label="Participant 1 (squad lead) name"]', 'Ada'); await page.fill('input[aria-label="Participant 1 (squad lead) e-mail"]', 'ada@example.edu')
  await page.fill('input[aria-label="Participant 2 (co-pilot) name"]', 'Lin'); await page.check('input[type=checkbox]'); await page.click('button[type=submit]'); await sleep(1200)
  await expectText(page, 'tour registration', 'Registration confirmed')
  await page.getByRole('button', { name: /enter the lobby/i }).click(); await sleep(1500)
  if (new URL(page.url()).pathname === '/lobby') ok('tour registration reaches the lobby'); else fail('tour registration did not reach /lobby')
  if (await page.evaluate(() => localStorage.getItem('amongus.team'))) fail('the tour signed a real session in'); else ok('the tour signs nobody in')
  // ... and it does not trap the projector, which has no way out of it
  await page.goto(base + '/projector'); await sleep(2200)
  if ((await text(page)).includes('no sample data')) fail('the projector is trapped inside the tour'); else ok('the projector ignores the tour')
  await expectText(page, 'projector', 'Who is still in')
  await ctx.close()

  // 4. a phone: nothing scrolls sideways
  ctx = await browser.newContext({ viewport: { width: 390, height: 844 } })
  page = await ctx.newPage(); watch(page, 'phone')
  for (const route of ['/', '/register', '/login']) {
    await page.goto(base + route); await sleep(900)
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    if (over <= 1) ok(`phone ${route} fits the width`); else fail(`phone ${route} scrolls sideways by ${over}px`)
  }
  // The phone menu also links back to the event guide from the login page.
  await page.getByRole('button', { name: 'Page menu' }).click()
  await page.getByRole('link', { name: 'Rules', exact: true }).click()
  await page.waitForURL('**/#rules')
  await page.waitForFunction(() => {
    const rules = document.querySelector('#rules')
    return rules && rules.getBoundingClientRect().top < 100
  }, null, { timeout: 5000 })
  await page.locator('#rules summary').first().click()
  if (await page.locator('#rules details[open] p').isVisible()) ok('phone: the menu reaches the rules and expands an answer')
  else fail('phone: could not open a rule')
  await page.getByRole('button', { name: /open the screen tour/i }).click()
  if (await page.getByRole('dialog').locator('li button').count() === 13) ok('phone: the tour opens from the top bar with 13 screens'); else fail('phone: the tour list is missing')
  await page.keyboard.press('Escape')
  if (await page.getByRole('dialog').isVisible()) fail('phone: Escape did not dismiss the tour')
  await page.goto(base + '/')
  await page.getByRole('button', { name: 'Try as a Crewmate' }).click()
  await page.waitForURL('**/lobby')
  const action = await page.getByRole('link', { name: /go to the mission/i }).boundingBox()
  if (action && action.y >= 0 && action.y + action.height <= page.viewportSize().height - 56) ok('phone: the mission link fits above the bottom navigation')
  else fail('phone: team must scroll to reach the mission')
  await ctx.close()
} catch (error) {
  fail('script error: ' + error.message)
}
await browser.close()
console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PASSED')
process.exit(failures.length ? 1 : 0)
