import { useState } from 'react'
import { api, mmss, useLive } from './api.js'
import { Btn, Card, Chip, Field, Icon, Mono, inputClass } from './ui.jsx'

const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports']
const FILES = MODULES.map((m) => `orbitmart/${m}.py`)

export function ReactorBanner({ r, rt, mine }) {
  return (
    <>
      {mine && <div className="red-flash" aria-hidden="true" />}
      <section aria-label="Reactor alert" className="hull hull-alarm alarm flex flex-wrap items-center gap-4 px-5 py-4">
        <span className="grid size-12 shrink-0 place-items-center rounded-xl border border-red/70 text-red shadow-[0_0_24px_rgba(255,59,59,.4)]"><Icon name="alert" size={26} /></span>
        <div className="min-w-48 flex-1">
          <div className="title text-3xl"><span className="skew">REACTOR MELTDOWN, ZONE {r.zone}{mine ? ' (YOURS)' : ''}</span></div>
          <div className="text-sm font-bold text-[#f6d0d4]">{mine ? <>One new hidden test must pass. When you think it is fixed, press Check the fix on the Mission screen, or run <Mono>ship reactor</Mono> on a laptop. First three fixers earn +10.</> : 'Another zone is fighting a meltdown. Stay on your own code.'}</div>
        </div>
        <div className="screen px-4 py-1"><span className="digits text-4xl">{mmss(r.ends_rt - rt)}</span></div>
      </section>
    </>
  )
}

export function Sabotage({ state, toast }) {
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
            <Chip tone={tierTone[m.tier]} className="!rounded-md !px-2 !py-1 uppercase">{m.cascade ? 'cascade' : m.tier}</Chip>
            <div className="min-w-48 flex-1 text-sm font-medium">{m.title}<div className="text-xs font-normal text-muted">{m.module} · +{m.points} pts · heat {m.heat}{m.cascade ? ' · linked pair: undoing either half fixes it' : ''}{m.visible ? ' · visible in ship test' : ''}</div></div>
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

export function Detective({ toast, asked = [] }) {
  const [answer, setAnswer] = useState(asked[0] || null)  // a teammate who was looking away, or a reload, still sees it
  const ask = async (module) => { try { setAnswer(await api('/api/role/detective', { method: 'POST', body: { module } })) } catch (e) { toast(e.message, 'err') } }
  return (
    <Card title="Detective" tone="cyan">
      <p className="m-0 text-sm text-muted">Once per round: "Was a sabotage dropped in module X this round?" The answer is private. You may share it, or lie.</p>
      <div className="flex flex-wrap gap-2">{MODULES.map((m) => <Btn key={m} tone="ghost" onClick={() => ask(m)}>{m}</Btn>)}</div>
      {answer && <div className="rounded-xl border border-violet bg-panel2 p-4 text-lg font-bold">{answer.module}: <span className={answer.answer ? 'text-coral' : 'text-mint'}>{answer.answer ? 'YES, a sabotage dropped there' : 'NO sabotage there'}</span></div>}
      {asked.length > 1 && <ul className="m-0 list-none p-0 text-sm text-muted">{asked.slice(1).map((a) => <li key={a.round}>Round {a.round}: {a.module}, {a.answer ? 'yes' : 'no'}</li>)}</ul>}
    </Card>
  )
}

// ----------------------------------------------------------------------------------------------- tools
export function ToolsTab({ state, toast, onDone, files = FILES, current, save }) {
  const [scan, setScan] = useState(null)
  const hintKey = `tools.hint.${state.team.id}.${state.event.round}`
  const [hint, setHintState] = useState(() => { try { return sessionStorage.getItem(hintKey) } catch { return null } })
  const setHint = (module) => { setHintState(module); try { sessionStorage.setItem(hintKey, module) } catch { /* private mode */ } }
  const [picked, setPicked] = useState(null)
  // follow the file on screen until the team picks one; a Java, C++ or C team's files are not the Python ones
  const file = [picked, current, files[0]].find((f) => files.includes(f))
  const [text, setText] = useState('')
  const run = async (fn, ok) => { try { const r = await fn(); if (ok) toast(ok(r)); onDone?.(); return r } catch (e) { toast(e.message, 'err') } }
  const used = state.tools
  const revert = async () => {
    const name = file.split('/').pop()
    if (!window.confirm(`Put ${name} back to how this round started? Your team's edits to it are lost, and you only get one Revert Token all game.`)) return
    if (save && !await save()) return toast('Your latest edits are not saved yet. Settle that first, then spend the token.', 'err')
    await run(() => api('/api/tools/revert', { method: 'POST', body: { file } }), (r) => (r.restored ? `Token spent. ${r.file} is back to its round-start version.` : `Token spent. Now run: ship revert ${r.file}`))
  }
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <Card title="Ship Scan" aside={<Chip tone="muted">once per round</Chip>}>
        <p className="m-0 text-sm text-muted">Share of Crewmate teams in your zone whose latest <Mono>ship test</Mono> run is all green, per module. A sabotage shows as a dip with no author.</p>
        <Btn onClick={async () => setScan(await run(() => api('/api/tools/scan')))} >{used.scan ? 'Show last scan' : 'Run scan'}</Btn>
        {scan && <div className="flex flex-col gap-2">{scan.bars.map((b) => (
          <div key={b.module} className="flex items-center gap-3 text-sm"><span className="w-20 text-muted">{b.module}</span>
            <div className="h-3 flex-1 overflow-hidden rounded-full bg-line"><div className={`h-full ${b.share == null ? '' : b.share < 0.7 ? 'bg-coral' : 'bg-mint'}`} style={{ width: `${(b.share || 0) * 100}%` }} /></div>
            <Mono className="w-24 text-right text-xs text-muted">{b.share == null ? 'no data' : `${b.green}/${b.teams}`}</Mono></div>
        ))}<div className="text-xs text-muted">{scan.teams_reporting} teams have reported a test run.</div></div>}
      </Card>
      <Card title="Hint Token" aside={<Chip tone="amber">costs 5 pts</Chip>}>
        <p className="m-0 text-sm text-muted">Names a module that holds an organic bug. Keeps beginners in the game. One per round.</p>
        {hint && <p className="m-0 text-sm font-bold text-amber" role="status">Look in the {hint} module.</p>}
        <Btn tone="ghost" disabled={used.hint} onClick={async () => { const r = await run(() => api('/api/tools/hint', { method: 'POST' }), (r) => `Look in the ${r.module} module (-${r.cost})`); if (r) setHint(r.module) }}>{used.hint ? 'Used this round' : 'Use a Hint Token'}</Btn>
      </Card>
      <Card title="Revert Token" aside={<Chip tone="muted">once per game</Chip>}>
        <p className="m-0 text-sm text-muted">Restores one file to its round-start version. It undoes sabotage in that file and your own edits to it. In the browser workspace the file is restored for you; on a laptop run <Mono>ship revert FILE</Mono>.</p>
        <select className={inputClass} value={file} onChange={(e) => setPicked(e.target.value)} aria-label="File to revert">{files.map((f) => <option key={f}>{f}</option>)}</select>
        <Btn tone="ghost" disabled={used.revert} onClick={revert}>{used.revert ? 'Spent' : 'Spend my Revert Token'}</Btn>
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
export function Whisper({ toast }) {
  const [text, setText] = useState('')
  return (
    <Card title="Ghost whisper" aside={<Chip tone="violet">one per round, 10 words</Chip>}>
      <div className="flex gap-2"><input className={`${inputClass} flex-1`} value={text} onChange={(e) => setText(e.target.value)} placeholder="Ten words for the living" aria-label="Whisper" />
        <Btn tone="ghost" onClick={async () => { try { await api('/api/whisper', { method: 'POST', body: { text } }); toast('Sent for moderator screening'); setText('') } catch (e) { toast(e.message, 'err') } }}>Whisper</Btn></div>
    </Card>
  )
}

// ----------------------------------------------------------------------------------------------- score
