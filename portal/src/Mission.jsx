import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import './mission/mission.css'
import { Scene } from './art.jsx'
import { ToolsTab } from './play.jsx'
import { Card, Chip, Icon, Mono, Rich, Ring, Timeline } from './ui.jsx'
import { api, mmss } from './api.js'
import { patchedLinesOf, useRunnerPhase, useWarmRunner, useWorkspace } from './mission/workspace.js'
import { DropTimeline, FileList, FileTabs, MODULES, ModuleBar, OutputPanel, PatchAlert, SaveBadge, Spinner, TestList, ago } from './mission/parts.jsx'

const Editor = lazy(() => import('./mission/Editor.jsx'))  // CodeMirror is only fetched by a team that opens its workspace

const STANDBY = { setup: 'The event has not started. Take your seat and wait for the MC.', break: 'Break. The next release stays locked until the MC starts the clock.', finished: 'The event is over. Check the leaderboard and watch the projector for the reveal.' }
const kbd = 'rounded border border-b-2 border-white/25 bg-white/[.06] px-1.5 py-0.5 font-mono text-[.68rem] font-bold text-ink'

function Row({ label, children }) {
  return <div className="flex items-center justify-between gap-3 rounded-lg border border-white/[.06] bg-black/25 px-3 py-2 text-sm"><span className="font-semibold text-muted">{label}</span><span className="text-right font-extrabold">{children}</span></div>
}

function Line({ cmd, tone = 'dim', children, at }) {
  const color = { ok: 'text-mint', bad: 'text-coral', dim: 'text-muted' }[tone]
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 border-b border-white/[.05] py-2 last:border-0">
      <span className="font-mono text-[.8rem] font-bold text-cyan">$ {cmd}</span>
      <span className={`min-w-0 flex-1 font-mono text-[.8rem] ${color}`}>{children}</span>
      {at ? <span className="font-mono text-[.7rem] text-muted">{ago(at)}</span> : null}
    </div>
  )
}

/** The laptop workflow: what the ship client has reported. Shown when a team works with `ship`, or when the server has no browser workspace. */
function ShipPanel({ state, toast }) {
  const ev = state.event
  const m = state.mission
  const tests = m.tests
  const copy = (text) => navigator.clipboard?.writeText(text).then(() => toast('Copied to the clipboard.', 'ok', 'COPIED')).catch(() => {})
  return (
    <section className="hull flex flex-col p-0" aria-label="Ship terminal">
      <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-2.5">
        <div className="flex items-center gap-2 font-mono text-xs font-bold"><Icon name="terminal" size={15} className="text-cyan" />ship <span className="text-muted">· zone {state.team.zone} laptop</span></div>
        <Chip tone={state.uploads ? 'mint' : 'amber'}>{state.uploads ? 'Uploads on' : 'Uploads off on this server'}</Chip>
      </div>
      <div className="bg-[#040913] px-4 py-2">
        <Line cmd="ship doctor" tone={m.doctor ? (m.doctor.ok ? 'ok' : 'bad') : 'dim'} at={m.doctor?.at}>{m.doctor ? (m.doctor.ok ? 'every check passed' : 'a check failed: run it again') : 'not run yet'}</Line>
        <Line cmd="ship start" tone="ok">release R{ev.round} ready</Line>
        <Line cmd="ship watch" tone={m.drops ? 'ok' : 'dim'}>{m.drops ? `${m.drops} signed patch${m.drops === 1 ? '' : 'es'} dropped in your zone this round` : 'listening for signed patches'}</Line>
        <Line cmd="ship test" tone={tests ? (tests.failed ? 'bad' : 'ok') : 'dim'} at={tests?.at}>{tests ? `${tests.passed} passing · ${tests.failed} failing` : 'no run yet'}</Line>
        <Line cmd="ship upload" tone={m.upload ? (m.upload.late ? 'bad' : 'ok') : 'dim'} at={m.upload?.at}>{m.upload ? `${m.upload.status}${m.upload.late ? ' · late' : ' · on time'}` : state.uploads ? 'goes up automatically at 22:00' : 'switched off on this server'}</Line>
      </div>
      <div className="flex flex-wrap gap-2 border-t border-white/10 px-4 py-3">
        {['ship doctor', 'ship start', 'ship watch', 'ship test'].map((c) => <button key={c} type="button" onClick={() => copy(c)} className="btn btn-ghost !min-h-8 !px-3 !text-[.64rem] !normal-case !tracking-normal"><Mono>{c}</Mono><Icon name="check" size={11} className="ml-1.5 inline opacity-60" /></button>)}
      </div>
    </section>
  )
}

function ClockCard({ ev, rt }) {
  const nextWindow = (ev.windows || []).find((w) => w > rt)
  return (
    <section className="hull flex flex-col gap-4 p-5" aria-label="Round clock">
      <div className="flex flex-wrap items-center gap-6">
        <Ring value={rt / ev.round_seconds} size={170}><Mono className="text-3xl font-bold leading-none">{mmss(ev.round_seconds - rt)}</Mono><span className="mt-1 text-[.7rem] font-bold text-muted">left of 30:00</span></Ring>
        <div className="flex min-w-56 flex-1 flex-col gap-2">
          <div className="font-display text-2xl font-bold">{nextWindow ? `Next drop window at ${mmss(nextWindow)}` : rt < ev.hard_stop ? 'No more drops this round' : 'Hands off the keyboard'}</div>
          <p className="m-0 text-sm font-semibold leading-relaxed text-muted">Patches from other teams can land in your code at minutes 4, 9 and 14. Read every diff before you trust it. Hard stop and auto-upload at 22:00.{ev.paused ? ' The clock is paused.' : ''}</p>
        </div>
      </div>
      <Timeline rt={rt} total={ev.round_seconds} windows={ev.windows} stop={ev.hard_stop} discussion={ev.discussion_at} voting={ev.voting_at} />
    </section>
  )
}

const RUN_COMMANDS = { java: '$ java testkit.Judge --tests tests', cpp: '$ g++ -std=c++20 ... && ./tests', c: '$ gcc -std=c11 ... && ./tests' }

export function LanguagePicker({ languages, value, onPick, label = 'Language' }) {
  if (!languages || languages.length < 2) return null
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap justify-center gap-2">
      {languages.map((lang) => {
        const on = lang.id === value
        return (
          <button key={lang.id} type="button" role="radio" aria-checked={on} onClick={() => onPick(lang.id)}
            className={`min-h-10 rounded-lg border px-4 font-mono text-[.82rem] font-bold transition-colors ${on ? 'border-cyan bg-cyan/[.16] text-cyan shadow-[inset_0_0_0_1px_var(--color-cyan)]' : 'border-white/15 bg-black/25 text-muted hover:border-cyan/50 hover:text-ink'}`}>
            {lang.label}
          </button>
        )
      })}
    </div>
  )
}

function Launch({ ws, state }) {
  const [language, setLanguage] = useState(null)
  const chosen = language || ws.language
  const label = ws.languages.find((l) => l.id === chosen)?.label || 'Python'
  return (
    <section className="hull hull-cyan flex flex-col items-center gap-4 px-6 py-9 text-center max-lg:order-1" aria-label="Start coding">
      <h2 className="title m-0 text-4xl"><span className="skew">CODE IN YOUR BROWSER</span></h2>
      <p className="m-0 max-w-xl text-[.95rem] font-semibold leading-relaxed text-muted">Your team's copy of Orbit Mart is ready: the five parts of the shop, the visible tests with a Run button, and an upload to the sandbox. Sabotage patches land in this workspace on the server, exactly as they would on a laptop. Two teammates can open it at once.</p>
      {ws.languages.length > 1 && (
        <div className="flex flex-col items-center gap-2">
          <span className="text-xs font-extrabold uppercase tracking-wider text-muted">Pick the language your team codes in</span>
          <LanguagePicker languages={ws.languages} value={chosen} onPick={setLanguage} />
          <span className="max-w-md text-xs font-semibold text-muted">Same shop, same bugs, same tests in every language. You can change it until your team saves its first edit of the round.</span>
        </div>
      )}
      <button type="button" className="btn btn-primary !min-h-12 !px-8 !text-base" onClick={() => ws.openWorkspace(chosen)}><Icon name="code" size={18} />Start coding in {label}</button>
      {!state.uploads && <p className="m-0 max-w-md text-sm font-bold text-amber">Uploads are off. {chosen === 'python' ? 'Run visible tests in your browser.' : 'You can edit this language here. Switch to Python to run tests.'}</p>}
      <p className="m-0 max-w-xl text-xs font-semibold leading-relaxed text-muted">Prefer your own editor? Keep using the <Mono className="text-cyan">ship</Mono> client on your laptop. Opening the workspace moves this round's patches here, so they never land twice.</p>
    </section>
  )
}

export default function Mission(props) {
  const { team, event } = props.state
  return <RoundWorkspace key={`${team.id}.${event.round}`} {...props} />
}

function RoundWorkspace({ state, rt, toast }) {
  const ev = state.event
  const m = state.mission || { brief: [], tests: null, doctor: null, upload: null, attempts: 0, drops: 0 }
  const running = ev.status === 'running'
  const enabled = !!state.workspace?.enabled
  const ws = useWorkspace({ team: state.team.id, enabled, running, round: ev.round, rev: state.workspace?.rev, teamLanguage: state.workspace?.language, rt, hardStop: ev.hard_stop, toast })
  const phase = useRunnerPhase()
  useWarmRunner(enabled && running && ws.open && !ws.onServer)  // Python boots in the browser; Java runs on the server
  const [activePath, setActivePath] = useState(null)
  const editor = useRef(null)
  const autoRan = useRef(false)

  const files = ws.files
  useEffect(() => { if (ws.open && m.upload) ws.reload() }, [m.upload?.status, m.upload?.at])  // the server uploads at the hard stop by itself: pick that up
  // the visible tests run once when the workspace opens, so the numbers on screen are always the real ones (it does not count as an attempt)
  useEffect(() => {
    if (ws.onServer) autoRan.current = false
    // (not for Java: it runs on the server, and 70 teams opening at once must not all compile at once)
    if (ws.open && ws.total && files.length && !autoRan.current && !ws.onServer) { autoRan.current = true; ws.runCode({ report: false }) }
  }, [ws.open, ws.total, files.length, ws.onServer])
  const active = files.find((f) => f.path === activePath) || files[0]
  const patchedLines = useMemo(() => (active ? patchedLinesOf(active.path, active.content, ws.patches) : []), [active?.path, active?.content, ws.patches])
  const browser = enabled && ws.open
  const locked = ws.locked || rt >= ev.hard_stop
  const commsDown = state.chaos?.card === 'comms_down' && state.chaos.ends_rt && rt < state.chaos.ends_rt
  const meltdown = (state.reactor || []).some((r) => r.zone === state.team.zone)
  const clueReady = !!state.clue

  const busy = ws.run.state === 'running'
  const unavailable = ws.onServer && !ws.codeRuns
  const canRun = !!active && !busy && !commsDown && !unavailable && !(ws.onServer && (locked || ws.conflict))
  const runLabel = { queued: 'Queued', running: 'Testing', retry: 'Waiting', reconnect: 'Connecting', preparing: 'Preparing' }
  const ran = ws.run.state === 'done'
  const modules = ran ? ws.run.modules : m.tests?.modules
  const passed = ran ? ws.run.passed : m.tests?.passed
  const failed = ran ? ws.run.failed : m.tests?.failed
  const total = ran ? ws.run.total : m.tests ? m.tests.passed + m.tests.failed : 0
  const pct = total ? Math.round((passed / total) * 100) : 0

  const fileTone = (f) => {
    if (patchedLinesOf(f.path, f.content, ws.patches).length) return 'amber'
    const r = modules?.[f.module]
    return r ? (r.failed ? 'coral' : 'mint') : 'muted'
  }
  const jump = (t) => {
    const hit = /^(.*):(\d+)$/.exec(t.where || '')
    const paths = files.map((f) => f.path)
    const home = files.find((f) => f.module === t.module)?.path
    const target = hit && paths.includes(hit[1]) ? hit[1] : home || null
    if (!target) return
    setActivePath(target)
    setTimeout(() => editor.current?.goTo(hit && hit[1] === target ? Number(hit[2]) : 1), 80)
  }
  const showPatch = (patch) => {
    const path = patch.files[0]
    setActivePath(path)
    setTimeout(() => {
      const file = files.find((f) => f.path === path)
      const first = file ? patchedLinesOf(path, file.content, [patch])[0] : 1
      editor.current?.goTo(first || 1)
    }, 80)
  }

  const submitHint = !state.uploads || !ws.uploads ? 'This server does not score uploads.' : locked ? 'The round is locked.' : ''
  const sub = ws.submission

  return (
    <>
      <Scene variant="deck" blur />
      <div className={`relative flex flex-col gap-5 ${browser ? 'max-md:pb-28' : ''}`}>
        <header className="hull hull-cyan flex flex-wrap items-center justify-between gap-4 px-5 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded bg-cyan px-2 py-1 font-display text-[.62rem] font-extrabold uppercase tracking-wider text-[#031018]">Screen 07</span>
            <h1 className="title text-3xl sm:text-4xl"><span className="skew">{ev.round ? `ROUND ${ev.round} — ${ev.title.toUpperCase()}` : 'STANDING BY'}</span></h1>
            <Chip tone="cyan"><i className="size-1.5 rounded-full bg-current" />Zone {state.team.zone}{state.team.ghost ? ' · ghost' : ''}</Chip>
          </div>
          <div className="flex w-full items-center gap-3 sm:w-auto sm:gap-4">
            <div className="min-w-0 flex-1 rounded-lg sm:min-w-48 sm:flex-none border border-white/10 bg-black/30 px-3 py-2">
              <div className="mb-1.5 flex justify-between gap-3 text-[.62rem] font-extrabold uppercase tracking-wider"><span>Task progress</span><span className="text-cyan">{total ? `${passed}/${total} (${pct}%)` : 'no run yet'}</span></div>
              <ModuleBar modules={modules} />
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-red/50 bg-[#2a0a10]/70 px-3 py-2"><Icon name="clock" size={16} className="text-red" /><span className="digits text-xl" aria-label="Round time left">{running ? mmss(ev.round_seconds - rt) : '--:--'}</span></div>
          </div>
        </header>

        {!running ? (
          <Card title="Standing by"><p className="m-0 text-sm font-semibold text-muted">{STANDBY[ev.status]}</p><Chip tone="muted">server status: {ev.status}</Chip></Card>
        ) : enabled && !ws.loaded && !ws.loadError ? (
          <Card title="Opening your workspace"><div className="flex items-center gap-3 text-sm font-semibold text-muted"><Spinner />Fetching your team's files…</div></Card>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[17.5rem_minmax(0,1fr)_18.5rem]">
            {/* ------------------------------------------------------------------ left */}
            <div className="contents lg:flex lg:flex-col lg:gap-5">
              <Card title="Task & objectives" tone="cyan" className="max-lg:order-6">
                <p className="m-0 text-sm font-semibold leading-relaxed text-ink"><Rich text={m.brief[0] || 'Fix the defects in the Orbit Mart release.'} /></p>
                <ul className="m-0 flex list-none flex-col gap-2 border-t border-white/10 p-0 pt-3 text-sm font-semibold text-muted">
                  {m.brief.slice(1).map((b) => <li key={b} className="flex gap-2"><i className="mt-1.5 size-1.5 shrink-0 rounded-full bg-cyan" /><span><Rich text={b} /></span></li>)}
                </ul>
              </Card>
              {browser ? (
                <>
                  <Card title="Files" className="max-lg:hidden"><FileList files={files} active={active?.path} onPick={setActivePath} status={fileTone} /></Card>
                  <Card title="Test cases" aside={ran ? <Chip tone={failed ? 'coral' : 'mint'}>{passed}/{total} passing</Chip> : null} className="max-lg:order-5">
                    {ran ? <TestList tests={ws.run.tests} onJump={jump} /> : busy ? <p className="m-0 text-sm text-muted">Results will appear here automatically.</p> : <p className="m-0 text-sm font-semibold leading-relaxed text-muted">Press <strong className="text-ink">Run code</strong> to see every visible test here, with the reason each one fails.</p>}
                  </Card>
                </>
              ) : (
                <Card title="Orbit Mart modules" className="max-lg:order-5">
                  <ul className="m-0 flex list-none flex-col gap-2 p-0">
                    {MODULES.map((mod) => {
                      const r = m.tests?.modules?.[mod]
                      return (
                        <li key={mod} className="flex items-center gap-3 rounded-lg border border-white/10 bg-black/25 px-3 py-2">
                          <Icon name="code" size={15} className="text-cyan" /><Mono className="min-w-0 flex-1 truncate text-[.8rem] font-bold" title={`orbitmart/${mod}.py`}>{mod}.py</Mono>
                          {r ? <Chip tone={r.failed ? 'coral' : 'mint'}>{r.failed ? `${r.failed} failing` : `${r.passed} pass`}</Chip> : <Chip tone="muted">no run</Chip>}
                        </li>
                      )
                    })}
                  </ul>
                  <p className="m-0 text-xs font-semibold text-muted">{m.tests ? `Last ship test ${ago(m.tests.at)}. A hint, not the score.` : 'Run ship test on your laptop to see results here.'}</p>
                </Card>
              )}
            </div>

            {/* ------------------------------------------------------------------ centre */}
            <div className="contents lg:flex lg:min-w-0 lg:flex-col lg:gap-5">
              {meltdown && browser && !locked && (
                <section className="hull hull-alarm alarm flex flex-wrap items-center gap-3 px-4 py-3 max-lg:order-1" aria-label="Reactor meltdown">
                  <Icon name="alert" size={20} className="text-coral" /><span className="min-w-0 flex-1 text-sm font-bold text-[#f6d0d4]">Reactor meltdown in your zone: fix it, run the tests, then check it.</span>
                  <ReactorCheck toast={toast} save={ws.flush} />
                </section>
              )}
              {browser ? (
                <>
                  <section className="hull hull-cyan mission-editor flex flex-col overflow-hidden !p-0 max-lg:order-1" aria-label="Code editor">
                    <div className="flex items-center border-b border-cyan/20 bg-black/30">
                      <FileTabs files={files} active={active?.path} onPick={setActivePath} status={fileTone} />
                    </div>
                    <div className="flex items-center justify-between gap-3 border-b border-cyan/10 px-4 py-1.5 font-mono text-[.68rem] font-bold uppercase tracking-wider text-muted">
                      <span className="flex min-w-0 items-center gap-2">
                        {ws.canSwitch && ws.languages.length > 1 && !locked ? (
                          <select aria-label="Change language" value={ws.language} onChange={(e) => ws.openWorkspace(e.target.value)}
                            className="mission-language shrink-0 rounded-md border border-cyan/30 bg-hull px-2 py-1 font-mono text-xs font-bold normal-case text-cyan">
                            {ws.languages.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
                          </select>
                        ) : <span className="shrink-0 text-cyan">{ws.languages.find((l) => l.id === ws.language)?.label || 'Python'}</span>}
                        <span className="hidden truncate normal-case md:block" title={active?.path}>{active?.path}</span>
                      </span>
                      <SaveBadge save={ws.save} />
                    </div>
                    {(ws.recovered || (Object.keys(ws.drafts).length > 0 && ['error', 'locked'].includes(ws.save.state))) && (
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-amber/30 bg-amber/10 px-4 py-2 text-sm text-amber">
                        <span>{Object.keys(ws.drafts).length
                          ? ws.backedUp ? 'Unsaved edits are backed up in this tab.' : 'Unsaved edits are still in the editor. Keep this tab open.'
                          : 'Edits recovered and saved.'}</span>
                        {!locked && !ws.conflict && ws.save.state === 'error' &&
                          <button type="button" className="min-h-9 underline" onClick={async () => { if (await ws.reload()) await ws.flush() }}>Retry save</button>}
                      </div>
                    )}
                    {ws.conflict && (
                      <div role="alert" className="flex flex-wrap items-center gap-3 border-b border-coral/40 bg-coral/[.1] px-4 py-2.5 text-sm font-bold text-[#ffd0d0]">
                        <Icon name="alert" size={16} className="text-coral" />
                        <span className="min-w-52 flex-1">{ws.conflict.path.split('/').pop()} changed on the server while you were editing. Which copy do you want?</span>
                        <button type="button" className="btn btn-outline !min-h-9 !text-[.7rem]" onClick={() => ws.resolveConflict('server')}>Use the server's copy</button>
                        <button type="button" className="btn btn-ghost !min-h-9 !text-[.7rem]" disabled={locked} onClick={() => ws.resolveConflict('mine')}>Keep mine</button>
                      </div>
                    )}
                    {ws.setAside && !ws.conflict && (
                      <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-amber/30 bg-amber/10 px-4 py-2 text-sm text-amber">
                        <span className="min-w-0 flex-1">The other copy of {ws.setAside.path.split('/').pop()} is set aside, not lost.</span>
                        <button type="button" className="min-h-9 underline" disabled={locked} onClick={() => { setActivePath(ws.setAside.path); ws.restoreSetAside() }}>Use it instead</button>
                        <button type="button" className="min-h-9 underline" onClick={ws.forgetSetAside}>Dismiss</button>
                      </div>
                    )}
                    <div className="code-surface relative min-h-0 flex-1">
                      {active && (
                        <Suspense fallback={<div className="grid h-full place-items-center text-muted"><Spinner className="size-5" /></div>}>
                          <Editor ref={editor} path={active.path} value={active.content} readOnly={locked} patchedLines={patchedLines} label={`Code editor: ${active.path}`}
                            onChange={(text, path) => ws.edit(path, text)} onRun={canRun ? ws.runCode : undefined} onSave={ws.flush} />
                        </Suspense>
                      )}
                      {locked && <div className="absolute right-3 top-3 z-10 flex items-center gap-2 rounded-md border border-coral bg-[#3a0d14] px-3 py-1.5 font-mono text-[.7rem] font-bold uppercase tracking-wider text-coral"><Icon name="lock" size={13} />Hands off: locked at {mmss(ev.hard_stop)}</div>}
                    </div>
                  </section>
                  <div className="max-lg:order-2"><OutputPanel run={ws.run} phase={phase} total={ws.total} onServer={ws.onServer} unavailable={unavailable} limitSeconds={ws.onServer ? 20 : 25} command={RUN_COMMANDS[ws.language] || '$ pytest tests'} /></div>
                  <div className="mission-actions flex flex-wrap items-center justify-between gap-3 max-md:fixed max-md:inset-x-2 max-md:bottom-[4.3rem] max-md:z-30 max-md:rounded-xl max-md:border max-md:border-cyan/50 max-md:bg-[#071022]/95 max-md:p-2 max-md:shadow-[0_-8px_24px_rgba(0,0,0,.6)] md:sticky md:bottom-2 md:z-20 md:rounded-xl md:border md:border-cyan/30 md:bg-[#071022]/95 md:p-2 max-lg:order-3">
                    <div className="hidden min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1 text-xs font-bold text-muted md:flex">
                      {ran && !ws.run.stale ? <span className={failed ? 'text-coral' : 'text-mint'}>{failed ? `${failed} failed, ${passed} passed` : `All ${passed} visible tests pass`}</span> : null}
                      <span><kbd className={kbd}>Ctrl</kbd> + <kbd className={kbd}>Enter</kbd> run</span>
                      <span><kbd className={kbd}>Ctrl</kbd> + <kbd className={kbd}>S</kbd> save</span>
                      <span className="min-w-0 truncate">{sub || m.upload ? <>Last upload: <strong className="text-ink">{sub?.status || m.upload.status}</strong>{sub?.summary ? ` · ${sub.summary.hidden_passed} hidden checks passed` : ''} · {ago(sub?.received_at || m.upload.at)}</> : 'Not uploaded yet: your work goes up by itself at the hard stop.'}</span>
                    </div>
                    <div className="flex w-full items-center gap-2 md:w-auto">
                      <button type="button" className="btn btn-outline flex-1 md:flex-none md:min-w-36" onClick={ws.runCode} disabled={!canRun} aria-busy={busy} aria-keyshortcuts="Control+Enter Meta+Enter"
                        title={commsDown ? 'Comms Down temporarily disables tests.' : unavailable ? 'The server has disabled compilation.' : ws.onServer ? 'Run the visible tests on the game server' : 'Run the visible tests in your browser'}>
                        {busy ? <Spinner /> : <Icon name="play" size={14} />}
                        {commsDown ? `Comms down ${mmss(state.chaos.ends_rt - rt)}` : busy ? (ws.onServer ? runLabel[ws.run.stage] : 'Testing') : 'Run code'}
                      </button>
                      <button type="button" className="btn btn-primary flex-1 md:flex-none md:min-w-36" onClick={ws.submit} disabled={ws.submitting || !!submitHint} title={submitHint || 'Send your code to the sandbox for scoring'}>
                        {ws.submitting ? <Spinner /> : <Icon name="arrow" size={14} />}Submit fix
                      </button>
                    </div>
                  </div>
                </>
              ) : enabled ? (
                <>
                  <Launch ws={ws} state={state} />
                  <div className="max-lg:order-2"><ShipPanel state={state} toast={toast} /></div>
                </>
              ) : (
                <>
                  <div className="max-lg:order-1"><ClockCard ev={ev} rt={rt} /></div>
                  <div className="max-lg:order-2"><ShipPanel state={state} toast={toast} /></div>
                </>
              )}
              {ws.loadError && !ws.loaded && <Card title="Workspace"><p className="m-0 text-sm font-semibold text-coral">{ws.loadError}</p><button type="button" className="btn btn-outline !min-h-9 w-fit" onClick={ws.reload}>Try again</button></Card>}
            </div>

            {/* ------------------------------------------------------------------ right */}
            <div className="contents lg:flex lg:flex-col lg:gap-5">
              {browser && ws.newPatches[0] && <div className="max-lg:order-4"><PatchAlert patch={ws.newPatches[0]} more={ws.newPatches.length - 1} onShow={() => showPatch(ws.newPatches[0])} onAck={() => ws.ack(ws.newPatches[0].event)} /></div>}
              <Card title="Round info" className="max-lg:order-7">
                <Row label="Team"><Mono className="text-cyan">{state.team.id}</Mono> · {state.team.name}</Row>
                <Row label="Attempts"><Mono>{m.attempts}</Mono></Row>
                <Row label="Bug-fix score"><Mono className="text-mint">{state.scores.total} pts</Mono></Row>
                <Row label="Clue status">{clueReady ? <Chip tone="mint">Ready</Chip> : <Chip tone="amber"><i className="size-1.5 rounded-full bg-current" />Pending</Chip>}</Row>
              </Card>
              <Card title="Patch drops" aside={<Chip tone="muted">{m.drops} landed</Chip>} className="max-lg:order-8"><DropTimeline ev={ev} rt={rt} /></Card>
              <Card title="Ship systems status" className="max-lg:order-9">
                <Row label={`Zone ${state.team.zone} reactor`}>{meltdown ? <span className="text-coral">Meltdown</span> : <span className="text-mint">Online</span>}</Row>
                <Row label="Patches landed"><Mono>{m.drops}</Mono></Row>
                <Row label="Moderator"><Mono>mod{state.team.zone}</Mono></Row>
                <div>
                  <div className="mb-1.5 flex justify-between text-[.6rem] font-extrabold uppercase tracking-wider text-muted"><span>5-round progress</span><span>{ev.round} / {ev.total_rounds}</span></div>
                  <div className="grid grid-cols-5 gap-1.5">{Array.from({ length: ev.total_rounds }, (_, i) => <i key={i} className={`h-1.5 rounded ${i + 1 < ev.round ? 'bg-mint' : i + 1 === ev.round ? 'bg-cyan shadow-[0_0_8px_var(--color-cyan)]' : 'bg-white/10'}`} />)}</div>
                </div>
              </Card>
              <div className="max-lg:order-10">
                {state.chaos
                  ? <Card tone="gold" title="Chaos card"><div className="font-display text-xl font-bold">{state.chaos.text.split(':')[0]}</div><div className="text-sm font-semibold text-[#E8D9A8]">{state.chaos.text.split(':').slice(1).join(':').trim()}</div>{state.chaos.ends_rt && <Mono className="text-2xl font-bold text-amber">{mmss(state.chaos.ends_rt - rt)}</Mono>}</Card>
                  : <Card title="Chaos card"><p className="m-0 text-sm font-semibold text-muted">{ev.round === 1 ? 'Round 1 has no chaos card.' : "The MC will announce this round's card."}</p></Card>}
              </div>
            </div>
          </div>
        )}

        <section aria-label="Ship tools" className="flex flex-col gap-3">
          <div className="kicker">Ship tools</div>
          <ToolsTab state={state} toast={toast} onDone={ws.reload} files={browser ? files.map((f) => f.path) : undefined} current={browser ? active?.path : undefined} save={browser ? ws.flush : undefined} />
        </section>
      </div>
    </>
  )
}

function ReactorCheck({ toast, save }) {
  const [busy, setBusy] = useState(false)
  const check = async () => {
    setBusy(true)
    try {
      if (!await save()) throw new Error('Your latest edits are not saved yet. Settle that first, then check again.')  // the server checks its own copy
      const reply = await api('/api/workspace/reactor', { method: 'POST' })
      toast(reply.fixed ? 'The reactor is stable. Nice fix.' : 'Not fixed yet: one more hidden test must pass.', reply.fixed ? 'ok' : 'err', reply.fixed ? 'MELTDOWN STOPPED' : 'STILL CRITICAL')
    } catch (error) { toast(error.message, 'err') } finally { setBusy(false) }
  }
  return <button type="button" className="btn btn-outline-danger !min-h-9 !text-[.72rem]" onClick={check} disabled={busy}>{busy ? <Spinner /> : null}Check the fix</button>
}
