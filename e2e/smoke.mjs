// Browser smoke test against a running consolidated showcase server:
//   node e2e/smoke.mjs   (BASE_URL=http://127.0.0.1:8100 SHOT_DIR=docs/member-7/screenshots)
// Checks: Landing -> Registration -> Login -> Lobby -> Role Gate & Hold-to-Reveal (no role in localStorage/board) ->
// Mission -> Clues -> Voting -> Result -> Leaderboard -> Admin (PIN reveal/export/cards) -> Mod -> Projector ->
// Showcase quick-try (Impostor role + Sabotage dashboard) -> Mobile responsiveness (zero overflow) -> Offline assets (zero CDN).
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'

const base = process.env.BASE_URL || 'http://127.0.0.1:8100'
const shotDir = process.env.SHOT_DIR ? path.resolve(process.env.SHOT_DIR) : null
if (shotDir) fs.mkdirSync(shotDir, { recursive: true })

const failures = []
const externalReqs = []
const fail = (msg) => { failures.push(msg); console.log('FAIL ' + msg) }
const ok = (msg) => console.log('ok   ' + msg)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function snap(page, name, fullPage = false) {
  if (!shotDir) return
  await page.screenshot({ path: path.join(shotDir, name), fullPage })
}

const browser = await chromium.launch()
const watch = (page, label) => {
  const checkUrl = (raw) => {
    try {
      const u = new URL(raw)
      if (u.searchParams.has('token')) fail(`[${label}] credential in URL`)
      if ((u.protocol === 'http:' || u.protocol === 'https:') && u.origin !== new URL(base).origin) {
        externalReqs.push(`${label}: ${raw}`)
      }
    } catch {}
  }
  page.on('request', (r) => checkUrl(r.url()))
  page.on('websocket', (ws) => checkUrl(ws.url()))
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) fail(`[${label}] console.${m.type()}: ${m.text().slice(0, 160)}`) })
  page.on('pageerror', (e) => fail(`[${label}] pageerror: ${e.message.slice(0, 160)}`))
  page.on('response', (r) => {
    if (r.status() >= 400 && !/favicon/.test(r.url()) && !/\/api\/(login|role\/sabotage)$/.test(new URL(r.url()).pathname)) {
      fail(`[${label}] HTTP ${r.status()} ${r.url().replace(base, '')}`)
    }
  })
}

async function checkSignOut(page, kind) {
  const response = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/logout')
  await page.getByRole('button', { name: /Sign out/i }).first().click()
  if (!(await response).ok()) fail(kind + ' logout request failed')
  await page.waitForFunction((key) => !localStorage.getItem(key), 'amongus.' + kind)
  ok(kind + ' signed out')
}

const text = async (page) => (await page.locator('body').innerText()).replace(/\s+/g, ' ')
const expectText = async (page, label, needle) => {
  const t = await text(page)
  if (t.toLowerCase().includes(needle.toLowerCase())) ok(`${label} shows "${needle}"`)
  else fail(`${label} does not show "${needle}"`)
}

try {
  // 1. Visitor: landing -> registration -> lobby
  let ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  let page = await ctx.newPage(); watch(page, 'visitor')
  await page.goto(base + '/'); await sleep(1200)
  await expectText(page, 'landing', 'Code. Confuse. Detect. Dominate.')
  const heroBg = await page.locator('img[src*="hero-background.webp"]').last().evaluate((img) => ({ complete: img.complete, w: img.naturalWidth }))
  if (heroBg.complete && heroBg.w > 0) ok('hero-background.webp loaded crisp (' + heroBg.w + 'px)'); else fail('hero-background.webp failed to load')
  if (await page.locator('header nav button, header nav a').count() >= 5) ok('landing nav preserves all original links'); else fail('landing nav missing links')
  await snap(page, '01-landing-desktop.png', false)

  await page.getByRole('link', { name: /Join Game/i }).first().click()
  await page.waitForURL('**/register'); await sleep(800)
  const name = 'Smoke ' + String(Date.now()).slice(-6)
  await page.fill('input[placeholder="e.g. ByteBandits"]', name)
  await page.selectOption('select >> nth=0', 'intermediate')
  await page.fill('input[aria-label="Participant 1 (squad lead) name"]', 'Ada')
  await page.fill('input[aria-label="Participant 1 (squad lead) e-mail"]', 'ada@example.edu')
  await page.fill('input[aria-label="Participant 2 (co-pilot) name"]', 'Lin')
  await page.fill('input[type=tel]', '+91 98765 43210')
  await page.getByRole('checkbox').click()
  await page.click('button[type=submit]'); await sleep(1500)
  await expectText(page, 'registration', 'Registration Confirmed')
  const pin = (await page.locator('dd').nth(1).innerText()).trim()
  if (/^\d{4}$/.test(pin)) ok('registration shows a 4-digit PIN'); else fail('registration shows no PIN: ' + pin)
  await snap(page, '02-register-confirmed.png', false)
  await page.getByRole('button', { name: /Enter the Lobby/i }).click(); await sleep(1600)
  if (new URL(page.url()).pathname === '/lobby') ok('registered team enters /lobby'); else fail('registered team did not reach /lobby: ' + page.url())
  await ctx.close()

  // 2. Team login -> all game screens + confidentiality checks -> logout
  ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  page = await ctx.newPage(); watch(page, 'team')
  await page.goto(base + '/login'); await sleep(900)
  await snap(page, '03-login-desktop.png', false)
  await page.getByLabel('Team Code').fill('T05')
  const pinField = page.getByLabel('PIN', { exact: true })
  await pinField.fill('1005')
  await page.getByRole('button', { name: 'Show PIN' }).click()
  if (await pinField.getAttribute('type') === 'text') ok('PIN can be checked before sign-in'); else fail('PIN did not become visible')
  await page.getByRole('button', { name: 'Hide PIN' }).click()
  if (await pinField.getAttribute('type') !== 'password') fail('PIN did not become hidden again')
  await page.click('button[type=submit]'); await sleep(1800)
  if (new URL(page.url()).pathname === '/lobby') ok('T05 signs in cleanly'); else fail('T05 did not reach /lobby: ' + page.url())
  const navCount = await page.locator('header nav a').count()
  if (navCount === 6) ok('game nav has all 6 links'); else fail(`game nav has ${navCount} links, expected 6`)
  await snap(page, '04-lobby-desktop.png', false)

  for (const [route, needle, shot] of [
    ['/role', '0.7 seconds', '05-role-gate.png'],
    ['/mission', 'Round', '07-mission-desktop.png'],
    ['/clue-reveal', 'Clue Reveal', '09-clues-desktop.png'],
    ['/voting', 'Voting', '10-voting-desktop.png'],
    ['/result', 'Screen 11', '11-result-desktop.png'],
    ['/leaderboard', 'Leaderboard', '12-leaderboard-desktop.png'],
  ]) {
    await page.goto(base + route); await sleep(1300)
    await expectText(page, route, needle)
    if (shot) await snap(page, shot, false)
  }

  // Confidentiality check: verify no role stored client-side and no public role leaked via /api/board
  const storedRaw = await page.evaluate(() => JSON.stringify({ ls: localStorage, ss: sessionStorage }))
  if (!/impostor|detective|crewmate/i.test(storedRaw)) ok('no secret role persisted in browser storage'); else fail('role string found in browser storage!')
  const boardLeak = await page.evaluate(async () => {
    const t = JSON.parse(localStorage.getItem('amongus.team') || '{}').token
    const r = await fetch('/api/board', { headers: { Authorization: 'Bearer ' + t } }).then((x) => x.json())
    return !r.revealed && r.rows?.some((row) => 'role' in row && row.role != null)
  })
  if (!boardLeak) ok('/api/board hides secret roles prior to finale'); else fail('/api/board leaked secret role!')

  await checkSignOut(page, 'team')
  await ctx.close()

  // 3. Showcase Impostor reveal + Sabotage terminal check
  ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  page = await ctx.newPage(); watch(page, 'impostor')
  await page.goto(base + '/'); await sleep(1000)
  await page.getByRole('button', { name: 'Try as Impostor' }).click()
  await page.waitForURL('**/lobby'); await sleep(900)
  await page.goto(base + '/role'); await sleep(1000)
  const holdBtn = page.getByRole('button', { name: /hold.*decrypt/i })
  const box = await holdBtn.boundingBox()
  if (box) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await sleep(900)
    await page.mouse.up()
    await page.getByText('IMPOSTOR', { exact: true }).waitFor({ timeout: 5000 })
  }
  await expectText(page, 'impostor reveal', 'IMPOSTOR')
  await snap(page, '06-impostor-reveal.png', false)
  await page.goto(base + '/sabotage'); await sleep(1200)
  await expectText(page, 'sabotage terminal', 'SABOTAGE')
  await snap(page, '08-sabotage-desktop.png', false)
  await checkSignOut(page, 'team')
  await ctx.close()

  // 4. Member 8 Staff Consoles: Admin -> Mod -> Projector
  ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  page = await ctx.newPage(); watch(page, 'admin')
  await page.goto(base + '/admin')
  await page.fill('input[type=text]', 'admin')
  await page.fill('input[type=password]', process.env.AMONGUS_STAFF_PASSWORD || 'demo')
  await page.click('button[type=submit]'); await sleep(1300)
  const showPin = page.getByRole('button', { name: 'Show PIN for T01', exact: true })
  if (/^[^0-9]+$/.test((await showPin.innerText()).trim())) ok('staff roster hides PINs by default'); else fail('staff roster exposed PIN')
  await showPin.click()
  const hidePin = page.getByRole('button', { name: /Hide PIN .* for T01/ })
  await hidePin.waitFor()
  await hidePin.click()
  await showPin.waitFor()
  await snap(page, '13-admin-desktop.png', false)

  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'totals.csv' }).click()
  const file = await download
  if (file.suggestedFilename() === 'totals.csv' && !(await file.failure())) ok('admin CSV downloaded'); else fail('admin CSV failed')

  const popup = page.waitForEvent('popup')
  await page.getByRole('button', { name: 'Print team cards and ballots' }).click()
  const cards = await popup
  await cards.getByRole('heading', { name: 'Team cards' }).waitFor()
  if (cards.url().startsWith('blob:') && await cards.locator('.card').count()) ok('printable team cards opened'); else fail('printable cards missing')
  await cards.close()

  await page.goto(base + '/mod'); await sleep(1100)
  await expectText(page, 'mod console', 'Zone 1 console')
  await snap(page, '14-mod-desktop.png', false)
  await page.goto(base + '/admin'); await sleep(900)
  await checkSignOut(page, 'staff')

  await page.goto(base + '/projector'); await sleep(1800)
  await expectText(page, 'projector', 'Leaderboard')
  await snap(page, '15-projector-desktop.png', false)
  await ctx.close()

  // 5. Responsive verification: 1366x768 laptop and 390x844 phone
  ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } })
  page = await ctx.newPage(); watch(page, 'laptop')
  await page.goto(base + '/'); await sleep(900)
  const laptopOver = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  if (laptopOver <= 1) ok('laptop 1366x768 fits without horizontal overflow'); else fail(`laptop 1366x768 overflow ${laptopOver}px`)
  await ctx.close()

  ctx = await browser.newContext({ viewport: { width: 390, height: 844 } })
  page = await ctx.newPage(); watch(page, 'phone')
  for (const [route, shot] of [['/', 'mobile-01-landing.png'], ['/register', 'mobile-02-register.png'], ['/login', 'mobile-03-login.png']]) {
    await page.goto(base + route); await sleep(900)
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    if (over <= 1) ok(`phone ${route} fits width`); else fail(`phone ${route} horizontal overflow ${over}px`)
    await snap(page, shot, false)
  }
  await page.goto(base + '/'); await sleep(1000)
  await page.getByRole('button', { name: 'Toggle navigation menu' }).click()
  await page.getByRole('button', { name: 'Rules', exact: true }).click()
  await sleep(600)
  await expectText(page, 'phone rules', 'Prize Pool')
  await ctx.close()

  if (externalReqs.length === 0) ok('offline compatibility verified: zero external CDN/network requests')
  else fail('external network requests detected: ' + externalReqs.slice(0, 5).join(', '))
} catch (error) {
  fail('script error: ' + error.message)
}

await browser.close()
console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PASSED')
process.exit(failures.length ? 1 : 0)
