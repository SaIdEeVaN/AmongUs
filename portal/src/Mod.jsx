import { useEffect, useState } from 'react'
import { Crew } from './crew.jsx'
import { mmss, noteServerTime, roundTime, useLive, useNow } from './api.js'
import { Badge, Btn, Card, Chip, Mono, inputClass, useToast } from './ui.jsx'
import { StaffGate, useAct } from './Staff.jsx'

const ROLE_TONE = { impostor: 'text-coral', detective: 'text-violet', crewmate: 'text-ink' }

const TALLY = { ejected: 'ejected', tie: 'tie, nobody is out', floor: 'under a third, nobody is out', skip: 'Skip won, nobody is out', no_votes: 'no votes' }

export default function Mod() {
  return <StaffGate title="Moderator console" subtitle="Zone moderators approve clues and wildcards and confirm ejections." roles={['moderator', 'admin']}>{(who, out) => <Console who={who} out={out} />}</StaffGate>
}

function Console({ who, out }) {
  const [zone, setZone] = useState(who.role === 'admin' ? 1 : who.zone)
  const { data, error, reload } = useLive(`/api/mod/overview?zone=${zone}`, { kind: 'staff', interval: 2500 })
  const [toast, toastView] = useToast()
  const [dispute, setDispute] = useState({ team: '', text: '' })
  const now = useNow()
  useEffect(() => { if (data) noteServerTime(data.now) }, [data])
  const act = useAct(toast, reload)
  if (!data) {
    return (
      <main className="mx-auto max-w-lg p-8 text-center text-muted" role="status">
        {error ? <><p>Could not load zone {zone}: {error.message}</p><div className="flex justify-center gap-2"><Btn tone="ghost" onClick={reload}>Retry now</Btn><Btn tone="outline" onClick={out}>Sign out</Btn></div></> : `Loading zone ${zone}…`}
      </main>
    )
  }
  const ev = data.event
  const rt = roundTime(ev, now)
  const q = who.role === 'admin' ? `?zone=${zone}` : ''
  const pendingEjection = data.ejection?.status === 'pending'
  const cancelled = data.ejection?.status === 'none' && data.ejection.tally.reason === 'ejected'
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5 p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4"><Badge /><div>
          <h1 className="m-0 font-display text-2xl font-bold">Zone {zone} console</h1>
          <p className="m-0 text-sm text-muted">Signed in as {who.username} · Round {ev.round || '-'} · {ev.status === 'running' ? `${mmss(rt)} (${ev.phase})` : ev.status} · roles are shown to staff only. Never say them aloud.</p>
        </div></div>
        <div className="flex flex-wrap items-center gap-2">
          {who.role === 'admin' && <select className={inputClass} value={zone} onChange={(e) => setZone(Number(e.target.value))} aria-label="Zone">{(data.zones.includes(zone) ? data.zones : [zone, ...data.zones]).map((z) => <option key={z} value={z}>Zone {z}</option>)}</select>}
          <Chip>Drops so far <Mono className="text-cyan">{data.drops_so_far}</Mono></Chip>
          <Chip>Turnout <Mono className="text-cyan">{data.turnout.voted} / {data.turnout.eligible}</Mono></Chip>
          <button className="min-h-11 text-xs text-muted underline" onClick={out}>Sign out</button>
        </div>
      </header>
      {error && <div role="status" className="rounded-xl border border-amber/40 bg-gold px-4 py-2 text-sm font-bold text-amber">Connection interrupted. Showing the last update while we reconnect.</div>}
      {data.buzzers.length > 0 && <div className="rounded-xl border border-amber bg-gold px-4 py-3 text-sm text-amber">Emergency buzzer pressed by {data.buzzers.map((b) => b.team_id).join(', ')}. Hold a 60-second standing huddle and announce only the number of drops so far: <b>{data.drops_so_far}</b>.</div>}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card title="Roster" className="lg:col-span-7">
          <div className="overflow-x-auto"><table className="w-full min-w-[560px] border-collapse text-sm">
            <thead><tr className="text-left text-xs uppercase tracking-wide text-muted"><th className="p-2">Team</th><th className="p-2">Name</th><th className="p-2">Role</th><th className="p-2">Seat</th><th className="p-2">Tests</th><th className="p-2">Score</th><th className="p-2">Laptop</th></tr></thead>
            <tbody>{data.roster.map((t) => (
              <tr key={t.id} className="border-t border-line">
                <td className="p-2"><span className="flex items-center gap-2"><Crew id={t.id} size={30} out={t.status !== 'active'} /><Mono className="font-bold text-cyan">{t.id}</Mono></span></td><td className="p-2">{t.name}</td>
                <td className={`p-2 font-semibold ${t.status !== 'active' ? 'text-muted' : ROLE_TONE[t.role]}`}>{t.status === 'ejected' ? `ghost (${t.role})` : t.status === 'withdrawn' ? `withdrawn (${t.role})` : t.role}{t.ally ? <span className="font-normal text-muted"> → {t.ally}</span> : null}</td>
                <td className="whitespace-nowrap p-2"><Mono className="text-muted">{t.seat || '-'}</Mono></td>
                <td className="p-2"><Mono>{t.tests ? `${t.tests.passed}/${t.tests.failed}` : '-'}</Mono></td>
                <td className="p-2"><Mono>{t.total}</Mono></td>
                <td className="whitespace-nowrap p-2">{t.last_submission?.late ? <span className="text-coral">late</span> : t.doctor_ok ? <span className="text-mint">ready</span> : <span className="text-muted">?</span>}{t.client === 'browser' && <span className="ml-2 rounded bg-cyan/15 px-1.5 py-px text-[.62rem] font-extrabold uppercase tracking-wider text-cyan">browser</span>}</td>
              </tr>))}</tbody>
          </table></div>
        </Card>
        <div className="flex flex-col gap-5 lg:col-span-5">
          <Card title="Clue" tone="cyan" aside={data.clue?.status === 'draft' ? <Chip tone="amber">auto-approves at 22:00</Chip> : data.clue ? <Chip tone="mint">approved</Chip> : null}>
            {data.clue ? (<>
              <p className="m-0 text-base leading-relaxed">{data.clue.text}</p>
              <div className="text-xs text-muted">Source event {data.clue.source_event_id ?? 'none (quiet round)'} · level {data.clue.level} · names nobody{data.clue.reroll ? ` · rerolled ${data.clue.reroll}x` : ''}</div>
              {data.clue.status === 'draft' && <div className="flex gap-2"><Btn className="flex-1" onClick={() => act(`/api/mod/clue/${data.clue.id}/approve`, 'Clue approved')}>Approve</Btn><Btn tone="ghost" className="flex-1" onClick={() => act(`/api/mod/clue/${data.clue.id}/reroll`, 'New wording drafted')}>Reroll wording</Btn></div>}
              {data.clue.status === 'approved' && <div className="text-sm text-muted">Read it aloud at 22:00.</div>}
            </>) : <p className="m-0 text-sm text-muted">The draft appears at 20:00.</p>}
          </Card>
          <Card title="Ejection" tone={pendingEjection ? 'alarm' : 'panel'}>
            {data.ejection ? (<>
              <div className="text-sm text-muted">{data.ejection.tally.valid} valid votes, {data.ejection.tally.skips} skips · result: <b className="text-ink">{cancelled ? 'ejection cancelled, nobody is out' : TALLY[data.ejection.tally.reason] || data.ejection.tally.reason}</b></div>
              <div className="flex flex-wrap gap-2">{Object.entries(data.ejection.tally.counts || {}).map(([id, n]) => <Chip key={id}><Mono className="text-cyan">{id}</Mono> {n}</Chip>)}</div>
              {pendingEjection && <div className="flex gap-2"><Btn tone="danger" className="flex-1" onClick={() => act(`/api/mod/ejection/confirm${q}`, `${data.ejection.team_id} ejected`)}>Confirm: eject {data.ejection.team_id}</Btn><Btn tone="outline" onClick={() => { if (window.confirm(`Cancel the ejection of ${data.ejection.team_id}? It stays in the game, and this cannot be undone.`)) act(`/api/mod/ejection/cancel${q}`, 'Ejection cancelled') }}>Cancel</Btn></div>}
              {data.ejection.status === 'confirmed' && <div className="text-sm text-mint">Confirmed: {data.ejection.team_id} is now a ghost.</div>}
            </>) : <p className="m-0 text-sm text-muted">The tally runs at 29:00. Voting opens at 27:30 and locks at 29:00.</p>}
          </Card>
        </div>
        <Card title="Wildcards waiting for you" className="lg:col-span-6">
          {data.wildcards.length === 0 && <p className="m-0 text-sm text-muted">None. A wildcard is vetted automatically before it reaches you.</p>}
          {data.wildcards.map((w) => (
            <div key={w.id} className="flex flex-col gap-2 rounded-xl border border-line bg-ground p-3">
              <div className="text-sm text-muted">From <Mono className="text-ink">{w.team}</Mono> · {w.module} · {w.lines} changed lines · vet passed · {w.detectors.length} detectors</div>
              <pre className="m-0 max-h-48 overflow-auto rounded-lg border border-line p-2 font-mono text-xs leading-6 text-[#BFD0F5]">{w.diff}</pre>
              <div className="flex gap-2"><Btn className="flex-1" onClick={() => act(`/api/mod/wildcard/${w.id}/approve`, 'Approved for the next drop')}>Approve for the next drop</Btn><Btn tone="outlineDanger" onClick={() => act(`/api/mod/wildcard/${w.id}/reject`, 'Rejected')}>Reject</Btn></div>
            </div>))}
        </Card>
        <Card title="Patch conflicts" className="lg:col-span-6">
          {data.conflicts.length === 0 && <p className="m-0 text-sm text-muted">No laptop has reported a conflict.</p>}
          {data.conflicts.map((c) => (
            <div key={`${c.event}-${c.team}`} className="flex flex-wrap items-center gap-3 text-sm">
              <span className="min-w-48 flex-1"><Mono className="text-cyan">{c.team}</Mono> could not apply patch #{c.event} ({c.status}). The sabotage still counts. {c.resolved_by && <span className="text-mint">Resolved by {c.resolved_by}.</span>}</span>
              {!c.resolved_by && <Btn tone="ghost" onClick={() => act('/api/mod/conflict', 'Marked resolved', { event: c.event, team: c.team })}>Volunteer applied it</Btn>}
            </div>))}
        </Card>
        <Card title="Sabotage log (authors shown to staff)" className="lg:col-span-7">
          <div className="overflow-x-auto"><table className="w-full min-w-[520px] border-collapse text-sm"><thead><tr className="text-left text-xs uppercase tracking-wide text-muted"><th className="p-2">By</th><th className="p-2">Patch</th><th className="p-2">Kind</th><th className="p-2">Module</th><th className="p-2">Window</th><th className="p-2">Status</th><th className="p-2">Applied</th></tr></thead>
            <tbody>{data.events.map((e) => <tr key={e.id} className="border-t border-line"><td className="p-2"><Mono className="text-coral">{e.team}</Mono></td><td className="p-2">{e.patch}</td><td className="p-2 text-muted">{e.kind}{e.tier ? ` · ${e.tier}` : ''}</td><td className="p-2">{e.module}</td><td className="p-2 text-muted">{e.window ?? '-'}</td><td className="p-2">{e.status}</td><td className="p-2"><Mono>{e.applied}</Mono></td></tr>)}</tbody></table></div>
          {data.events.length === 0 && <p className="m-0 text-sm text-muted">Nothing queued this round.</p>}
        </Card>
        <Card title="Ghost whispers" className="lg:col-span-5">
          {data.whispers.filter((w) => w.status === 'pending').length === 0 && <p className="m-0 text-sm text-muted">No whispers waiting. Screen them, then publish anonymously.</p>}
          {data.whispers.filter((w) => w.status === 'pending').map((w) => (
            <div key={w.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="min-w-40 flex-1"><Mono className="text-violet">{w.team_id}</Mono>: "{w.text}"</span>
              <Btn tone="ghost" onClick={() => act(`/api/mod/whisper/${w.id}/publish`, 'Published anonymously')}>Publish</Btn><Btn tone="outlineDanger" onClick={() => act(`/api/mod/whisper/${w.id}/reject`, 'Rejected')}>Reject</Btn></div>))}
        </Card>
        <Card title="Back channel (read-only)" className="lg:col-span-6">
          {data.backchannel.length === 0 && <p className="m-0 text-sm text-muted">Allied Impostors have not used it.</p>}
          {data.backchannel.map((m, i) => <div key={i} className="text-sm"><Mono className="text-coral">{m.from}</Mono> → <Mono>{m.to}</Mono> <span className="text-muted">(R{m.round})</span>: {m.text}</div>)}
        </Card>
        <Card title="Log a dispute" className="lg:col-span-6">
          <p className="m-0 text-sm text-muted">The team tells you; you log it. The judges rule from the audit log in the first minutes of the next round.</p>
          <div className="flex flex-wrap gap-2"><select className={inputClass} value={dispute.team} onChange={(e) => setDispute({ ...dispute, team: e.target.value })} aria-label="Team"><option value="">Team…</option>{data.roster.map((t) => <option key={t.id} value={t.id}>{t.id}</option>)}</select>
            <input className={`${inputClass} min-w-48 flex-1`} value={dispute.text} onChange={(e) => setDispute({ ...dispute, text: e.target.value })} placeholder="What happened?" aria-label="Dispute text" />
            <Btn tone="ghost" disabled={!dispute.text.trim()} onClick={() => act(`/api/mod/dispute${q}`, 'Logged', { team: dispute.team, text: dispute.text }, () => setDispute({ team: '', text: '' }))}>Log</Btn></div>
          {data.disputes.slice(0, 4).map((d) => <div key={d.id} className="text-xs text-muted">#{d.id} {d.team_id || ''}: {d.text} {d.ruling ? `→ ruling: ${d.ruling}` : '(open)'}</div>)}
        </Card>
      </div>
      {toastView}
    </div>
  )
}
