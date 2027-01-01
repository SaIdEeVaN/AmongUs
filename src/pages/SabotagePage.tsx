import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Clock,
  ShieldAlert,
  Send,
  Terminal,
  Flame,
  MessageSquare,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CodeEditor } from '@/components/editor/CodeEditor';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { formatMmSs, liveApi, useLive } from '@/services/liveClient';

interface LiveSabotageData {
  open: boolean;
  reason?: string | null;
  round: number;
  budget?: { used: number; total: number };
  cooldown?: number;
  next_window?: { id: number; at: number; label: string } | null;
  heat?: { total: number };
  vent_used?: boolean;
  wildcard?: { used: boolean };
  smear?: { used: boolean; cost: number };
  last_stand?: { available: boolean };
  menu?: {
    id: string;
    tier: 'minor' | 'major' | 'critical';
    module: string;
    title: string;
    points: number;
    cascade: boolean;
    heat: number;
    visible: boolean;
    locked?: string | null;
  }[];
  herrings?: { id: string; module: string; title: string }[];
  queue?: { id: number; patch_id: string; status: string; window: number | null; module: string }[];
}

interface BackchannelData {
  left: number;
  messages: { mine: boolean; round: number; text: string }[];
}

const LiveSabotageConsole: React.FC = () => {
  const { teamState, rt } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const sab = useLive<LiveSabotageData>('/api/role/sabotage', { kind: 'team', interval: 2500 });
  const bc = useLive<BackchannelData>('/api/role/backchannel', { kind: 'team', interval: 4000 });

  const [vent, setVent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [wildOpen, setWildOpen] = useState(false);
  const [wildDiff, setWildDiff] = useState('');
  const [wildNote, setWildNote] = useState('');
  const [smearOpen, setSmearOpen] = useState(false);
  const [smearTarget, setSmearTarget] = useState('');
  const [smearText, setSmearText] = useState('');
  const [chatText, setChatText] = useState('');

  const runAction = async (fn: () => Promise<unknown>, okTitle: string, okMsg: string) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
      playSfx('sabotage');
      pushToast(okTitle, okMsg, 'danger');
      sab.reload();
      bc.reload();
    } catch (e) {
      pushToast('ACTION FAILED', (e as Error).message, 'danger');
    } finally {
      setBusy(false);
    }
  };

  const data = sab.data;
  const candidates = teamState?.voting?.candidates || [];

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="impostor" scene="impostor" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        <LiveAlertsBanner />

        <HudPanel tone="red" className="mb-5 px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-[#FF3B3B]" />
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#FF3B3B]">
                  Live Impostor Sabotage Deck · Zone {teamState?.team.zone ?? '—'}
                </span>
              </div>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0]">
                IMPOSTOR — <span className="text-[#FF3B3B]">SABOTAGE</span>
              </h1>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3.5 py-1.5 ring-1 ring-inset ring-[#FF3B3B]/60">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-extrabold text-[#E2E8F0]">
                  R{teamState?.event.round || 0} · {formatMmSs(rt)}
                </span>
              </div>
              <Link to="/gameplay">
                <TacticalButton variant="ghost" size="sm">
                  <Terminal className="h-4 w-4" />
                  Mission IDE
                </TacticalButton>
              </Link>
            </div>
          </div>
        </HudPanel>

        {sab.error ? (
          <HudPanel tone="red" className="p-8 text-center">
            <ShieldAlert className="mx-auto h-10 w-10 text-[#FF3B3B]" />
            <h2 className="font-display mt-2 text-2xl uppercase tracking-wider text-[#E2E8F0]">
              Impostor Clearance Required
            </h2>
            <p className="mx-auto mt-1 max-w-md text-xs text-[#94A3B8]">{sab.error.message}</p>
            <Link to="/gameplay" className="mt-4 inline-block">
              <TacticalButton variant="accent" size="sm">
                Return to Mission Workspace
              </TacticalButton>
            </Link>
          </HudPanel>
        ) : !data ? (
          <HudPanel tone="red" className="p-8 text-center text-sm text-[#94A3B8]">
            Loading sabotage telemetry...
          </HudPanel>
        ) : (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Left: Menu + Special Abilities */}
            <div className="space-y-4 lg:col-span-8">
              <HudPanel tone="red" className="p-5">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="font-heading flex items-center gap-2 text-sm font-bold uppercase text-[#E2E8F0]">
                    <Flame className="h-4 w-4 text-amber-400" />
                    Own Heat: <span className="font-mono text-amber-300">{data.heat?.total ?? 0} / 7+</span>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <StatusBadge label={`Budget ${data.budget?.used ?? 0}/${data.budget?.total ?? 2}`} tone="cyan" />
                    <StatusBadge label={`Cooldown ${formatMmSs(data.cooldown ?? 0)}`} tone="waiting" />
                  </div>
                </div>
                <div className="flex gap-1" role="img" aria-label={`Heat ${data.heat?.total ?? 0} of 7`}>
                  {Array.from({ length: 7 }, (_, i) => (
                    <div
                      key={i}
                      className={`h-2.5 flex-1 rounded ${
                        i < (data.heat?.total ?? 0) ? 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.65)]' : 'bg-[#243047]'
                      }`}
                    />
                  ))}
                </div>
                <p className="mt-2 text-[11px] text-[#94A3B8]">
                  Only your team sees this. Higher heat sharpens the zone clue; heat halves each round.
                </p>
              </HudPanel>

              {!data.open && data.reason && (
                <div className="rounded-xl border border-amber-400/40 bg-[#2B1F06]/90 px-4 py-2.5 text-xs font-semibold text-[#FDE68A]">
                  {data.reason}
                </div>
              )}

              <HudPanel tone="red" className="p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#E2E8F0]">
                    Available Sabotage Patches
                  </h2>
                  <span className="font-mono text-[11px] text-[#94A3B8]">
                    {data.next_window ? `Next drop: ${data.next_window.label}` : 'No windows left'}
                  </span>
                </div>

                <div className="space-y-2.5">
                  {data.menu?.map((m) => (
                    <div
                      key={m.id}
                      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-[#0B0F1A]/85 px-3.5 py-2.5 ${
                        m.tier === 'critical' ? 'border-[#FF3B3B]' : 'border-[#243047]'
                      }`}
                    >
                      <div className="min-w-[200px] flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge
                            label={m.cascade ? 'Cascade' : m.tier}
                            tone={m.tier === 'critical' ? 'danger' : m.tier === 'major' ? 'waiting' : 'ready'}
                          />
                          <span className="font-heading text-sm font-bold text-[#E2E8F0]">{m.title}</span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-[#94A3B8]">
                          {m.module} · +{m.points} pts · heat {m.heat}
                          {m.visible ? ' · visible in tests' : ''}
                          {m.locked ? ` · ${m.locked}` : ''}
                        </p>
                      </div>
                      <TacticalButton
                        variant={m.tier === 'critical' ? 'primary' : 'accent'}
                        size="sm"
                        disabled={!data.open || !!m.locked || busy}
                        onClick={() =>
                          void runAction(
                            () => liveApi('/api/role/sabotage', { method: 'POST', body: { patch: m.id, vent } }),
                            'SABOTAGE QUEUED',
                            `${m.id} scheduled for ${data.next_window?.label || 'next drop'}.`,
                          )
                        }
                      >
                        {m.tier === 'critical' ? 'Reactor Meltdown' : 'Queue'}
                      </TacticalButton>
                    </div>
                  ))}

                  {data.herrings?.map((h) => (
                    <div
                      key={h.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-[#3A4A75] bg-[#0B0F1A]/65 px-3.5 py-2.5"
                    >
                      <div>
                        <StatusBadge label="Red Herring" tone="waiting" />
                        <span className="ml-2 text-xs font-semibold text-[#E2E8F0]">{h.title}</span>
                        <p className="text-[11px] text-[#94A3B8]">{h.module} · 1 budget · 0 pts · 0 heat</p>
                      </div>
                      <TacticalButton
                        variant="ghost"
                        size="sm"
                        disabled={!data.open || busy}
                        onClick={() =>
                          void runAction(
                            () => liveApi('/api/role/sabotage', { method: 'POST', body: { patch: h.id, herring: true } }),
                            'RED HERRING QUEUED',
                            `${h.id} queued to distract the clue log.`,
                          )
                        }
                      >
                        Queue
                      </TacticalButton>
                    </div>
                  ))}
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#243047] pt-4">
                  <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 text-xs font-semibold text-[#E2E8F0]">
                    <input
                      type="checkbox"
                      checked={vent}
                      disabled={data.vent_used}
                      onChange={(e) => setVent(e.target.checked)}
                    />
                    Vent next sabotage {data.vent_used ? '(used)' : ''}
                  </label>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    disabled={data.wildcard?.used || !data.open}
                    onClick={() => setWildOpen((v) => !v)}
                  >
                    Wildcard {data.wildcard?.used ? '(used)' : ''}
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    disabled={data.smear?.used}
                    onClick={() => setSmearOpen((v) => !v)}
                  >
                    Smear Tip (-{data.smear?.cost ?? 15})
                  </TacticalButton>
                  {data.last_stand?.available && (
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      disabled={busy}
                      onClick={() => {
                        const crit = data.menu?.find((m) => m.tier === 'critical');
                        if (!crit) return;
                        void runAction(
                          () => liveApi('/api/role/sabotage', { method: 'POST', body: { patch: crit.id, last_stand: true } }),
                          'LAST STAND LAUNCHED',
                          'Free critical meltdown deployed.',
                        );
                      }}
                    >
                      Last Stand
                    </TacticalButton>
                  )}
                </div>

                {wildOpen && (
                  <div className="mt-4 space-y-2 rounded-xl border border-[#324261] bg-[#070B14] p-3">
                    <div className="h-36 overflow-hidden rounded-lg border border-[#243047]">
                      <CodeEditor
                        key="wildcard-diff"
                        label="Wildcard unified diff"
                        value={wildDiff}
                        onChange={setWildDiff}
                      />
                    </div>
                    <input
                      type="text"
                      value={wildNote}
                      onChange={(e) => setWildNote(e.target.value)}
                      placeholder="Short note for moderator review..."
                      className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white outline-none focus:border-[#00E5FF]"
                    />
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      disabled={busy || !wildDiff.trim()}
                      onClick={() =>
                        void runAction(
                          () => liveApi('/api/role/wildcard', { method: 'POST', body: { diff: wildDiff, note: wildNote } }),
                          'WILDCARD SUBMITTED',
                          'Sent to zone moderator for vetting and approval.',
                        ).then(() => {
                          setWildOpen(false);
                          setWildDiff('');
                          setWildNote('');
                        })
                      }
                    >
                      <Send className="h-3.5 w-3.5" />
                      Submit Wildcard Diff
                    </TacticalButton>
                  </div>
                )}

                {smearOpen && (
                  <div className="mt-4 space-y-2 rounded-xl border border-[#324261] bg-[#070B14] p-3">
                    <select
                      value={smearTarget}
                      onChange={(e) => setSmearTarget(e.target.value)}
                      className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white outline-none focus:border-[#FF3B3B]"
                    >
                      <option value="">Choose target team...</option>
                      {candidates.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.id} — {c.name}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      maxLength={140}
                      value={smearText}
                      onChange={(e) => setSmearText(e.target.value)}
                      placeholder="Unverified tip text (max 140 chars)"
                      className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white outline-none focus:border-[#FF3B3B]"
                    />
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      disabled={busy || !smearTarget || !smearText.trim()}
                      onClick={() =>
                        void runAction(
                          () => liveApi('/api/role/smear', { method: 'POST', body: { target: smearTarget, text: smearText } }),
                          'SMEAR TIP POSTED',
                          'Published as an unverified tip during clue reveal.',
                        ).then(() => {
                          setSmearOpen(false);
                          setSmearText('');
                        })
                      }
                    >
                      Post Smear Tip
                    </TacticalButton>
                  </div>
                )}
              </HudPanel>
            </div>

            {/* Right: Back Channel + Queue History */}
            <div className="space-y-4 lg:col-span-4">
              <HudPanel tone="red" className="p-5">
                <div className="font-heading mb-2 flex items-center justify-between text-xs font-bold uppercase tracking-wider text-[#E2E8F0]">
                  <span className="flex items-center gap-1.5">
                    <MessageSquare className="h-4 w-4 text-[#FF3B3B]" />
                    Ally Back Channel
                  </span>
                  <span className="font-mono text-[11px] text-[#22D3EE]">
                    {bc.data?.left ?? 0} left
                  </span>
                </div>
                <div className="mb-3 max-h-40 space-y-1.5 overflow-y-auto rounded-lg border border-[#243047] bg-[#070B14] p-2.5 text-xs">
                  {(!bc.data?.messages || bc.data.messages.length === 0) ? (
                    <p className="text-[#64748B]">No messages this round.</p>
                  ) : (
                    bc.data.messages.map((m, i) => (
                      <div key={i} className={m.mine ? 'text-[#22D3EE]' : 'text-[#C4B5FD]'}>
                        <strong>{m.mine ? 'You' : 'Ally'}</strong> (R{m.round}): {m.text}
                      </div>
                    ))
                  )}
                </div>
                <form
                  className="flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!chatText.trim()) return;
                    void runAction(
                      () => liveApi('/api/role/backchannel', { method: 'POST', body: { text: chatText } }),
                      'SENT',
                      'Message delivered to your ally.',
                    ).then(() => setChatText(''));
                  }}
                >
                  <input
                    type="text"
                    maxLength={140}
                    value={chatText}
                    onChange={(e) => setChatText(e.target.value)}
                    placeholder="Short message to ally..."
                    className="flex-1 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 text-xs text-white outline-none focus:border-[#22D3EE]"
                  />
                  <TacticalButton variant="accent" size="sm" type="submit" disabled={busy || !chatText.trim()}>
                    Send
                  </TacticalButton>
                </form>
              </HudPanel>

              <HudPanel tone="default" className="p-5">
                <h2 className="font-heading mb-3 text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                  Queued This Round
                </h2>
                {(!data.queue || data.queue.length === 0) ? (
                  <p className="text-xs text-[#64748B]">No sabotages queued yet.</p>
                ) : (
                  <ul className="space-y-2 text-xs">
                    {data.queue.map((q) => (
                      <li
                        key={q.id}
                        className="flex items-center justify-between rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2"
                      >
                        <div>
                          <span className="font-mono font-bold text-[#FF6B6B]">{q.patch_id}</span>
                          <span className="ml-2 text-[#94A3B8]">{q.module}</span>
                        </div>
                        <StatusBadge label={q.status} tone={q.status === 'released' ? 'danger' : 'waiting'} />
                      </li>
                    ))}
                  </ul>
                )}
              </HudPanel>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export const SabotagePage: React.FC = () => <LiveSabotageConsole />;
