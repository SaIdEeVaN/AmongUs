import { useEffect, useRef, useState } from 'react'
import { api, mmss, noteServerTime, roundTime, session, useLive, useNow } from './api.js'
import { Badge, Btn, Card, Chip, Field, Login, Mono, Ring, Tabs, Timeline, inputClass, useHold, useToast } from './ui.jsx'
import { Crew } from './crew.jsx'

const PHASE = {
  live: ['Live: hands on keyboards', 'mint'], clue: ['Clue reveal', 'cyan'], discussion: ['Discussion', 'amber'],
  voting: ['Voting is open', 'amber'], resolution: ['Resolution', 'violet'], ended: ['Round over', 'muted'],
  setup: ['Waiting for the MC', 'muted'], break: ['Break', 'muted'], finished: ['Event finished', 'violet'],
}
const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports']
const FILES = MODULES.map((m) => `orbitmart/${m}.py`)

export default function Team() {
  const [who, setWho] = useState(session.get('team'))
  const [error, setError] = useState('')
  if (!who) {
    return (
      <Login title="Among Us Live" subtitle="Enter the code and PIN printed on your team card." error={error}
        hint="sign in as T05 with PIN 1005, or any team T01 to T60 (PIN 1001 to 1060). The projector is at /projector."
        fields={[['code', 'Team code', 'text'], ['pin', 'PIN', 'password', 'numeric']]}
        onSubmit={async (v) => {
          try {
            const r = await api('/api/login', { method: 'POST', body: { code: v.code, pin: v.pin } })
            session.set('team', { token: r.token, team: r.team }); setWho(r)
          } catch (e) { setError(e.message) }
        }} />
    )
  }
  return <Portal />
}

function Portal() {
  const { data: state, error } = useLive('/api/state')
  const [tab, setTab] = useState(window.location.hash.slice(1) || 'mission')
  const [toast, toastView] = useToast()
  const now = useNow()
  useEffect(() => { if (state) noteServerTime(state.now) }, [state])
  useEffect(() => { window.location.hash = tab }, [tab])
  if (!state) return <div className="p-8 text-muted">{error ? error.message : 'Connecting…'}</div>
  const ev = state.event
  const rt = roundTime(ev, now)
  const phase = ev.status === 'running' ? ev.phase : ev.status
  const [label, tone] = PHASE[phase] || ['', 'muted']
  const tabs = [['mission', 'Mission'], ['role', 'Role'], ['tools', 'Tools'], ['meeting', 'Clue and vote'], ['score', 'Score']]
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5 p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Badge />
          <div>
            <h1 className="m-0 font-display text-xl font-bold sm:text-2xl">{ev.round ? `Round ${ev.round} of ${ev.total_rounds}: ${ev.title}` : 'Among Us Live'}</h1>
            <div className="text-sm text-muted">Orbit Mart · {state.team.zone ? `Zone ${state.team.zone}` : 'no zone yet'}{state.team.ghost ? ' · you are a ghost' : ''}</div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Chip tone={tone}>{label}</Chip>
          <Chip className="!pl-1.5"><Crew id={state.team.id} size={28} out={state.team.ghost} /><Mono className="text-cyan">{state.team.id}</Mono> · {state.team.name}</Chip>
          <button className="min-h-11 text-xs text-muted underline" onClick={() => { session.clear('team'); window.location.reload() }}>Sign out</button>
        </div>
      </header>
      {ev.notice && <div role="status" className="hull hull-gold px-5 py-3 text-sm font-extrabold text-[#ffe074]">{ev.notice}</div>}
      {state.reactor.map((r) => <ReactorBanner key={r.zone} r={r} rt={rt} mine={r.zone === state.team.zone} />)}
      {state.huddle && <div className="hull hull-gold px-5 py-3 text-sm font-extrabold text-[#ffe074]">Emergency huddle called in your zone: {mmss(state.huddle.until_rt - rt)} left. The clock keeps running.</div>}
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {tab === 'mission' && <Mission state={state} rt={rt} />}
      {tab === 'role' && <RoleTab state={state} toast={toast} />}
      {tab === 'tools' && <ToolsTab state={state} toast={toast} />}
      {tab === 'meeting' && <MeetingTab state={state} rt={rt} toast={toast} />}
      {tab === 'score' && <ScoreTab state={state} />}
      {toastView}
    </div>
  )
}

function ReactorBanner({ r, rt, mine }) {
  return (
    <>
      {mine && <div className="red-flash" aria-hidden="true" />}
      <section aria-label="Reactor alert" className="hull hull-alarm alarm relative flex flex-wrap items-center gap-4 overflow-hidden px-5 pb-4 pt-7">
        <div className="hazard-red absolute inset-x-0 top-0 h-2.5" />
        <svg width="40" height="40" viewBox="0 0 24 24" fill="#ffd23f" stroke="#04050c" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3 2.5 20h19L12 3Z" /><path d="M12 10v4M12 17.2v.01" stroke="#04050c" strokeWidth="2.2" /></svg>
        <div className="min-w-48 flex-1">
          <div className="outlined text-xl">Reactor meltdown, zone {r.zone}{mine ? ' (yours)' : ''}</div>
          <div className="text-sm font-bold text-[#f6d0d4]">{mine ? <>One new hidden test must pass. Run <Mono>ship reactor</Mono> when you think it is fixed. First three fixers earn +10.</> : 'Another zone is fighting a meltdown. Stay on your own code.'}</div>
        </div>
        <div className="screen px-4 py-1"><Mono className="text-4xl font-bold text-[#ff6b6b]">{mmss(r.ends_rt - rt)}</Mono></div>
      </section>
    </>
  )
}

function Mission({ state, rt }) {
  const ev = state.event
  const running = ev.status === 'running'
  const nextWindow = (ev.windows || []).find((w) => w > rt)
  if (!running) {
    const text = { setup: 'The event has not started. Run `ship doctor`, seat your team and wait for the MC.', break: 'Break. The next release stays locked until the MC starts the clock.', finished: 'The event is over. Watch the projector for the reveal wall and the results.' }[ev.status]
    return <Card title="Standing by"><p className="m-0 text-muted">{text}</p><Chip tone="muted">server status: {ev.status}</Chip></Card>
  }
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-7" aria-label="Round clock">
        <div className="flex flex-wrap items-center gap-7">
          <Ring value={rt / ev.round_seconds}>
            <Mono className="text-4xl font-bold leading-none">{mmss(ev.round_seconds - rt)}</Mono>
            <span className="mt-1 text-xs text-muted">left of 30:00</span>
          </Ring>
          <div className="flex min-w-56 flex-1 flex-col gap-2">
            <div className="font-display text-2xl font-bold">{nextWindow ? `Next drop window at ${mmss(nextWindow)}` : rt < ev.hard_stop ? 'No more drops this round' : PHASE[ev.phase]?.[0]}</div>
            <p className="m-0 text-sm leading-relaxed text-muted">Patches from other teams can land on your laptop at minutes 4, 9 and 14. Read every diff before you trust it. Hard stop and auto-submit at 22:00.{ev.paused ? ' The clock is paused.' : ''}</p>
          </div>
        </div>
        <Timeline rt={rt} total={ev.round_seconds} windows={ev.windows} stop={ev.hard_stop} discussion={ev.discussion_at} voting={ev.voting_at} />
      </Card>
      <Card title="Your laptop" className="lg:col-span-5">
        <div className="rounded-xl border border-line bg-ground p-3 font-mono text-xs leading-7 text-[#BFD0F5]">
          <div><span className="text-muted">1</span> ship doctor</div>
          <div><span className="text-muted">2</span> ship start <span className="text-muted"># fetch release R{ev.round}</span></div>
          <div><span className="text-muted">3</span> ship watch <span className="text-muted"># leave running</span></div>
          <div><span className="text-muted">4</span> ship test <span className="text-muted"># a hint, not the score</span></div>
        </div>
        <p className="m-0 text-sm text-muted">{state.uploads ? 'ship watch applies signed patches and uploads your work at 22:00.' : 'This is a public demo: uploads are switched off.'}</p>
      </Card>
      {state.chaos ? (
        <Card tone="gold" title="Chaos card" className="lg:col-span-7">
          <div className="flex items-center justify-between gap-4"><div><div className="font-display text-xl font-bold">{state.chaos.text.split(':')[0]}</div><div className="text-sm text-[#E8D9A8]">{state.chaos.text.split(':').slice(1).join(':').trim()}</div></div>
            {state.chaos.ends_rt && <Mono className="text-3xl font-bold text-amber">{mmss(state.chaos.ends_rt - rt)}</Mono>}</div>
        </Card>
      ) : <Card title="Chaos card" className="lg:col-span-7"><p className="m-0 text-sm text-muted">{ev.round === 1 ? 'Round 1 has no chaos card.' : 'The MC will announce this round\'s card.'}</p></Card>}
      <Card title="Standing" className="lg:col-span-5">
        <div className="flex items-baseline gap-3"><Mono className="text-4xl font-bold text-cyan">{state.scores.total}</Mono><span className="text-sm text-muted">points{state.scores.rank ? ` · #${state.scores.rank} of ${state.scores.zone_size} in your zone` : ''}</span></div>
      </Card>
    </div>
  )
}

// ----------------------------------------------------------------------------------------------- role
function RoleTab({ state, toast }) {
  const [info, setInfo] = useState(null)
  const touched = useRef(Date.now())
  const reveal = async () => {
    try { const r = await api('/api/role/reveal', { method: 'POST' }); touched.current = Date.now(); setInfo(r) } catch (e) { toast(e.message, 'err') }
  }
  const hold = useHold(700, reveal)
  useEffect(() => {
    if (!info) return undefined
    const id = setInterval(() => { if (Date.now() - touched.current > 12000) setInfo(null) }, 500)
    return () => clearInterval(id)
  }, [info])
  const bump = () => { touched.current = Date.now() }
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12" onPointerDown={bump} onKeyDown={bump}>
      <Card className="items-center self-start text-center lg:col-span-5" aria-label="Role reveal">
        <p className="m-0 text-sm text-muted">Hold to reveal. It hides itself after a few idle seconds, so nobody can read it over your shoulder.</p>
        {!info ? (
          <button {...hold.handlers} aria-label="Hold to reveal your role" disabled={!state.event.reveal_open}
            className="relative my-2 h-44 w-44 rounded-full border-0 bg-panel2 text-ink select-none touch-none">
            <svg width="176" height="176" viewBox="0 0 176 176" className="absolute inset-0" aria-hidden="true">
              <circle cx="88" cy="88" r="80" fill="none" stroke="#26345A" strokeWidth="8" />
              <circle cx="88" cy="88" r="80" fill="none" stroke="#FF6B7A" strokeWidth="8" strokeLinecap="round" strokeDasharray="503" strokeDashoffset={503 * (1 - hold.progress)} transform="rotate(-90 88 88)" />
            </svg>
            <span className="relative font-display text-xl font-bold">{state.event.reveal_open ? 'Keep holding' : 'Not open yet'}</span>
          </button>
        ) : <RoleCard info={info} onHide={() => setInfo(null)} />}
        <p className="m-0 text-xs text-muted">Every reveal is written to the audit log. Never say your role aloud.</p>
      </Card>
      <div className="flex flex-col gap-5 lg:col-span-7">
        {info?.role === 'impostor' && <Sabotage state={state} toast={toast} />}
        {info?.role === 'detective' && <Detective toast={toast} />}
        {info?.role === 'crewmate' && <Card title="Crewmate"><p className="m-0 text-sm text-muted">Fix the bugs, read every diff the server sends you, and watch the clue. Ship Scan, the Hint Token and your Revert Token are on the Tools tab.</p></Card>}
        {!info && <Card title="Locked"><p className="m-0 text-sm text-muted">Everything role-specific stays hidden until you reveal. This page looks the same for every team.</p></Card>}
      </div>
    </div>
  )
}

function RoleCard({ info, onHide }) {
  const tones = { impostor: ['border-coral bg-alarm', 'text-coral', 'IMPOSTOR'], detective: ['border-violet bg-panel2', 'text-violet', 'DETECTIVE'], crewmate: ['border-mint bg-go', 'text-mint', 'CREWMATE'] }
  const [box, text, name] = tones[info.role] || tones.crewmate
  return (
    <div className={`flex w-full flex-col gap-2 rounded-2xl border p-5 ${box}`}>
      <div className="text-xs font-semibold uppercase tracking-widest text-muted">You are</div>
      <div className={`font-display text-4xl font-bold ${text}`}>{name}</div>
      {info.ally && <div className="text-sm">Your one ally: <Mono className="font-bold">{info.ally.id}</Mono> {info.ally.name}. You do not know the third Impostor.</div>}
      {info.role === 'detective' && <div className="text-sm text-muted">You may ask the server one yes/no question a round. Share the answer, or lie.</div>}
      <Btn tone="outline" onClick={onHide}>Hide now</Btn>
    </div>
  )
}

function Sabotage({ state, toast }) {
  const { data, reload } = useLive('/api/role/sabotage', { interval: 2500 })
  const [vent, setVent] = useState(false)
  const [wild, setWild] = useState({ open: false, diff: '', note: '' })
  const [chat, setChat] = useState('')
  const [smear, setSmear] = useState({ open: false, target: '', text: '' })
  const inbox = useLive('/api/role/backchannel', { interval: 4000 })
  if (!data) return <Card title="Sabotage"><p className="m-0 text-muted">Loading…</p></Card>
  const act = async (fn, ok) => { try { await fn(); toast(ok); reload(); inbox.reload() } catch (e) { toast(e.message, 'err') } }
  const post = (path, body) => api(path, { method: 'POST', body })
  const tierTone = { minor: 'mint', major: 'amber', critical: 'coral' }
  const crew = (state.voting?.candidates || [])
  return (
    <Card title="Sabotage" aside={<div className="flex flex-wrap gap-2"><Chip>Budget <Mono className="text-cyan">{data.budget?.used} / {data.budget?.total}</Mono></Chip><Chip>Cooldown <Mono className="text-amber">{mmss(data.cooldown || 0)}</Mono></Chip></div>}>
      <div className="rounded-xl border border-line bg-ground p-4">
        <div className="mb-2 flex justify-between text-sm"><span className="font-semibold">Your heat</span><Mono className="text-amber">{data.heat?.total} of 7+</Mono></div>
        <div className="flex gap-1" role="img" aria-label={`Heat ${data.heat?.total} of 7`}>{Array.from({ length: 7 }, (_, i) => <div key={i} className={`h-2.5 flex-1 rounded ${i < (data.heat?.total || 0) ? 'bg-amber' : 'bg-line'}`} />)}</div>
        <div className="mt-2 text-xs text-muted">Heat sharpens the clue: 1-2 module, 3-4 plus drop window, 5-6 plus change type, 7+ plus cleared teams. It halves each round. Only you see this.</div>
      </div>
      {!data.open && <div className="rounded-lg border border-line bg-panel2 px-3 py-2 text-sm text-muted">{data.reason}</div>}
      <div className="flex flex-col gap-2">
        {data.menu?.map((m) => (
          <div key={m.id} className={`flex flex-wrap items-center gap-3 rounded-xl border bg-panel2 px-3 py-2.5 ${m.tier === 'critical' ? 'border-coral' : 'border-line'}`}>
            <Chip tone={tierTone[m.tier]} className="!rounded-md !px-2 !py-1 uppercase">{m.tier}</Chip>
            <div className="min-w-48 flex-1 text-sm font-medium">{m.title}<div className="text-xs font-normal text-muted">{m.module} · +{m.points} pts · heat {m.heat}{m.visible ? ' · visible in ship test' : ''}</div></div>
            <Btn tone={m.tier === 'critical' ? 'danger' : 'primary'} disabled={!data.open || !!m.locked} title={m.locked || ''}
              onClick={() => act(() => post('/api/role/sabotage', { patch: m.id, vent }), `${m.id} queued for ${data.next_window?.label || 'the next drop'}`)}>
              {m.tier === 'critical' ? 'Trigger meltdown' : data.next_window ? `Queue for ${mmss(data.next_window.at)}` : 'Closed'}
            </Btn>
          </div>
        ))}
        {data.herrings?.map((h) => (
          <div key={h.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-dashed border-[#3A4A75] bg-panel px-3 py-2.5">
            <Chip tone="muted" className="!rounded-md !px-2 !py-1 uppercase">herring</Chip>
            <div className="min-w-48 flex-1 text-sm font-medium">{h.title}<div className="text-xs font-normal text-muted">{h.module} · costs 1 budget · no points · no heat</div></div>
            <Btn tone="outline" disabled={!data.open} onClick={() => act(() => post('/api/role/sabotage', { patch: h.id, herring: true }), 'Red herring queued')}>Queue</Btn>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-panel2 px-3 text-sm font-semibold"><input type="checkbox" checked={vent} disabled={data.vent_used} onChange={(e) => setVent(e.target.checked)} /> Vent next sabotage{data.vent_used ? ' (used)' : ''}</label>
        <Btn tone="ghost" disabled={data.wildcard?.used || !data.open} onClick={() => setWild({ ...wild, open: !wild.open })}>Wildcard patch{data.wildcard?.used ? ' (used)' : ''}</Btn>
        <Btn tone="ghost" disabled={data.smear?.used} onClick={() => setSmear({ ...smear, open: !smear.open })}>Smear Tip (-{data.smear?.cost})</Btn>
        {data.last_stand?.available && <Btn tone="danger" onClick={() => { const c = data.menu.find((m) => m.tier === 'critical'); act(() => post('/api/role/sabotage', { patch: c.id, last_stand: true }), 'Last Stand launched') }}>Last Stand: free Critical</Btn>}
      </div>
      {wild.open && (
        <div className="flex flex-col gap-2 rounded-xl border border-line bg-ground p-3">
          <Field label="Unified diff (whitelisted files, under 15 lines, no os or subprocess)"><textarea className={`${inputClass} min-h-32 font-mono text-xs`} value={wild.diff} onChange={(e) => setWild({ ...wild, diff: e.target.value })} placeholder="diff --git a/orbitmart/billing.py b/orbitmart/billing.py ..." /></Field>
          <Field label="Note for the moderator"><input className={inputClass} value={wild.note} onChange={(e) => setWild({ ...wild, note: e.target.value })} /></Field>
          <Btn onClick={() => act(() => post('/api/role/wildcard', { diff: wild.diff, note: wild.note }), 'Wildcard sent to your moderator')}>Send for approval</Btn>
        </div>
      )}
      {smear.open && (
        <div className="flex flex-col gap-2 rounded-xl border border-line bg-ground p-3">
          <Field label="About which Crewmate team"><select className={inputClass} value={smear.target} onChange={(e) => setSmear({ ...smear, target: e.target.value })}><option value="">Choose…</option>{crew.map((c) => <option key={c.id} value={c.id}>{c.id} {c.name}</option>)}</select></Field>
          <Field label="The tip (shown as an unverified tip)"><input className={inputClass} maxLength={140} value={smear.text} onChange={(e) => setSmear({ ...smear, text: e.target.value })} /></Field>
          <Btn onClick={() => act(() => post('/api/role/smear', { target: smear.target, text: smear.text }), 'Tip posted')}>Post tip</Btn>
        </div>
      )}
      <div className="border-t border-line pt-3">
        <div className="mb-2 text-sm font-semibold">Back channel <span className="font-normal text-muted">({inbox.data?.left ?? 0} messages left this round, moderators can read them)</span></div>
        <div className="mb-2 flex max-h-32 flex-col gap-1 overflow-y-auto text-sm">
          {inbox.data?.messages?.map((m, i) => <div key={i} className={m.mine ? 'text-cyan' : 'text-violet'}>{m.mine ? 'You' : 'An ally'} (R{m.round}): {m.text}</div>)}
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); act(() => post('/api/role/backchannel', { text: chat }), 'Sent').then(() => setChat('')) }}>
          <input className={`${inputClass} flex-1`} maxLength={140} value={chat} onChange={(e) => setChat(e.target.value)} placeholder="Short message to your ally" aria-label="Back channel message" />
          <Btn type="submit" tone="ghost">Send</Btn>
        </form>
      </div>
      {data.queue?.length > 0 && <div className="border-t border-line pt-3 text-sm text-muted">Queued this round: {data.queue.map((q) => `${q.patch_id} (${q.status})`).join(', ')}. Your own laptop never receives your patches.</div>}
    </Card>
  )
}

function Detective({ toast }) {
  const [answer, setAnswer] = useState(null)
  const ask = async (module) => { try { setAnswer(await api('/api/role/detective', { method: 'POST', body: { module } })) } catch (e) { toast(e.message, 'err') } }
  return (
    <Card title="Detective" tone="cyan">
      <p className="m-0 text-sm text-muted">Once per round: "Was a sabotage dropped in module X this round?" The answer is private. You may share it, or lie.</p>
      <div className="flex flex-wrap gap-2">{MODULES.map((m) => <Btn key={m} tone="ghost" onClick={() => ask(m)}>{m}</Btn>)}</div>
      {answer && <div className="rounded-xl border border-violet bg-panel2 p-4 text-lg font-bold">{answer.module}: <span className={answer.answer ? 'text-coral' : 'text-mint'}>{answer.answer ? 'YES, a sabotage dropped there' : 'NO sabotage there'}</span></div>}
    </Card>
  )
}

// ----------------------------------------------------------------------------------------------- tools
function ToolsTab({ state, toast }) {
  const [scan, setScan] = useState(null)
  const [file, setFile] = useState(FILES[3])
  const [text, setText] = useState('')
  const run = async (fn, ok) => { try { const r = await fn(); if (ok) toast(ok(r)); return r } catch (e) { toast(e.message, 'err') } }
  const used = state.tools
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <Card title="Ship Scan" aside={<Chip tone="muted">once per round</Chip>}>
        <p className="m-0 text-sm text-muted">Share of Crewmate teams in your zone whose latest <Mono>ship test</Mono> run is all green, per module. A sabotage shows as a dip with no author.</p>
        <Btn onClick={async () => setScan(await run(() => api('/api/tools/scan')))} disabled={used.scan && !scan}>{used.scan ? 'Show last scan' : 'Run scan'}</Btn>
        {scan && <div className="flex flex-col gap-2">{scan.bars.map((b) => (
          <div key={b.module} className="flex items-center gap-3 text-sm"><span className="w-20 text-muted">{b.module}</span>
            <div className="h-3 flex-1 overflow-hidden rounded-full bg-line"><div className={`h-full ${b.share == null ? '' : b.share < 0.7 ? 'bg-coral' : 'bg-mint'}`} style={{ width: `${(b.share || 0) * 100}%` }} /></div>
            <Mono className="w-24 text-right text-xs text-muted">{b.share == null ? 'no data' : `${b.green}/${b.teams}`}</Mono></div>
        ))}<div className="text-xs text-muted">{scan.teams_reporting} teams have reported a test run.</div></div>}
      </Card>
      <Card title="Hint Token" aside={<Chip tone="amber">costs 5 pts</Chip>}>
        <p className="m-0 text-sm text-muted">Names a module that holds an organic bug. Keeps beginners in the game. One per round.</p>
        <Btn tone="ghost" disabled={used.hint} onClick={() => run(() => api('/api/tools/hint', { method: 'POST' }), (r) => `Look in the ${r.module} module (-${r.cost})`)}>{used.hint ? 'Used this round' : 'Use a Hint Token'}</Btn>
      </Card>
      <Card title="Revert Token" aside={<Chip tone="muted">once per game</Chip>}>
        <p className="m-0 text-sm text-muted">Restores one file to its round-start version. It undoes sabotage in that file and your own edits to it. Then run <Mono>ship revert FILE</Mono>.</p>
        <select className={inputClass} value={file} onChange={(e) => setFile(e.target.value)} aria-label="File to revert">{FILES.map((f) => <option key={f}>{f}</option>)}</select>
        <Btn tone="ghost" disabled={used.revert} onClick={() => run(() => api('/api/tools/revert', { method: 'POST', body: { file } }), (r) => `Token spent. Now run: ship revert ${r.file}`)}>{used.revert ? 'Spent' : 'Spend my Revert Token'}</Btn>
      </Card>
      <Card title="Emergency buzzer" aside={<Chip tone="muted">one press per game</Chip>}>
        <p className="m-0 text-sm text-muted">Calls a 60-second standing huddle in your zone. The clock keeps running; your moderator announces only the number of drops so far.</p>
        <Btn tone="outlineDanger" disabled={used.buzzer} onClick={() => run(() => api('/api/tools/buzzer', { method: 'POST' }), () => 'Huddle called')}>{used.buzzer ? 'Pressed' : 'Press the buzzer'}</Btn>
      </Card>
      <Card title="Raise a dispute" className="lg:col-span-2">
        <p className="m-0 text-sm text-muted">Tell your moderator what went wrong. They log it; the judges rule from the audit log at the start of the next round. The ruling is final.</p>
        <div className="flex gap-2"><input className={`${inputClass} flex-1`} value={text} onChange={(e) => setText(e.target.value)} placeholder="What happened?" aria-label="Dispute" />
          <Btn tone="ghost" onClick={async () => { if (await run(() => api('/api/dispute', { method: 'POST', body: { text } }), () => 'Logged')) setText('') }}>Send</Btn></div>
      </Card>
    </div>
  )
}

// ----------------------------------------------------------------------------------------------- meeting
function MeetingTab({ state, rt, toast }) {
  const v = state.voting
  const [pick, setPick] = useState(undefined)
  const [mod, setMod] = useState('')
  const [win, setWin] = useState('')
  useEffect(() => { if (v.mine) { setPick(v.mine.target ?? 'skip'); setMod(v.mine.module || ''); setWin(String(v.mine.window || '')) } }, [v.mine?.target, v.mine?.module, v.mine?.window])
  const submit = async () => {
    try { await api('/api/vote', { method: 'POST', body: { target: pick === 'skip' ? null : pick, module: mod || null, window: win ? Number(win) : null } }); toast('Vote locked in. You can change it until 29:00.') } catch (e) { toast(e.message, 'err') }
  }
  const ev = state.event
  return (
    <div className="flex flex-col gap-5">
      {state.clue ? (
        <Card tone="cyan" aria-label="Clue">
          <div className="flex flex-wrap justify-between gap-2"><span className="text-xs font-semibold uppercase tracking-widest text-cyan">Clue for zone {state.team.zone}, round {state.clue.round}</span><span className="text-xs text-muted">Approved by your moderator · source event on file</span></div>
          <p className="m-0 font-display text-2xl font-medium leading-snug sm:text-3xl">{state.clue.text}</p>
          {state.clue.notes.length > 0 && <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">{state.clue.notes.map((n, i) => (
            <div key={i} className={`rounded-xl border p-3 text-sm ${n.kind === 'smear' ? 'border-amber bg-gold' : 'border-line bg-ground'}`}>
              <div className={`mb-1 text-xs font-semibold uppercase tracking-widest ${n.kind === 'smear' ? 'text-amber' : 'text-violet'}`}>{n.kind === 'smear' ? 'Unverified tip' : 'Ghost whisper, screened'}</div>{n.text}</div>))}</div>}
        </Card>
      ) : <Card title="Clue"><p className="m-0 text-sm text-muted">{ev.status === 'running' ? `The clue appears on every team screen at 22:00 (${mmss(Math.max(0, ev.hard_stop - rt))} from now). Your moderator approves it first.` : 'No clue yet.'}</p></Card>}
      {state.team.ghost && <Whisper toast={toast} />}
      <Card title="Cast your vote" aside={<span className="text-xs text-muted">Opens 27:30 · locks 29:00 · most votes wins if it holds at least a third</span>}>
        {state.team.ghost ? <p className="m-0 text-sm text-muted">Ejected teams cannot vote. You can still fix bugs for half points and post one whisper a round.</p> : !v.open ? (
          <p className="m-0 text-sm text-muted">{v.mine ? `Your vote is in: ${v.mine.target || 'Skip'}.` : 'The vote form is not open right now.'}</p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {v.candidates.map((c) => (
                <button key={c.id} aria-pressed={pick === c.id} onClick={() => setPick(c.id)}
                  className={`min-h-16 rounded-xl border px-3.5 py-2.5 text-left text-sm ${pick === c.id ? 'border-2 border-cyan bg-[#0E3140]' : 'border-line bg-panel2'}`}>
                  <Mono className={`block text-base font-bold ${pick === c.id ? 'text-cyan' : ''}`}>{c.id}</Mono>{c.name}
                </button>))}
              <button aria-pressed={pick === 'skip'} onClick={() => setPick('skip')} className={`min-h-16 rounded-xl border border-dashed px-3.5 py-2.5 text-left text-sm ${pick === 'skip' ? 'border-2 border-cyan bg-[#0E3140]' : 'border-[#3A4A75] bg-panel'}`}>
                <span className="block text-base font-bold">Skip</span>counts as a vote, cannot eject</button>
            </div>
            <div className="flex flex-wrap items-end gap-4">
              <Field label="Module you suspect"><select className={inputClass} value={mod} onChange={(e) => setMod(e.target.value)}><option value="">Not sure</option>{v.modules.map((m) => <option key={m}>{m}</option>)}</select></Field>
              <Field label="Drop window"><select className={inputClass} value={win} onChange={(e) => setWin(e.target.value)}><option value="">Not sure</option>{v.windows.map((w) => <option key={w.id} value={w.id}>{w.label}</option>)}</select></Field>
              <Btn disabled={pick === undefined} onClick={submit}>Lock my vote{pick && pick !== 'skip' ? `: ${pick}` : pick === 'skip' ? ': Skip' : ''}</Btn>
            </div>
            <div className="border-t border-line pt-3 text-sm text-muted">A correct suspect earns +20, plus +5 when your module and window match. You can change your vote until 29:00.</div>
          </>
        )}
      </Card>
      {state.resolution && <Resolution r={state.resolution} />}
      {state.history.length > 0 && <Card title="Earlier clues">{state.history.map((h) => <div key={h.round} className="text-sm"><span className="text-muted">Round {h.round}:</span> {h.text}</div>)}</Card>}
    </div>
  )
}

function Resolution({ r }) {
  const reasons = { ejected: 'Most votes, and at least a third of the valid votes.', tie: 'A tie for most votes: nobody is ejected.', floor: 'The leader held under a third of the valid votes: nobody is ejected.', skip: 'Skip won: nobody is ejected.', no_votes: 'Nobody voted.' }
  return (
    <Card title="Resolution" tone={r.ejected ? 'alarm' : 'panel'}>
      <div className="text-sm text-muted">{reasons[r.reason] || ''} {r.valid} valid votes, {r.skips} skips.</div>
      <div className="flex flex-wrap gap-2">{r.counts.map((c) => <Chip key={c.id}><Mono className="text-cyan">{c.id}</Mono> {c.votes}</Chip>)}</div>
      {r.status === 'pending' && <div className="text-sm text-amber">Waiting for your moderator to confirm the ejection.</div>}
      {r.ejected && <div className="font-display text-2xl font-bold">{r.ejected.name} ({r.ejected.id}) was {r.ejected.role === 'impostor' ? <span className="text-coral">an IMPOSTOR</span> : r.ejected.role === 'detective' ? <span className="text-violet">the DETECTIVE</span> : <span className="text-mint">a CREWMATE</span>}.</div>}
    </Card>
  )
}

function Whisper({ toast }) {
  const [text, setText] = useState('')
  return (
    <Card title="Ghost whisper" aside={<Chip tone="violet">one per round, 10 words</Chip>}>
      <div className="flex gap-2"><input className={`${inputClass} flex-1`} value={text} onChange={(e) => setText(e.target.value)} placeholder="Ten words for the living" aria-label="Whisper" />
        <Btn tone="ghost" onClick={async () => { try { await api('/api/whisper', { method: 'POST', body: { text } }); toast('Sent for moderator screening'); setText('') } catch (e) { toast(e.message, 'err') } }}>Whisper</Btn></div>
    </Card>
  )
}

// ----------------------------------------------------------------------------------------------- score
const BUCKET_LABEL = { fixes: 'Bug fixes', 'sabotage fixes': 'Sabotage fixes', quality: 'Quality', votes: 'Votes', survival: 'Survival', bonuses: 'Bonuses', penalties: 'Penalties', adjustments: 'Adjustments' }
function ScoreTab({ state }) {
  const s = state.scores
  const rounds = Object.keys(s.by_round).sort()
  return (
    <div className="flex flex-col gap-5">
      <Card title="Total"><div className="flex items-baseline gap-3"><Mono className="text-5xl font-bold text-cyan">{s.total}</Mono><span className="text-muted">points{s.rank ? ` · #${s.rank} of ${s.zone_size} in zone ${state.team.zone}` : ''}</span></div></Card>
      {rounds.map((r) => {
        const rows = Object.entries(s.by_round[r])
        return (
          <Card key={r} title={`Round ${r}`} aside={<Mono className="text-lg font-bold">{rows.reduce((a, [, p]) => a + p, 0).toFixed(1)}</Mono>}>
            <div className="grid grid-cols-1 gap-x-6 gap-y-1 text-sm sm:grid-cols-2">{rows.map(([k, p]) => <div key={k} className="flex justify-between border-b border-line py-1"><span className="text-muted">{BUCKET_LABEL[k] || k}</span><Mono className={p < 0 ? 'text-coral' : ''}>{p > 0 ? '+' : ''}{p}</Mono></div>)}</div>
            {(s.lines[r] || []).map((l, i) => <div key={i} className="text-xs text-muted">{l.label}: <Mono className={l.points < 0 ? 'text-coral' : 'text-mint'}>{l.points}</Mono></div>)}
          </Card>
        )
      })}
      {rounds.length === 0 && <Card><p className="m-0 text-sm text-muted">Points appear here as your submissions are scored.</p></Card>}
    </div>
  )
}
