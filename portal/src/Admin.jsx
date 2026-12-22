import { useEffect, useState } from 'react'
import { api, mmss, noteServerTime, roundTime, useLive, useNow } from './api.js'
import { Badge, Btn, Card, Chip, Field, Icon, Mono, inputClass, useToast } from './ui.jsx'
import { StaffGate, useAct } from './Staff.jsx'
import { Crew } from './crew.jsx'
import Preflight from './Preflight.jsx'
import { TeamUploads } from './Uploads.jsx'
import './admin.css'

/** Fetch private files with the staff header so credentials stay out of links and browser history. */
function StaffFile({ csv, className, children }) {
  const [error, setError] = useState('')
  async function openFile() {
    setError('')
    const tab = csv ? null : window.open('about:blank', '_blank')
    if (!csv && !tab) return setError('Allow pop-ups to print team cards.')
    if (tab) tab.opener = null
    try {
      const path = csv ? `/api/admin/export/${csv}.csv` : '/api/admin/cards'
      const file = await api(path, { kind: 'staff', fileType: csv ? 'text/csv' : 'text/html' })
      const url = URL.createObjectURL(file)
      setTimeout(() => URL.revokeObjectURL(url), 60000)
      if (tab) tab.location.replace(url)
      else {
        const link = document.createElement('a')
        link.href = url
        link.download = csv + '.csv'
        link.click()
      }
    } catch (e) {
      tab?.close()
      setError(e.message)
    }
  }
  return <>
    <button type="button" className={className} onClick={openFile}>{children}</button>
    {error && <span role="alert" className="text-sm text-coral">{error}</span>}
  </>
}

export default function Admin() {
  return <StaffGate title="Admin and MC console" subtitle="Admin runs the event, the MC drives the stage, judges rule on disputes." roles={['admin', 'mc', 'judge']}>{(who, out) => <Console who={who} out={out} />}</StaffGate>
}

function Console({ who, out }) {
  const isAdmin = who.role === 'admin'
  // Compilation never broadcasts to players. Refresh this one console even with a healthy socket.
  const overview = useLive('/api/admin/overview', { kind: 'staff', interval: 2500, safetyPoll: 1500, enabled: isAdmin })
  const stage = useLive('/api/projector', { kind: 'staff', interval: 2500, enabled: !isAdmin })
  const judge = useLive('/api/admin/disputes', { kind: 'staff', interval: 4000, enabled: who.role !== 'mc' })
  const [toast, toastView] = useToast()
  const now = useNow()
  const act = useAct(toast, () => { overview.reload(); stage.reload(); judge.reload() })
  const data = isAdmin ? overview.data : stage.data
  useEffect(() => { if (data) noteServerTime(data.now) }, [data])
  if (!data) {
    const feed = isAdmin ? overview : stage
    return <main className="mx-auto max-w-lg p-8 text-center text-muted" role="status">
      {feed.error ? <><p>Could not load the console. Reconnecting…</p><Btn tone="ghost" onClick={feed.reload}>Retry now</Btn></> : 'Loading…'}
    </main>
  }
  const ev = data.event
  const rt = roundTime(ev, now)
  return (
    <main className="staff-console mx-auto flex max-w-6xl flex-col gap-5 p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4"><Badge /><div><h1 className="m-0 font-title text-4xl tracking-wide">{who.role === 'mc' ? 'MC console' : who.role === 'judge' ? 'Judges console' : 'Admin console'}</h1>
          <p className="m-0 text-sm text-muted">Signed in as {who.username} · {ev.status}{ev.round ? ` · round ${ev.round}` : ''}{ev.status === 'running' ? ` · ${mmss(rt)} ${ev.phase}${ev.paused ? ' (paused)' : ''}` : ''}</p></div></div>
        <div className="flex flex-wrap items-center gap-4"><a className="btn btn-ghost" href="/projector" target="_blank" rel="noreferrer"><Icon name="play" size={16} />Open projector</a><button className="min-h-11 text-xs text-muted underline" onClick={out}>Sign out</button></div>
      </header>
      {(isAdmin ? overview.error : stage.error) && <div role="status" className="text-sm text-amber">Connection interrupted. Showing the last update while we reconnect.</div>}
      {isAdmin && <Preflight />}
      {isAdmin && data.scoring && <ScoringMonitor data={data} rt={rt} />}
      {(isAdmin || who.role === 'mc') && <Control data={data} ev={ev} act={act} isAdmin={isAdmin} />}
      {isAdmin && data.compiler && <CompilerMonitor stats={data.compiler} runner={data.runner} />}
      {isAdmin && data.registration && <Registration data={data} act={act} />}
      {isAdmin && <Setup data={data} act={act} reload={overview.reload} />}
      {(isAdmin || who.role === 'judge') && <TeamUploads />}
      {(isAdmin || who.role === 'judge') && <Judges data={judge.data} act={act} teams={overview.data?.teams} />}
      {toastView}
    </main>
  )
}

function ScoringMonitor({ data, rt }) {
  const { round, teams, received, scored, missing, errors, late } = data.scoring
  const waiting = data.queue.queued || 0
  const running = data.queue.running || 0
  const busy = waiting + running > 0
  const collecting = data.event.status === 'running' && rt < data.event.hard_stop
  const review = errors > 0 || late > 0
  const title = <span className="flex items-center gap-2"><Icon name="trophy" />Round scoring</span>

  if (!data.uploads || !round) return (
    <section aria-label="Round scoring" className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-panel/75 px-4 py-3 text-sm text-muted">
      <Icon name="trophy" className="text-cyan" />
      <strong className="text-ink">Round scoring</strong>
      {data.uploads ? 'Waiting for the first round.' : 'Uploads are off for this event.'}
    </section>
  )

  let state = 'Queue clear'
  let tone = 'mint'
  if (busy) {
    state = 'Scoring in progress'
    tone = 'amber'
  } else if (review || (!collecting && missing)) {
    state = 'Check uploads'
    tone = 'amber'
  } else if (collecting) {
    state = 'Collecting uploads'
    tone = 'cyan'
  }

  return (
    <Card aria-label="Round scoring" title={title} aside={<div className="flex flex-wrap items-center gap-2"><Chip>Round {round}</Chip><Chip tone={tone}>{state}</Chip></div>}>
      <div className="grid items-center gap-4 md:grid-cols-[minmax(13rem,1fr)_2fr]">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span>Latest uploads scored</span><Mono className="text-lg text-cyan">{scored} / {teams}</Mono>
          </div>
          {teams > 0 && <progress className="scoring-progress mt-2" aria-label="Teams whose latest upload was scored" value={scored} max={teams} />}
        </div>
        <dl className="m-0 grid grid-cols-2 gap-y-3 sm:grid-cols-4">
          {[
            ['Teams uploaded', received, 'text-ink'],
            ['Without upload', missing, !collecting && missing ? 'text-amber' : 'text-ink'],
            ['Latest upload late', late, late ? 'text-amber' : 'text-ink'],
            ['Latest upload failed', errors, errors ? 'text-coral' : 'text-ink'],
          ].map(([label, value, color]) => (
            <div key={label} className="border-l border-line pl-3 sm:pl-4"><dt className="text-xs text-muted">{label}</dt><dd className={`m-0 font-mono text-xl ${color}`}>{value}</dd></div>
          ))}
        </dl>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-line pt-3 text-sm">
        <span className="text-muted">Scoring workload across all rounds <Mono className="text-ink">{running} running · {waiting} queued</Mono></span>
        {late > 0 && <a href="#late-uploads" className="inline-flex min-h-11 items-center gap-2 font-semibold text-cyan underline underline-offset-4">Review late uploads <Icon name="arrow" size={16} /></a>}
      </div>
      {busy
        ? <p className="m-0 text-xs text-amber">Let the scoring queue drain before advancing or announcing results.</p>
        : !collecting && missing > 0 && <p className="m-0 text-xs text-amber">Check with teams that have no upload before advancing.</p>}
      {errors > 0 && <p className="m-0 text-xs text-coral">Check the audit log for scoring errors before announcing results.</p>}
    </Card>
  )
}

function CompilerMonitor({ stats, runner }) {
  if (!stats.enabled) return (
    <section aria-label="Compiler queue" className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-panel/75 px-4 py-3 text-sm text-muted">
      <Icon name="terminal" className="text-cyan" />
      <strong className="text-ink">Server compilation off</strong>
      {runner === 'lite' ? 'This showcase lets teams edit files and run Python in the browser.' : 'Server builds are disabled for this event.'}
    </section>
  )
  const { workers, running, queued, teams, completed, cache_hits: reused } = stats
  const state = stats.waiting_for_scoring ? 'Waiting for scoring' : queued ? 'Queue active' : running ? 'Building' : 'Idle'
  return (
    <Card aria-label="Compiler queue" title={<span className="flex items-center gap-2"><Icon name="terminal" />Compiler queue</span>}
      aside={<div className="flex flex-wrap items-center gap-2">
        <Chip tone={runner === 'docker' ? 'mint' : 'amber'}>{runner === 'docker' ? 'Docker' : 'Local · no isolation'}</Chip>
        <Chip tone={queued ? 'amber' : running ? 'cyan' : 'muted'}>{state}</Chip>
      </div>}>
      <div className="grid items-center gap-5 md:grid-cols-[minmax(12rem,1fr)_2fr]">
        <div>
          <div className="flex items-center justify-between gap-3 text-sm">
            <span>Busy slots</span><Mono className="text-lg text-cyan">{running} / {workers}</Mono>
          </div>
          <div className="mt-2 flex gap-1" role="meter" aria-label="Busy compiler slots" aria-valuemin={0} aria-valuemax={workers} aria-valuenow={running}>
            {Array.from({ length: workers }, (_, i) => <span key={i} className={`h-2.5 flex-1 rounded-sm ${i < running ? 'bg-cyan' : 'bg-line'}`} />)}
          </div>
        </div>
        <dl className="m-0 grid grid-cols-2 gap-y-3 sm:grid-cols-4">
          {[['Queued builds', queued], ['Active teams', teams], ['Completed', completed], ['Reused results', reused]].map(([label, value]) => (
            <div key={label} className="border-l border-line pl-3 sm:pl-5">
              <dt className="text-xs text-muted">{label}</dt>
              <dd className={`m-0 font-mono text-xl ${label === 'Queued builds' && queued ? 'text-amber' : ''}`}>{value}</dd>
            </div>
          ))}
        </dl>
      </div>
      {stats.waiting_for_scoring && <p className="m-0 text-xs text-amber">New builds wait until submission scoring clears.</p>}
      <p className="m-0 text-xs text-muted">Identical code shares a build. Completed builds and reused results count from server start.</p>
    </Card>
  )
}

function TeamPin({ team }) {
  const [shown, setShown] = useState(false)
  useEffect(() => {
    if (!shown) return undefined
    const timer = setTimeout(() => setShown(false), 15000)
    return () => clearTimeout(timer)
  }, [shown])
  return (
    <button type="button" aria-label={shown ? `Hide PIN ${team.pin} for ${team.id}` : `Show PIN for ${team.id}`}
      onClick={() => setShown(!shown)} onBlur={() => setShown(false)}
      className="inline-flex min-h-11 items-center gap-2 rounded-lg px-2 text-cyan hover:bg-cyan/10">
      <Mono>{shown ? team.pin : '••••'}</Mono><Icon name={shown ? 'lock' : 'eye'} size={16} />
    </button>
  )
}

function Control({ data, ev, act, isAdmin }) {
  const [rtJump, setRtJump] = useState('1200')
  const [scale, setScale] = useState(String(ev.scale || 1))
  const [notice, setNotice] = useState('')
  const next = (ev.round || 0) + 1
  const running = ev.status === 'running'
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      {isAdmin && (
        <Card title="Round control" aside={<Chip tone={running ? 'mint' : 'muted'}>{ev.status}</Chip>}>
          <div className="flex flex-wrap gap-2">
            <Btn disabled={running || next > ev.total_rounds} onClick={() => act('/api/admin/round/start', `Round ${next} started`, { round: next })}>Start round {next <= ev.total_rounds ? next : '-'}</Btn>
            {ev.paused ? <Btn tone="ghost" onClick={() => act('/api/admin/round/resume', 'Resumed')}>Resume clock</Btn> : <Btn tone="outlineDanger" disabled={!running} onClick={() => act('/api/admin/round/pause', 'Clock paused')}>Pause clock</Btn>}
          </div>
          <div className="flex flex-wrap items-end gap-3 border-t border-line pt-3">
            <Field label="Time scale (round seconds per second)"><input className={`${inputClass} w-28`} value={scale} onChange={(e) => setScale(e.target.value)} inputMode="decimal" /></Field>
            <Btn tone="ghost" onClick={() => act('/api/admin/round/scale', `Time scale ${scale}x`, { scale: Number(scale) })}>Apply</Btn>
            <Field label="Rehearsal: jump to round second"><input className={`${inputClass} w-28`} value={rtJump} onChange={(e) => setRtJump(e.target.value)} inputMode="numeric" /></Field>
            <Btn tone="ghost" disabled={!running} onClick={() => act('/api/admin/round/skip', `Jumped to ${mmss(Number(rtJump))}`, { rt: Number(rtJump) })}>Jump</Btn>
          </div>
          <div className="text-xs text-muted">Quick jumps: 240 first drop · 1200 clue draft · 1320 hard stop · 1650 voting · 1740 tally · 1800 end.</div>
        </Card>
      )}
      <Card title="MC stage controls">
        <div className="flex flex-wrap gap-2">
          <Btn tone="ghost" disabled={ev.reveal_open} onClick={() => act('/api/admin/reveal', 'Role reveal is open on every team screen')}>{ev.reveal_open ? 'Role reveal is open' : 'Open the role reveal'}</Btn>
          <Btn tone="ghost" disabled={!running || !!data.chaos} onClick={() => act('/api/admin/chaos', (r) => `Chaos card: ${r.card}`)}>{data.chaos ? `Chaos: ${data.chaos.card}` : 'Announce chaos card'}</Btn>
          <Btn tone="danger" disabled={ev.status !== 'finished' || ev.finale} onClick={() => act('/api/admin/finale', 'Finale started on the projector')}>Start the reveal wall</Btn>
          {ev.finale && ['back', ev.finale_paused ? 'resume' : 'pause', 'next'].map((step) => <Btn key={step} tone="ghost" onClick={() => act(`/api/admin/finale/${step}`, `Finale: ${step}`)}>Finale: {step}</Btn>)}
          {ev.status === 'break' && <Btn tone="outlineDanger" onClick={() => { if (window.confirm(`End the event after round ${ev.round} and reveal every role? No more rounds can be played, and this cannot be undone.`)) act('/api/admin/finale', 'Finale started on the projector', { early: true }) }}>End the event early</Btn>}
        </div>
        <div className="flex gap-2 border-t border-line pt-3"><input className={`${inputClass} flex-1`} value={notice} onChange={(e) => setNotice(e.target.value)} placeholder="Announcement on every screen (blank clears it)" aria-label="Announcement" />
          <Btn tone="ghost" onClick={() => act('/api/admin/notice', 'Announcement updated', { text: notice })}>Post</Btn></div>
      </Card>
    </div>
  )
}

function Registration({ data, act }) {
  const r = data.registration
  const [when, setWhen] = useState('')
  const start = r.start_at ? new Date(r.start_at * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : ''
  return (
    <Card title="Registration and schedule" aside={<div className="flex flex-wrap gap-2"><Chip tone={r.open ? 'mint' : 'amber'}>{r.open ? 'registration open' : 'registration closed'}</Chip><Chip>Registered on the web <Mono className="text-cyan">{r.web_teams}</Mono></Chip></div>}>
      <p className="m-0 text-sm text-muted">{r.demo ? "This is a public showcase: registration stays open unless you close it, and a visitor's team may join while an event is running." : 'Teams register at /register only while this is open. Close it before the event. Contact details never leave the admin console.'}</p>
      <div className="flex flex-wrap gap-2">
        <Btn tone={r.open ? 'outlineDanger' : 'mint'} onClick={() => act('/api/admin/registration', r.open ? 'Registration closed' : 'Registration opened', { open: !r.open })}>{r.open ? 'Close registration' : 'Open registration'}</Btn>
        <StaffFile csv="registrations" className="btn btn-ghost">Download contacts (CSV)</StaffFile>
      </div>
      <div className="grid items-end gap-2 sm:grid-cols-[1fr_auto_auto]">
        <Field label={`Scheduled start, for the lobby countdown${start ? `: ${start}` : ''}`}><input className={inputClass} type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
        <Btn tone="ghost" disabled={!when} onClick={() => act('/api/admin/start-time', 'Start time set', { at: new Date(when).getTime() / 1000 })}>Set</Btn>
        <Btn tone="ghost" disabled={!r.start_at} onClick={() => act('/api/admin/start-time', 'Start time cleared', { at: null })}>Clear</Btn>
      </div>
      <p className="m-0 text-xs text-muted">The countdown is a hint for the teams. It never moves the clock: the MC still starts round 1.</p>
    </Card>
  )
}

function Setup({ data, act, reload }) {
  const [seed, setSeed] = useState('')
  const [csv, setCsv] = useState('')
  const [snap, setSnap] = useState('event')
  const [filter, setFilter] = useState('')
  const [zones, setZones] = useState('')
  const [impostors, setImpostors] = useState('')
  const [detectives, setDetectives] = useState('')
  const [preview, setPreview] = useState(null)
  const [roles, setRoles] = useState(false)  // hidden by default, like the PINs: this console is often open on a desk in the hall
  const hidden = (value) => roles ? value : '••••'
  const ready = data.ready
  const rec = data.setup.recommended
  // blank fields mean "the recommended value for this many teams"
  const config = () => ({ zones: zones ? Number(zones) : undefined, impostors: impostors === '' ? undefined : Number(impostors), detectives: detectives === '' ? undefined : Number(detectives) })
  const numeric = (id) => parseInt(String(id).replace(/\D/g, ''), 10) || 0
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <Card title="Teams and roles" className="lg:col-span-12" aside={<div className="flex flex-wrap gap-2"><Chip tone={data.roles_sealed ? 'mint' : 'amber'}>{data.roles_sealed ? `roles sealed (seed ${data.seed})` : 'roles not assigned'}</Chip><Chip>Laptops ready <Mono className={ready.doctor_ok === ready.teams && ready.teams ? 'text-mint' : 'text-amber'}>{ready.doctor_ok} / {ready.teams}</Mono></Chip></div>}>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Field label="Add teams: one per line, name, member 1, member 2, contact, tier (beginner / intermediate / advanced)"><textarea className={`${inputClass} min-h-28 font-mono text-xs`} value={csv} onChange={(e) => setCsv(e.target.value)} placeholder="Orbital Rovers, Asha, Ben, asha@example.com, advanced" /></Field>
            <Btn tone="ghost" disabled={data.event.round > 0} onClick={() => {
              const teams = csv.split('\n').map((l) => l.trim()).filter(Boolean).map((line, i) => { const [name, m1, m2, contact, tier] = line.split(',').map((s) => s.trim()); return { id: 'T' + String(Math.max(0, ...data.teams.map((t) => numeric(t.id))) + i + 1).padStart(2, '0'), name, members: [m1, m2].filter(Boolean), contact: contact || '', tier: (tier || 'intermediate').toLowerCase() } })
              act('/api/admin/teams', (r) => `${r.teams.length} teams added` + (r.teams.some((t) => t.zone) ? ': ' + r.teams.filter((t) => t.zone).map((t) => `${t.id} joined zone ${t.zone} as Crew`).join(', ') : ''), { teams }, () => setCsv(''))
            }}>Add these teams</Btn>
          </div>
          <div className="flex flex-col gap-2">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <Field label={`Zones (1 to ${data.setup.max_zones})`}><input className={inputClass} type="number" min="1" max={data.setup.max_zones} value={zones} placeholder={String(rec.zones)} onChange={(e) => setZones(e.target.value)} /></Field>
              <Field label="Impostors a zone"><input className={inputClass} type="number" min="1" max="6" value={impostors} placeholder={String(rec.impostors)} onChange={(e) => setImpostors(e.target.value)} /></Field>
              <Field label="Detectives a zone"><input className={inputClass} type="number" min="0" max="3" value={detectives} placeholder={String(rec.detectives)} onChange={(e) => setDetectives(e.target.value)} /></Field>
            </div>
            <Field label="Role assignment seed (blank = random; the seed is logged and replayable)"><input className={inputClass} value={seed} onChange={(e) => setSeed(e.target.value)} /></Field>
            <div className="flex flex-wrap gap-2">
              <Btn tone="ghost" disabled={data.teams.length === 0} onClick={() => act('/api/admin/roles/preview', 'Preview ready', config(), setPreview)}>Preview the split</Btn>
              <Btn disabled={data.event.round > 0 || data.event.reveal_open || data.teams.length === 0} onClick={() => { if (data.roles_sealed && !window.confirm('Roles are already sealed. Assigning again gives every team a new zone and a new role, and the printed role list becomes wrong. Continue?')) return; act('/api/admin/roles/assign', (r) => `Roles assigned for ${r.teams} teams in ${r.zones} zones (seed ${r.seed})`, { seed: seed || undefined, ...config() }, () => setPreview(null)) }}>Assign zones and roles</Btn>
            </div>
            {data.event.reveal_open && data.event.round === 0 && <div className="text-xs text-amber">The role reveal is open, so roles are locked.</div>}
            {preview && (
              <div className="rounded-xl border border-line bg-panel2 p-3 text-sm">
                <div className="mb-2 font-semibold">{preview.teams} teams in {preview.zones} zones: {preview.impostors} Impostors and {preview.detectives} Detective{preview.detectives === 1 ? '' : 's'} each, {preview.impostor_total} Impostors in all</div>
                <table className="w-full border-collapse text-xs"><thead><tr className="text-left uppercase tracking-wide text-muted"><th className="py-1">Zone</th><th>Teams</th><th>Impostors</th><th>Detectives</th><th>Crew</th></tr></thead>
                  <tbody>{preview.per_zone.map((z) => <tr key={z.zone} className="border-t border-line"><td className="py-1"><Mono>{z.zone}</Mono></td><td><Mono>{z.teams}</Mono></td><td><Mono>{z.impostor}</Mono></td><td><Mono>{z.detective}</Mono></td><td><Mono>{z.crewmate}</Mono></td></tr>)}</tbody></table>
                <div className="mt-2 text-xs text-muted">Moderators needed: {preview.moderators.join(', ')}</div>
                {preview.warnings.map((w) => <div key={w} className="mt-1 text-xs text-amber">{w}</div>)}
              </div>
            )}
            <div className="text-xs text-muted">Blank fields use the recommended values for {data.teams.length} teams: {rec.zones} zones, {rec.impostors} Impostors and {rec.detectives} Detective per zone. Detectives come from the advanced tier; Impostors learn exactly one ally. Zone N is run by moderator account modN. A sealed role list is saved in the data folder, and a team added afterwards joins the smallest zone as Crew without moving anyone else.</div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
          <input className={`${inputClass} w-48`} placeholder="Filter teams…" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter teams" />
          <Btn tone="ghost" aria-pressed={roles} onClick={() => setRoles(!roles)}><Icon name={roles ? 'eyeOff' : 'eye'} size={16} />{roles ? 'Hide roles' : 'Show roles'}</Btn>
          <StaffFile className="inline-flex min-h-11 items-center rounded-xl border border-line px-4 text-sm font-semibold text-cyan">Print team cards and ballots</StaffFile>
          {['totals', 'scores', 'votes', 'audit', 'roles'].map((k) => <StaffFile key={k} csv={k} className="inline-flex min-h-11 items-center rounded-xl border border-line px-3 text-sm text-muted hover:text-ink">{k}.csv</StaffFile>)}
        </div>
        <div className="max-h-96 overflow-auto"><table className="w-full min-w-[720px] border-collapse text-sm">
          <thead className="sticky top-0 bg-panel"><tr className="text-left text-xs uppercase tracking-wide text-muted"><th className="p-2">Team</th><th className="p-2">Name</th><th className="p-2">Zone</th><th className="p-2">Tier</th><th className="p-2">Role</th><th className="p-2">PIN</th><th className="p-2">Status</th><th className="p-2">Score</th><th className="p-2">Laptop</th><th className="p-2"></th></tr></thead>
          <tbody>{data.teams.filter((t) => !filter || `${t.id} ${t.name}`.toLowerCase().includes(filter.toLowerCase())).map((t) => (
            <tr key={t.id} className="border-t border-line"><td className="p-2"><span className="flex items-center gap-2"><Crew id={t.id} size={28} out={t.status !== 'active'} /><Mono className="font-bold text-cyan">{t.id}</Mono></span></td><td className="min-w-40 max-w-72 p-2 [overflow-wrap:anywhere]">{t.name}</td><td className="p-2"><Mono>{t.zone ?? '-'}</Mono></td><td className="p-2 text-muted">{t.tier}</td>
              <td className={`p-2 font-semibold ${!roles ? 'text-muted' : t.role === 'impostor' ? 'text-coral' : t.role === 'detective' ? 'text-violet' : ''}`}>{t.zone ? hidden(t.role) : '-'}</td><td className="px-1"><TeamPin key={`${filter}:${t.id}:${t.name}:${t.pin}`} team={t} /></td><td className="p-2">{t.status}</td><td className="p-2"><Mono>{t.total}</Mono></td>
              <td className="p-2">{t.doctor ? (t.doctor.ok ? <span className="text-mint">ready</span> : <span className="text-coral" title={t.doctor.checks.filter((c) => !c.ok && !c.warn).map((c) => c.name).join(', ')}>FAIL</span>) : <span className="text-muted">not run</span>}</td>
              <td className="p-2 text-right">{data.event.round === 0 && <button type="button" className="min-h-11 min-w-11 rounded-lg px-2 text-xs text-muted hover:text-coral" onClick={() => { if (window.confirm(`Remove ${t.id} ${t.name}?` + (t.role === 'impostor' || t.role === 'detective' ? ` It is ${t.role === 'impostor' ? 'an Impostor' : 'a Detective'}: its zone will be a seat short.` : ''))) act('/api/admin/teams/remove', (r) => `${r.removed} removed` + (r.warnings.length ? '. ' + r.warnings.join(' ') : ''), { id: t.id }) }}>remove</button>}
                {data.event.round > 0 && !data.event.finale && (t.status === 'withdrawn'
                  ? <button type="button" className="min-h-11 rounded-lg px-2 text-xs text-muted hover:text-ink" onClick={() => act('/api/admin/teams/reinstate', `${t.id} is back in`, { id: t.id })}>reinstate</button>
                  : <button type="button" className="min-h-11 rounded-lg px-2 text-xs text-muted hover:text-coral" onClick={() => { const reason = window.prompt(`Withdraw ${t.id} ${t.name}? From this round it cannot sign in, vote, score or win. Why?`); if (reason !== null) act('/api/admin/teams/withdraw', (r) => `${r.withdrawn} withdrawn` + (r.warnings.length ? '. ' + r.warnings.join(' ') : ''), { id: t.id, reason }) }}>withdraw</button>)}</td></tr>))}</tbody>
        </table></div>
      </Card>
      <Card title="Server" className="lg:col-span-6">
        <div className="grid grid-cols-2 gap-2 text-sm">
          <div className="text-muted">Scoring workers</div><Mono>{data.setup.workers}</Mono>
          <div className="text-muted">Sandbox runner</div><Mono className={data.runner === 'docker' ? 'text-mint' : 'text-amber'}>{data.runner}{data.runner !== 'docker' ? ' (not isolated)' : ''}</Mono>
          <div className="text-muted">Uploads</div><Mono>{data.uploads ? 'on' : 'off'}</Mono>
          <div className="text-muted">Last backup</div><Mono>{data.backup?.last ? new Date(data.backup.last * 1000).toLocaleTimeString() : 'none yet'}{data.backup?.error ? ' ERROR ' + data.backup.error : ''}</Mono>
          <div className="text-muted">Clue drafts waiting</div><Mono>{data.pending_clues}</Mono>
        </div>
        <div className="flex flex-wrap items-end gap-2 border-t border-line pt-3">
          <Field label="Snapshot name"><input className={`${inputClass} w-36`} value={snap} onChange={(e) => setSnap(e.target.value)} /></Field>
          <Btn tone="ghost" onClick={() => act('/api/admin/snapshot', 'Snapshot saved', { name: snap })}>Save snapshot</Btn>
          <Btn tone="outlineDanger" disabled={!data.snapshots.includes(snap)} onClick={() => { if (window.confirm('Restore snapshot "' + snap + '"? Everything since is lost.')) act('/api/admin/restore', 'Restored', { name: snap }, reload) }}>Restore</Btn>
        </div>
        <div className="text-xs text-muted">After the dry round: save a snapshot first, run the dry round, then restore it and seal the role list. Snapshots: {data.snapshots.join(', ') || 'none'}.</div>
      </Card>
      <Card title="Prize preview" className="lg:col-span-6">
        <div className="text-sm text-muted">Impostors still active: <Mono className="text-ink">{data.results.impostors_active} of {data.results.impostors_total}</Mono> (S = {Math.round(data.results.survival_share * 100)}%) · {data.results.final ? 'final standings' : 'live preview'}</div>
        {data.results.prizes.map((p) => <div key={p.place} className="flex justify-between border-b border-line py-1 text-sm"><span>{p.place}. {{ 'impostor:1': 'Top Impostor', 'impostor:2': 'Second Impostor', 'crew:1': 'Top Crewmate', 'crew:2': 'Second Crewmate', 'crew:3': 'Third Crewmate' }[p.slot] || p.slot}</span><span><Mono className="font-bold text-cyan">{p.team ? hidden(p.team) : '-'}</Mono>{p.tie && <span className="ml-2 rounded bg-coral/20 px-1.5 py-0.5 text-xs font-bold text-coral" title="Level on every tie-break. The judges decide.">tie: judges decide</span>} · ₹{p.amount}</span></div>)}
        <div className="text-xs text-muted">Zone winners: {Object.entries(data.results.zone_winners).map(([z, t]) => `Z${z} ${t}`).join(' · ') || '-'} · Best Detective: {data.results.best_detective ? hidden(data.results.best_detective) : '-'}. Judges verify the top five from the audit log before announcing.</div>
      </Card>
    </div>
  )
}

function Judges({ data, act, teams }) {
  const [adj, setAdj] = useState({ team: '', points: '', reason: '', category: 'strategy' })
  const [ov, setOv] = useState({ round: '1', team: '', test: '', pass: true, reason: '' })
  const [rulings, setRulings] = useState({})
  const [audit, setAudit] = useState(null)
  const [auditError, setAuditError] = useState('')
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <Card title="Score adjustment">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <Field label="Team"><input className={inputClass} value={adj.team} onChange={(e) => setAdj({ ...adj, team: e.target.value.toUpperCase() })} list="team-list" /></Field>
          <Field label="Points"><input className={inputClass} value={adj.points} onChange={(e) => setAdj({ ...adj, points: e.target.value })} inputMode="decimal" /></Field>
          <Field label="Kind"><select className={inputClass} value={adj.category} onChange={(e) => setAdj({ ...adj, category: e.target.value })}><option value="strategy">Strategy (max 10 a game)</option><option value="adjust">Adjustment</option><option value="penalty">Penalty (20 for a second offence)</option></select></Field>
          <Field label="Reason (required)"><input className={inputClass} value={adj.reason} onChange={(e) => setAdj({ ...adj, reason: e.target.value })} /></Field>
        </div>
        <datalist id="team-list">{(teams || []).map((t) => <option key={t.id} value={t.id} />)}</datalist>
        <Btn tone="ghost" disabled={!adj.team || !adj.points || !adj.reason.trim()} onClick={() => act('/api/admin/adjust', 'Recorded', { team: adj.team, points: Number(adj.points), reason: adj.reason, category: adj.category }, () => setAdj({ ...adj, team: '', points: '', reason: '' }))}>Record</Btn>
        <div className="text-xs text-muted">Published ladder: warning, then a 20-point penalty, then disqualification. Every entry carries your name and reason.</div>
      </Card>
      <Card title="Override a flaky hidden test">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <Field label="Round"><input className={inputClass} value={ov.round} onChange={(e) => setOv({ ...ov, round: e.target.value })} inputMode="numeric" /></Field>
          <Field label="Team (blank = everyone)"><input className={inputClass} value={ov.team} onChange={(e) => setOv({ ...ov, team: e.target.value.toUpperCase() })} /></Field>
          <Field label="Test id"><input className={`${inputClass} font-mono text-xs`} value={ov.test} onChange={(e) => setOv({ ...ov, test: e.target.value })} placeholder="hidden/test_x.py::test_name" /></Field>
          <Field label="Force"><select className={inputClass} value={ov.pass ? 'pass' : 'fail'} onChange={(e) => setOv({ ...ov, pass: e.target.value === 'pass' })}><option value="pass">pass</option><option value="fail">fail</option></select></Field>
        </div>
        <Field label="Logged reason (required)"><input className={inputClass} value={ov.reason} onChange={(e) => setOv({ ...ov, reason: e.target.value })} /></Field>
        <Btn tone="ghost" onClick={() => act('/api/admin/override', 'Override applied and the round re-scored', { round: Number(ov.round), team: ov.team || null, test: ov.test, pass: ov.pass, reason: ov.reason })}>Apply and re-score</Btn>
      </Card>
      {data?.flagged?.length > 0 && (
        <Card title="Submissions flagged for judges" tone="alarm" className="lg:col-span-2">
          <p className="m-0 text-sm text-muted">These uploads added code the release never needed. Review each diff against the round-start release and clear or penalise before any prize is announced.</p>
          {data.flagged.map((f) => <div key={f.id} className="text-sm"><Mono className="text-cyan">{f.team}</Mono> round {f.round}, submission #{f.id}: <span className="text-coral">{f.flags.join('; ')}</span></div>)}
        </Card>
      )}
      <Card id="late-uploads" title="Disputes and late uploads" className="lg:col-span-2">
        {(data?.late || []).map((l) => <div key={l.id} className="flex flex-wrap items-center gap-3 text-sm"><span className="flex-1">{l.status === 'error' ? 'Upload the sandbox crashed on' : 'Late upload'} #{l.id} from <Mono className="text-cyan">{l.team_id}</Mono> (round {l.round_no})</span><Btn tone="ghost" onClick={() => act(`/api/admin/submission/${l.id}/accept`, l.status === 'error' ? 'Queued to be scored again' : 'Accepted and queued for scoring')}>{l.status === 'error' ? 'Score again' : 'Accept'}</Btn></div>)}
        {(data?.disputes || []).length === 0 && <p className="m-0 text-sm text-muted">No disputes logged.</p>}
        {(data?.disputes || []).map((d) => (
          <div key={d.id} className="flex flex-wrap items-center gap-2 border-b border-line pb-2 text-sm"><span className="min-w-60 flex-1">#{d.id} <Mono className="text-cyan">{d.team_id || '-'}</Mono> zone {d.zone ?? '-'}: {d.text}</span>
            {d.status === 'ruled' ? <span className="text-mint">Ruled: {d.ruling}</span> : <><input className={`${inputClass} w-64`} placeholder="Ruling (final, the team reads it)" value={rulings[d.id] || ''} onChange={(e) => setRulings({ ...rulings, [d.id]: e.target.value })} aria-label="Ruling" /><Btn tone="ghost" onClick={() => act(`/api/staff/dispute/${d.id}/rule`, 'Ruling recorded', { ruling: rulings[d.id] || '' })}>Rule</Btn></>}</div>))}
      </Card>
      <Card title="Audit log" className="lg:col-span-2" aside={<Btn tone="ghost" onClick={async () => { setAuditError(''); try { setAudit((await api('/api/admin/audit?limit=120', { kind: 'staff' })).rows) } catch (e) { setAuditError(e.message) } }}>Load latest 120</Btn>}>
        {auditError && <p role="alert" className="m-0 text-sm text-coral">Could not load the audit log: {auditError}</p>}
        {audit && <div className="max-h-72 overflow-auto font-mono text-xs leading-6 text-[#BFD0F5]">{audit.map((r) => <div key={r.id}><span className="text-muted">{new Date(r.ts * 1000).toLocaleTimeString()}</span> {r.actor} <span className="text-cyan">{r.kind}</span> {r.subject || ''} {r.data ? <span className="text-muted">{r.data}</span> : null}</div>)}</div>}
        {!audit && <p className="m-0 text-sm text-muted">Append-only: the database refuses edits and deletes. Judges verify the top five scores from here before the announcement.</p>}
      </Card>
    </div>
  )
}
