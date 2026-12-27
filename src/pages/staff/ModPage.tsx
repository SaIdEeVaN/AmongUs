import { useEffect, useState } from 'react';
import { Crew } from './crew';
import { api, mmss, noteServerTime, roundTime, useLive, useNow } from '@/services/liveApi';
import { Badge, Btn, Card, Chip, Mono, inputClass, useToast } from './ui';
import { StaffGate } from './StaffGate';

const ROLE_TONE: Record<string, string> = { impostor: 'text-coral', detective: 'text-violet', crewmate: 'text-ink' };

export default function Mod() {
  return (
    <StaffGate title="Moderator console" subtitle="Zone moderators approve clues and wildcards and confirm ejections." roles={['moderator', 'admin']}>
      {(who: any, out: any) => <Console who={who} out={out} />}
    </StaffGate>
  );
}

function Console({ who, out }: any) {
  const [zone, setZone] = useState(who.role === 'admin' ? 1 : who.zone);
  const { data, reload } = useLive<any>(`/api/mod/overview?zone=${zone}`, { kind: 'staff', interval: 2500 });
  const [toast, toastView] = useToast();
  const [dispute, setDispute] = useState({ team: '', text: '' });
  const now = useNow();
  useEffect(() => {
    if (data) noteServerTime(data.now);
  }, [data]);
  if (!data) return <div className="p-8 text-muted">Loading zone {zone}…</div>;
  const ev = data.event;
  const rt = roundTime(ev, now);
  const act = async (path: string, ok: string, body?: any) => {
    try {
      await api(path, { method: 'POST', body: body || {}, kind: 'staff' });
      toast(ok);
      reload();
    } catch (e: any) {
      toast(e.message, 'err');
    }
  };
  const q = who.role === 'admin' ? `?zone=${zone}` : '';
  const pendingEjection = data.ejection?.status === 'pending';

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5 p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Badge />
          <div>
            <h1 className="m-0 font-display text-2xl font-bold">Zone {zone} console</h1>
            <p className="m-0 text-sm text-muted">
              Signed in as {who.username} · Round {ev.round || '-'} · {ev.status === 'running' ? `${mmss(rt)} (${ev.phase})` : ev.status} · roles are shown to staff only. Never say them aloud.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {who.role === 'admin' && (
            <select className={inputClass} value={zone} onChange={(e) => setZone(Number(e.target.value))} aria-label="Zone">
              {[1, 2, 3, 4, 5].map((z) => (
                <option key={z} value={z}>Zone {z}</option>
              ))}
            </select>
          )}
          <Chip>Drops so far <Mono className="text-cyan">{data.drops_so_far}</Mono></Chip>
          <Chip>Turnout <Mono className="text-cyan">{data.turnout.voted} / {data.turnout.eligible}</Mono></Chip>
          <button type="button" className="min-h-11 text-xs text-muted underline" onClick={out}>Sign out</button>
        </div>
      </header>
      {data.buzzers.length > 0 && (
        <div className="rounded-xl border border-amber bg-gold px-4 py-3 text-sm text-amber">
          Emergency buzzer pressed by {data.buzzers.map((b: any) => b.team_id).join(', ')}. Hold a 60-second standing huddle and announce only the number of drops so far: <b>{data.drops_so_far}</b>.
        </div>
      )}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card title="Roster" className="lg:col-span-7">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] border-collapse text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-muted">
                  <th className="p-2">Team</th><th className="p-2">Name</th><th className="p-2">Role</th><th className="p-2">Seat</th><th className="p-2">Tests</th><th className="p-2">Score</th><th className="p-2">Laptop</th>
                </tr>
              </thead>
              <tbody>
                {data.roster.map((t: any) => (
                  <tr key={t.id} className="border-t border-line">
                    <td className="p-2"><span className="flex items-center gap-2"><Crew id={t.id} size={30} out={t.status === 'ejected'} /><Mono className="font-bold text-cyan">{t.id}</Mono></span></td>
                    <td className="p-2">{t.name}</td>
                    <td className={`p-2 font-semibold ${t.status === 'ejected' ? 'text-muted' : ROLE_TONE[t.role]}`}>{t.status === 'ejected' ? `ghost (${t.role})` : t.role}{t.ally ? <span className="font-normal text-muted"> → {t.ally}</span> : null}</td>
                    <td className="whitespace-nowrap p-2"><Mono className="text-muted">{t.seat || '-'}</Mono></td>
                    <td className="p-2"><Mono>{t.tests ? `${t.tests.passed}/${t.tests.failed}` : '-'}</Mono></td>
                    <td className="p-2"><Mono>{t.total}</Mono></td>
                    <td className="whitespace-nowrap p-2">{t.last_submission?.late ? <span className="text-coral">late</span> : t.doctor_ok ? <span className="text-mint">ready</span> : <span className="text-muted">?</span>}{t.client === 'browser' && <span className="ml-2 rounded bg-cyan/15 px-1.5 py-px text-[.62rem] font-extrabold uppercase tracking-wider text-cyan">browser</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <div className="flex flex-col gap-5 lg:col-span-5">
          <Card title="Clue" tone="cyan" aside={data.clue?.status === 'draft' ? <Chip tone="amber">auto-approves at 22:00</Chip> : data.clue ? <Chip tone="mint">approved</Chip> : null}>
            {data.clue ? (
              <>
                <p className="m-0 text-base leading-relaxed">{data.clue.text}</p>
                <div className="text-xs text-muted">Source event {data.clue.source_event_id ?? 'none (quiet round)'} · level {data.clue.level} · names nobody{data.clue.reroll ? ` · rerolled ${data.clue.reroll}x` : ''}</div>
                {data.clue.status === 'draft' && <div className="flex gap-2"><Btn className="flex-1" onClick={() => void act(`/api/mod/clue/${data.clue.id}/approve`, 'Clue approved')}>Approve</Btn><Btn tone="ghost" className="flex-1" onClick={() => void act(`/api/mod/clue/${data.clue.id}/reroll`, 'New wording drafted')}>Reroll wording</Btn></div>}
                {data.clue.status === 'approved' && <div className="text-sm text-muted">Read it aloud at 22:00.</div>}
              </>
            ) : <p className="m-0 text-sm text-muted">The draft appears at 20:00.</p>}
          </Card>
          <Card title="Ejection" tone={pendingEjection ? 'alarm' : 'panel'}>
            {data.ejection ? (
              <>
                <div className="text-sm text-muted">{data.ejection.tally.valid} valid votes, {data.ejection.tally.skips} skips · result: <b className="text-ink">{data.ejection.tally.reason}</b></div>
                <div className="flex flex-wrap gap-2">{Object.entries(data.ejection.tally.counts || {}).map(([id, n]: [string, any]) => <Chip key={id}><Mono className="text-cyan">{id}</Mono> {n}</Chip>)}</div>
                {pendingEjection && <div className="flex gap-2"><Btn tone="danger" className="flex-1" onClick={() => void act(`/api/mod/ejection/confirm${q}`, `${data.ejection.team_id} ejected`)}>Confirm: eject {data.ejection.team_id}</Btn><Btn tone="outline" onClick={() => void act(`/api/mod/ejection/cancel${q}`, 'Ejection cancelled')}>Cancel</Btn></div>}
                {data.ejection.status === 'confirmed' && <div className="text-sm text-mint">Confirmed: {data.ejection.team_id} is now a ghost.</div>}
              </>
            ) : <p className="m-0 text-sm text-muted">The tally runs at 29:00. Voting opens at 27:30 and locks at 29:00.</p>}
          </Card>
        </div>
        <Card title="Wildcards waiting for you" className="lg:col-span-6">
          {data.wildcards.length === 0 && <p className="m-0 text-sm text-muted">None. A wildcard is vetted automatically before it reaches you.</p>}
          {data.wildcards.map((w: any) => (
            <div key={w.id} className="flex flex-col gap-2 rounded-xl border border-line bg-ground p-3">
              <div className="text-sm text-muted">From <Mono className="text-ink">{w.team}</Mono> · {w.module} · {w.lines} changed lines · vet passed · {w.detectors.length} detectors</div>
              <pre className="m-0 max-h-48 overflow-auto rounded-lg border border-line p-2 font-mono text-xs leading-6 text-[#BFD0F5]">{w.diff}</pre>
              <div className="flex gap-2"><Btn className="flex-1" onClick={() => void act(`/api/mod/wildcard/${w.id}/approve`, 'Approved for the next drop')}>Approve for the next drop</Btn><Btn tone="outlineDanger" onClick={() => void act(`/api/mod/wildcard/${w.id}/reject`, 'Rejected')}>Reject</Btn></div>
            </div>
          ))}
        </Card>
        <Card title="Patch conflicts" className="lg:col-span-6">
          {data.conflicts.length === 0 && <p className="m-0 text-sm text-muted">No laptop has reported a conflict.</p>}
          {data.conflicts.map((c: any) => (
            <div key={`${c.event}-${c.team}`} className="flex flex-wrap items-center gap-3 text-sm">
              <span className="min-w-48 flex-1"><Mono className="text-cyan">{c.team}</Mono> could not apply patch #{c.event} ({c.status}). The sabotage still counts. {c.resolved_by && <span className="text-mint">Resolved by {c.resolved_by}.</span>}</span>
              {!c.resolved_by && <Btn tone="ghost" onClick={() => void act('/api/mod/conflict', 'Marked resolved', { event: c.event, team: c.team })}>Volunteer applied it</Btn>}
            </div>
          ))}
        </Card>
        <Card title="Sabotage log (authors shown to staff)" className="lg:col-span-7">
          <div className="overflow-x-auto"><table className="w-full min-w-[520px] border-collapse text-sm"><thead><tr className="text-left text-xs uppercase tracking-wide text-muted"><th className="p-2">By</th><th className="p-2">Patch</th><th className="p-2">Kind</th><th className="p-2">Module</th><th className="p-2">Window</th><th className="p-2">Status</th><th className="p-2">Applied</th></tr></thead>
            <tbody>{data.events.map((e: any) => <tr key={e.id} className="border-t border-line"><td className="p-2"><Mono className="text-coral">{e.team}</Mono></td><td className="p-2">{e.patch}</td><td className="p-2 text-muted">{e.kind}{e.tier ? ` · ${e.tier}` : ''}</td><td className="p-2">{e.module}</td><td className="p-2 text-muted">{e.window ?? '-'}</td><td className="p-2">{e.status}</td><td className="p-2"><Mono>{e.applied}</Mono></td></tr>)}</tbody></table></div>
          {data.events.length === 0 && <p className="m-0 text-sm text-muted">Nothing queued this round.</p>}
        </Card>
        <Card title="Ghost whispers" className="lg:col-span-5">
          {data.whispers.filter((w: any) => w.status === 'pending').length === 0 && <p className="m-0 text-sm text-muted">No whispers waiting. Screen them, then publish anonymously.</p>}
          {data.whispers.filter((w: any) => w.status === 'pending').map((w: any) => (
            <div key={w.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="min-w-40 flex-1"><Mono className="text-violet">{w.team_id}</Mono>: &quot;{w.text}&quot;</span>
              <Btn tone="ghost" onClick={() => void act(`/api/mod/whisper/${w.id}/publish`, 'Published anonymously')}>Publish</Btn><Btn tone="outlineDanger" onClick={() => void act(`/api/mod/whisper/${w.id}/reject`, 'Rejected')}>Reject</Btn></div>
          ))}
        </Card>
        <Card title="Back channel (read-only)" className="lg:col-span-6">
          {data.backchannel.length === 0 && <p className="m-0 text-sm text-muted">Allied Impostors have not used it.</p>}
          {data.backchannel.map((m: any, i: number) => <div key={i} className="text-sm"><Mono className="text-coral">{m.from}</Mono> → <Mono>{m.to}</Mono> <span className="text-muted">(R{m.round})</span>: {m.text}</div>)}
        </Card>
        <Card title="Log a dispute" className="lg:col-span-6">
          <p className="m-0 text-sm text-muted">The team tells you; you log it. The judges rule from the audit log in the first minutes of the next round.</p>
          <div className="flex flex-wrap gap-2"><select className={inputClass} value={dispute.team} onChange={(e) => setDispute({ ...dispute, team: e.target.value })} aria-label="Team"><option value="">Team…</option>{data.roster.map((t: any) => <option key={t.id} value={t.id}>{t.id}</option>)}</select>
            <input className={`${inputClass} min-w-48 flex-1`} value={dispute.text} onChange={(e) => setDispute({ ...dispute, text: e.target.value })} placeholder="What happened?" aria-label="Dispute text" />
            <Btn tone="ghost" onClick={async () => { await act(`/api/mod/dispute${q}`, 'Logged', { team: dispute.team, text: dispute.text }); setDispute({ team: '', text: '' }); }}>Log</Btn></div>
          {data.disputes.slice(0, 4).map((d: any) => <div key={d.id} className="text-xs text-muted">#{d.id} {d.team_id || ''}: {d.text} {d.ruling ? `→ ruling: ${d.ruling}` : '(open)'}</div>)}
        </Card>
      </div>
      {toastView}
    </div>
  );
}
