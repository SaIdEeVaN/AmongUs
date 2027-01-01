import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Bell, CheckCircle2, LogOut, MessageCircle, Shield, XCircle } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useToast } from '@/context/ToastContext';
import {
  formatMmSs,
  liveApi,
  liveSignOut,
  roundTime,
  useLive,
  useNow,
  useSession,
  type StaffSessionInfo,
} from '@/services/liveClient';
import { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => SUIT_CYCLE[(Number(id.replace(/\D+/g, '')) || 0) % SUIT_CYCLE.length];

interface ModOverview {
  now: number;
  event: { status: string; round: number; phase: string; started_at: number | null; paused_at: number | null; paused_total: number; scale: number; round_seconds: number };
  zones: number[];
  drops_so_far: number;
  turnout: { voted: number; eligible: number };
  buzzers: { team_id: string }[];
  roster: { id: string; name: string; role: string; status: string; seat: string; ally: string | null; total: number; doctor_ok: boolean; client: string; tests: { passed: number; failed: number } | null }[];
  clue: { id: number; text: string; status: string; level: number; reroll: number; source_event_id: number | null } | null;
  ejection: { status: string; team_id: string | null; tally: { reason: string; valid: number; skips: number; counts: Record<string, number> } } | null;
  wildcards: { id: number; team: string; module: string; lines: number; diff: string; detectors: unknown[] }[];
  conflicts: { event: number; team: string; status: string; resolved_by: string | null }[];
  events: { id: number; team: string; patch: string; kind: string; tier: string | null; module: string; window: number | null; status: string; applied: string }[];
  whispers: { id: number; team_id: string; text: string; status: string }[];
  backchannel: { from: string; to: string; round: number; text: string }[];
  disputes: { id: number; team_id: string | null; text: string; ruling: string | null }[];
}

export const ModeratorPage: React.FC = () => {
  const navigate = useNavigate();
  const staff = useSession<StaffSessionInfo>('staff');
  const { pushToast } = useToast();
  const now = useNow(500);

  const [zone, setZone] = useState<number>(staff?.role === 'admin' ? 1 : staff?.zone || 1);
  const [busy, setBusy] = useState(false);
  const [disputeTeam, setDisputeTeam] = useState('');
  const [disputeText, setDisputeText] = useState('');

  const { data, error, reload } = useLive<ModOverview>(`/api/mod/overview?zone=${zone}`, {
    kind: 'staff',
    interval: 2500,
    enabled: Boolean(staff?.token),
  });

  const act = async (path: string, okMsg: string, body?: unknown, onDone?: () => void) => {
    if (busy) return;
    setBusy(true);
    try {
      await liveApi(path, { method: 'POST', kind: 'staff', body });
      pushToast('UPDATED', okMsg, 'success');
      onDone?.();
      reload();
    } catch (e) {
      pushToast('ERROR', (e as Error).message, 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleSignOut = async () => {
    await liveSignOut('staff');
    navigate('/login', { state: { mode: 'admin' } });
  };

  const q = staff?.role === 'admin' ? `?zone=${zone}` : '';
  const rt = roundTime(data?.event as never, now);
  const pendingEjection = data?.ejection?.status === 'pending';

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6">
        <header className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading text-[10px] font-bold uppercase tracking-[0.24em] text-[#22D3EE]">
              Zone Moderator Console · Staff Only
            </span>
            <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-white sm:text-4xl">
              Zone {zone} Control
            </h1>
            <p className="text-xs text-[#CBD5E1]">
              {staff?.username} · Round {data?.event.round || '—'} ·{' '}
              {data?.event.status === 'running' ? `${formatMmSs(rt)} (${data.event.phase})` : data?.event.status || 'connecting'}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {staff?.role === 'admin' && (
              <select
                value={zone}
                onChange={(e) => setZone(Number(e.target.value))}
                aria-label="Zone selector"
                className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs font-bold text-white"
              >
                {(data?.zones?.length ? data.zones : [1, 2, 3, 4, 5]).map((z) => (
                  <option key={z} value={z}>Zone {z}</option>
                ))}
              </select>
            )}
            {data && (
              <>
                <StatusBadge label={`Drops: ${data.drops_so_far}`} tone="cyan" />
                <StatusBadge label={`Turnout ${data.turnout.voted}/${data.turnout.eligible}`} tone="waiting" />
              </>
            )}
            <TacticalButton variant="ghost" size="sm" onClick={() => void handleSignOut()}>
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </TacticalButton>
          </div>
        </header>

        {error && (
          <div role="alert" className="mb-4 rounded-xl border border-[#FF4747]/60 bg-[#3B0E16]/90 px-4 py-2 text-xs font-semibold text-[#FFB3B3]">
            {error.message}
          </div>
        )}

        {!data ? (
          <HudPanel tone="cyan" className="p-8 text-center text-sm text-[#94A3B8]">
            Loading Zone {zone} telemetry...
          </HudPanel>
        ) : (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {data.buzzers.length > 0 && (
              <div className="lg:col-span-12">
                <div className="flex items-center gap-2 rounded-xl border-2 border-amber-400 bg-[#2B1F06]/95 px-4 py-3 text-xs font-semibold text-amber-200">
                  <Bell className="h-4 w-4 text-amber-300" />
                  Emergency buzzer pressed by {data.buzzers.map((b) => b.team_id).join(', ')}. Announce only the number of drops so far: <strong>{data.drops_so_far}</strong>.
                </div>
              </div>
            )}

            <HudPanel tone="default" className="p-4 lg:col-span-7">
              <h2 className="font-heading mb-3 text-sm font-bold uppercase text-white">Zone Roster</h2>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[540px] border-collapse text-left text-xs">
                  <thead className="text-[10px] uppercase tracking-wider text-[#94A3B8]">
                    <tr>
                      <th className="p-2">Team</th>
                      <th className="p-2">Name</th>
                      <th className="p-2">Role</th>
                      <th className="p-2">Tests</th>
                      <th className="p-2">Score</th>
                      <th className="p-2">Client</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.roster.map((t) => (
                      <tr key={t.id} className="border-t border-[#243047]">
                        <td className="p-2">
                          <span className="inline-flex items-center gap-1.5 font-mono font-bold text-[#22D3EE]">
                            <CrewmateSprite variant={suitForId(t.id)} pose="idle" className="h-6 w-5" />
                            {t.id}
                          </span>
                        </td>
                        <td className="p-2 text-white">{t.name}</td>
                        <td className={`p-2 font-bold capitalize ${t.role === 'impostor' ? 'text-[#FF6B6B]' : 'text-[#CBD5E1]'}`}>
                          {t.status !== 'active' ? `${t.status} (${t.role})` : t.role}
                          {t.ally ? ` → ${t.ally}` : ''}
                        </td>
                        <td className="p-2 font-mono">{t.tests ? `${t.tests.passed}/${t.tests.failed}` : '—'}</td>
                        <td className="p-2 font-mono text-white">{t.total}</td>
                        <td className="p-2 text-[#94A3B8]">{t.client}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </HudPanel>

            <div className="space-y-4 lg:col-span-5">
              <HudPanel tone="cyan" className="p-4">
                <div className="mb-2 flex items-center justify-between">
                  <h2 className="font-heading text-sm font-bold uppercase text-[#00E5FF]">Zone Clue</h2>
                  {data.clue && <StatusBadge label={data.clue.status} tone={data.clue.status === 'approved' ? 'ready' : 'waiting'} />}
                </div>
                {data.clue ? (
                  <>
                    <p className="text-sm text-white">{data.clue.text}</p>
                    <p className="mt-1 text-[11px] text-[#94A3B8]">Level {data.clue.level} · rerolls {data.clue.reroll}</p>
                    {data.clue.status === 'draft' && (
                      <div className="mt-3 flex gap-2">
                        <TacticalButton variant="accent" size="sm" className="flex-1" disabled={busy} onClick={() => void act(`/api/mod/clue/${data.clue!.id}/approve`, 'Clue approved')}>
                          Approve
                        </TacticalButton>
                        <TacticalButton variant="ghost" size="sm" className="flex-1" disabled={busy} onClick={() => void act(`/api/mod/clue/${data.clue!.id}/reroll`, 'New wording drafted')}>
                          Reroll
                        </TacticalButton>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-xs text-[#94A3B8]">Draft appears at 20:00.</p>
                )}
              </HudPanel>

              <HudPanel tone={pendingEjection ? 'red' : 'default'} className="p-4">
                <h2 className="font-heading mb-2 flex items-center gap-2 text-sm font-bold uppercase text-white">
                  <AlertTriangle className="h-4 w-4 text-[#FF6B6B]" />
                  Ejection Control
                </h2>
                {data.ejection ? (
                  <>
                    <p className="text-xs text-[#CBD5E1]">
                      {data.ejection.tally.valid} valid · {data.ejection.tally.skips} skips · <strong>{data.ejection.tally.reason}</strong>
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {Object.entries(data.ejection.tally.counts || {}).map(([id, n]) => (
                        <StatusBadge key={id} label={`${id}: ${n}`} tone="cyan" />
                      ))}
                    </div>
                    {pendingEjection && (
                      <div className="mt-3 flex gap-2">
                        <TacticalButton variant="primary" size="sm" className="flex-1" disabled={busy} onClick={() => void act(`/api/mod/ejection/confirm${q}`, `${data.ejection!.team_id} ejected`)}>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Confirm {data.ejection.team_id}
                        </TacticalButton>
                        <TacticalButton variant="ghost" size="sm" disabled={busy} onClick={() => {
                          if (window.confirm(`Cancel ejection of ${data.ejection!.team_id}?`)) {
                            void act(`/api/mod/ejection/cancel${q}`, 'Ejection cancelled');
                          }
                        }}>
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel
                        </TacticalButton>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-xs text-[#94A3B8]">Tally runs when voting locks at 29:00.</p>
                )}
              </HudPanel>
            </div>

            <HudPanel tone="red" className="p-4 lg:col-span-6">
              <h2 className="font-heading mb-3 text-sm font-bold uppercase text-[#FF6B6B]">
                Wildcards Waiting ({data.wildcards.length})
              </h2>
              {data.wildcards.length === 0 ? (
                <p className="text-xs text-[#94A3B8]">No vetted wildcards awaiting review.</p>
              ) : (
                <div className="space-y-3">
                  {data.wildcards.map((w) => (
                    <div key={w.id} className="rounded-xl border border-[#324261] bg-[#070B14] p-3 text-xs">
                      <div className="mb-1 text-[#CBD5E1]">
                        <span className="font-mono font-bold text-[#FF6B6B]">{w.team}</span> · {w.module} · {w.lines} lines
                      </div>
                      <pre className="max-h-36 overflow-auto rounded bg-[#0B0F1A] p-2 font-mono text-[11px] text-[#BFD0F5]">
                        {w.diff}
                      </pre>
                      <div className="mt-2 flex gap-2">
                        <TacticalButton variant="accent" size="sm" disabled={busy} onClick={() => void act(`/api/mod/wildcard/${w.id}/approve`, 'Wildcard approved')}>
                          Approve
                        </TacticalButton>
                        <TacticalButton variant="primary" size="sm" disabled={busy} onClick={() => void act(`/api/mod/wildcard/${w.id}/reject`, 'Wildcard rejected')}>
                          Reject
                        </TacticalButton>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </HudPanel>

            <HudPanel tone="default" className="p-4 lg:col-span-6">
              <h2 className="font-heading mb-3 flex items-center gap-2 text-sm font-bold uppercase text-violet-300">
                <MessageCircle className="h-4 w-4" />
                Ghost Whispers & Conflicts
              </h2>
              <div className="space-y-2 text-xs">
                {data.whispers.filter((w) => w.status === 'pending').map((w) => (
                  <div key={w.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-violet-400/40 bg-[#0B0F1A] px-3 py-2">
                    <span className="text-white"><strong className="font-mono text-violet-300">{w.team_id}:</strong> “{w.text}”</span>
                    <div className="flex gap-1.5">
                      <TacticalButton variant="accent" size="sm" disabled={busy} onClick={() => void act(`/api/mod/whisper/${w.id}/publish`, 'Published anonymously')}>Publish</TacticalButton>
                      <TacticalButton variant="ghost" size="sm" disabled={busy} onClick={() => void act(`/api/mod/whisper/${w.id}/reject`, 'Whisper rejected')}>Reject</TacticalButton>
                    </div>
                  </div>
                ))}
                {data.conflicts.filter((c) => !c.resolved_by).map((c) => (
                  <div key={`${c.event}-${c.team}`} className="flex items-center justify-between gap-2 rounded-lg border border-amber-400/40 bg-[#2B1F06]/60 px-3 py-2">
                    <span><strong className="font-mono">{c.team}</strong> conflict on patch #{c.event}</span>
                    <TacticalButton variant="gold" size="sm" disabled={busy} onClick={() => void act('/api/mod/conflict', 'Resolved', { event: c.event, team: c.team })}>
                      Mark Applied
                    </TacticalButton>
                  </div>
                ))}
                {data.whispers.filter((w) => w.status === 'pending').length === 0 && data.conflicts.filter((c) => !c.resolved_by).length === 0 && (
                  <p className="text-[#94A3B8]">No pending whispers or patch conflicts.</p>
                )}
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-4 lg:col-span-6">
              <h2 className="font-heading mb-2 flex items-center gap-2 text-sm font-bold uppercase text-[#94A3B8]">
                <Shield className="h-4 w-4 text-[#FF6B6B]" />
                Ally Back Channel (Read-Only)
              </h2>
              <div className="max-h-36 space-y-1 overflow-y-auto text-xs">
                {data.backchannel.length === 0 ? (
                  <p className="text-[#64748B]">No back-channel traffic.</p>
                ) : (
                  data.backchannel.map((m, i) => (
                    <div key={i} className="text-[#CBD5E1]">
                      <span className="font-mono text-[#FF6B6B]">{m.from}</span> → <span className="font-mono">{m.to}</span> (R{m.round}): {m.text}
                    </div>
                  ))
                )}
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-4 lg:col-span-6">
              <h2 className="font-heading mb-2 text-sm font-bold uppercase text-[#94A3B8]">Log Dispute</h2>
              <div className="flex flex-wrap gap-2">
                <select
                  value={disputeTeam}
                  onChange={(e) => setDisputeTeam(e.target.value)}
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="">Team...</option>
                  {data.roster.map((t) => <option key={t.id} value={t.id}>{t.id}</option>)}
                </select>
                <input
                  type="text"
                  value={disputeText}
                  onChange={(e) => setDisputeText(e.target.value)}
                  placeholder="Describe incident..."
                  className="min-w-[180px] flex-1 rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                />
                <TacticalButton
                  variant="accent"
                  size="sm"
                  disabled={busy || !disputeText.trim()}
                  onClick={() => void act(`/api/mod/dispute${q}`, 'Dispute logged', { team: disputeTeam, text: disputeText }, () => setDisputeText(''))}
                >
                  Log
                </TacticalButton>
              </div>
            </HudPanel>
          </div>
        )}
      </main>
    </div>
  );
};
