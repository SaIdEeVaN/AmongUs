import { Scene } from './art.jsx'
import { ToolsTab } from './play.jsx'
import { Card, Chip, Icon, Mono, Rich, Ring, Timeline } from './ui.jsx'
import { mmss, serverNow } from './api.js'

const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports']
const STANDBY = { setup: 'The event has not started. Run `ship doctor`, take your seat and wait for the MC.', break: 'Break. The next release stays locked until the MC starts the clock.', finished: 'The event is over. Check the leaderboard and watch the projector for the reveal.' }

function ago(ts) {
  if (!ts) return ''
  const s = Math.max(0, Math.round(serverNow() - ts))
  return s < 10 ? 'just now' : s < 90 ? `${s}s ago` : `${Math.round(s / 60)} min ago`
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

function Row({ label, children }) {
  return <div className="flex items-center justify-between gap-3 rounded-lg border border-white/[.06] bg-black/25 px-3 py-2 text-sm"><span className="font-semibold text-muted">{label}</span><span className="text-right font-extrabold">{children}</span></div>
}

export default function Mission({ state, rt, toast }) {
  const ev = state.event
  const m = state.mission || { brief: [], tests: null, doctor: null, upload: null, attempts: 0, drops: 0 }
  const running = ev.status === 'running'
  const tests = m.tests
  const total = tests ? tests.passed + tests.failed : 0
  const pct = total ? Math.round((tests.passed / total) * 100) : 0
  const nextWindow = (ev.windows || []).find((w) => w > rt)
  const meltdown = (state.reactor || []).some((r) => r.zone === state.team.zone)
  const clueReady = !!state.clue
  const copy = (text) => navigator.clipboard?.writeText(text).then(() => toast('Copied to the clipboard.', 'ok', 'COPIED')).catch(() => {})
  return (
    <>
      <Scene variant="deck" blur />
      <div className="relative flex flex-col gap-5">
        <header className="hull hull-cyan flex flex-wrap items-center justify-between gap-4 px-5 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded bg-cyan px-2 py-1 font-display text-[.62rem] font-extrabold uppercase tracking-wider text-[#031018]">Screen 07</span>
            <h1 className="title text-4xl"><span className="skew">{ev.round ? `ROUND ${ev.round} — ${ev.title.toUpperCase()}` : 'STANDING BY'}</span></h1>
            <Chip tone="cyan"><i className="size-1.5 rounded-full bg-current" />Zone {state.team.zone}{state.team.ghost ? ' · ghost' : ''}</Chip>
          </div>
          <div className="flex items-center gap-4">
            <div className="hidden min-w-44 rounded-lg border border-white/10 bg-black/30 px-3 py-2 sm:block">
              <div className="flex justify-between text-[.6rem] font-extrabold uppercase tracking-wider"><span>Visible tests</span><span className="text-cyan">{tests ? `${tests.passed}/${total} (${pct}%)` : 'no run yet'}</span></div>
              <div className="taskbar mt-1.5"><i style={{ width: `${pct}%` }} /></div>
            </div>
            <div className="flex items-center gap-2 rounded-lg border border-red/50 bg-[#2a0a10]/70 px-3 py-2"><Icon name="clock" size={16} className="text-red" /><span className="digits text-xl">{running ? mmss(ev.round_seconds - rt) : '--:--'}</span></div>
          </div>
        </header>

        {!running ? (
          <Card title="Standing by"><p className="m-0 text-sm font-semibold text-muted">{STANDBY[ev.status]}</p><Chip tone="muted">server status: {ev.status}</Chip></Card>
        ) : (
          <div className="grid gap-5 lg:grid-cols-[19rem_1fr_19rem]">
            <div className="flex flex-col gap-5">
              <Card title="Task & objectives" tone="cyan">
                <p className="m-0 text-sm font-semibold leading-relaxed text-ink"><Rich text={m.brief[0] || 'Fix the defects in the Orbit Mart release.'} /></p>
                <ul className="m-0 flex list-none flex-col gap-2 border-t border-white/10 p-0 pt-3 text-sm font-semibold text-muted">
                  {m.brief.slice(1).map((b) => <li key={b} className="flex gap-2"><i className="mt-1.5 size-1.5 shrink-0 rounded-full bg-cyan" /><span><Rich text={b} /></span></li>)}
                </ul>
              </Card>
              <Card title="Orbit Mart modules">
                <ul className="m-0 flex list-none flex-col gap-2 p-0">
                  {MODULES.map((mod) => {
                    const r = tests?.modules?.[mod]
                    return (
                      <li key={mod} className="flex items-center gap-3 rounded-lg border border-white/10 bg-black/25 px-3 py-2">
                        <Icon name="code" size={15} className="text-cyan" /><Mono className="min-w-0 flex-1 truncate text-[.8rem] font-bold" title={`orbitmart/${mod}.py`}>{mod}.py</Mono>
                        {r ? <Chip tone={r.failed ? 'coral' : 'mint'}>{r.failed ? `${r.failed} failing` : `${r.passed} pass`}</Chip> : <Chip tone="muted">no run</Chip>}
                      </li>
                    )
                  })}
                </ul>
                <p className="m-0 text-xs font-semibold text-muted">{tests ? `Last ship test ${ago(tests.at)}. A hint, not the score.` : 'Run ship test on your laptop to see results here.'}</p>
              </Card>
            </div>

            <div className="flex min-w-0 flex-col gap-5">
              <section className="hull flex flex-col gap-4 p-5" aria-label="Round clock">
                <div className="flex flex-wrap items-center gap-6">
                  <Ring value={rt / ev.round_seconds} size={170}><Mono className="text-3xl font-bold leading-none">{mmss(ev.round_seconds - rt)}</Mono><span className="mt-1 text-[.7rem] font-bold text-muted">left of 30:00</span></Ring>
                  <div className="flex min-w-56 flex-1 flex-col gap-2">
                    <div className="font-display text-2xl font-bold">{nextWindow ? `Next drop window at ${mmss(nextWindow)}` : rt < ev.hard_stop ? 'No more drops this round' : 'Hands off the keyboard'}</div>
                    <p className="m-0 text-sm font-semibold leading-relaxed text-muted">Patches from other teams can land on your laptop at minutes 4, 9 and 14. Read every diff before you trust it. Hard stop and auto-submit at 22:00.{ev.paused ? ' The clock is paused.' : ''}</p>
                  </div>
                </div>
                <Timeline rt={rt} total={ev.round_seconds} windows={ev.windows} stop={ev.hard_stop} discussion={ev.discussion_at} voting={ev.voting_at} />
              </section>
              <section className="hull flex flex-col p-0" aria-label="Ship terminal">
                <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-2.5">
                  <div className="flex items-center gap-2 font-mono text-xs font-bold"><Icon name="terminal" size={15} className="text-cyan" />ship <span className="text-muted">· zone {state.team.zone} laptop</span></div>
                  <Chip tone={state.uploads ? 'mint' : 'amber'}>{state.uploads ? 'Uploads on' : 'Public demo: uploads off'}</Chip>
                </div>
                <div className="bg-[#040913] px-4 py-2">
                  <Line cmd="ship doctor" tone={m.doctor ? (m.doctor.ok ? 'ok' : 'bad') : 'dim'} at={m.doctor?.at}>{m.doctor ? (m.doctor.ok ? 'every check passed' : 'a check failed: run it again') : 'not run yet'}</Line>
                  <Line cmd="ship start" tone="ok">release R{ev.round} ready</Line>
                  <Line cmd="ship watch" tone={m.drops ? 'ok' : 'dim'}>{m.drops ? `${m.drops} signed patch${m.drops === 1 ? '' : 'es'} applied this round` : 'listening for signed patches'}</Line>
                  <Line cmd="ship test" tone={tests ? (tests.failed ? 'bad' : 'ok') : 'dim'} at={tests?.at}>{tests ? `${tests.passed} passing · ${tests.failed} failing` : 'no run yet'}</Line>
                  <Line cmd="ship upload" tone={m.upload ? (m.upload.late ? 'bad' : 'ok') : 'dim'} at={m.upload?.at}>{m.upload ? `${m.upload.status}${m.upload.late ? ' · late' : ' · on time'}` : state.uploads ? 'goes up automatically at 22:00' : 'switched off on this public demo'}</Line>
                </div>
                <div className="flex flex-wrap gap-2 border-t border-white/10 px-4 py-3">
                  {['ship doctor', 'ship start', 'ship watch', 'ship test'].map((c) => <button key={c} type="button" onClick={() => copy(c)} className="btn btn-ghost !min-h-8 !px-3 !text-[.64rem] !normal-case !tracking-normal"><Mono>{c}</Mono><Icon name="check" size={11} className="ml-1.5 inline opacity-60" /></button>)}
                </div>
              </section>
            </div>

            <div className="flex flex-col gap-5">
              <Card title="Round info">
                <Row label="Team"><Mono className="text-cyan">{state.team.id}</Mono> · {state.team.name}</Row>
                <Row label="Attempts"><Mono>{m.attempts}</Mono></Row>
                <Row label="Team score"><Mono className="text-mint">{state.scores.total} pts</Mono></Row>
                <Row label="Clue status">{clueReady ? <Chip tone="mint">Ready</Chip> : <Chip tone="amber"><i className="size-1.5 rounded-full bg-current" />Pending</Chip>}</Row>
              </Card>
              <Card title="Ship systems status">
                <Row label={`Zone ${state.team.zone} reactor`}>{meltdown ? <span className="text-coral">Meltdown</span> : <span className="text-mint">Online</span>}</Row>
                <Row label="Patches landed"><Mono>{m.drops}</Mono></Row>
                <Row label="Moderator"><Mono>mod{state.team.zone}</Mono></Row>
                <Row label="Standing">{state.scores.rank ? `#${state.scores.rank} of ${state.scores.zone_size}` : '–'}</Row>
                <div>
                  <div className="mb-1.5 flex justify-between text-[.6rem] font-extrabold uppercase tracking-wider text-muted"><span>5-round progress</span><span>{ev.round} / {ev.total_rounds}</span></div>
                  <div className="grid grid-cols-5 gap-1.5">{Array.from({ length: ev.total_rounds }, (_, i) => <i key={i} className={`h-1.5 rounded ${i + 1 < ev.round ? 'bg-mint' : i + 1 === ev.round ? 'bg-cyan shadow-[0_0_8px_var(--color-cyan)]' : 'bg-white/10'}`} />)}</div>
                </div>
              </Card>
              {state.chaos
                ? <Card tone="gold" title="Chaos card"><div className="font-display text-xl font-bold">{state.chaos.text.split(':')[0]}</div><div className="text-sm font-semibold text-[#E8D9A8]">{state.chaos.text.split(':').slice(1).join(':').trim()}</div>{state.chaos.ends_rt && <Mono className="text-2xl font-bold text-amber">{mmss(state.chaos.ends_rt - rt)}</Mono>}</Card>
                : <Card title="Chaos card"><p className="m-0 text-sm font-semibold text-muted">{ev.round === 1 ? 'Round 1 has no chaos card.' : "The MC will announce this round's card."}</p></Card>}
            </div>
          </div>
        )}

        <section aria-label="Ship tools" className="flex flex-col gap-3">
          <div className="kicker">Ship tools</div>
          <ToolsTab state={state} toast={toast} />
        </section>
      </div>
    </>
  )
}
