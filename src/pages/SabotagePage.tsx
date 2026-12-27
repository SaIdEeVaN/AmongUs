import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Clock, ShieldAlert, Send, Terminal, Flame, MessageSquare } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api, mmss, useLive } from '@/services/liveApi';

interface SabotageState {
  open: boolean;
  reason?: string;
  round: number;
  budget: { used: number; total: number };
  cooldown: number;
  next_window?: { number: number; at: number; label: string } | null;
  menu: {
    id: string;
    tier: 'minor' | 'major' | 'critical';
    module: string;
    title: string;
    points: number;
    heat: number;
    visible?: boolean;
    locked?: string | null;
  }[];
  herrings?: { id: string; module: string; title: string }[];
  wildcard?: { used: boolean; limit: number };
  vent_used?: boolean;
  last_stand?: { round: number; available: boolean };
  smear?: { used: boolean; cost: number };
  heat?: { total: number; level: number };
  queue?: { patch_id: string; status: string }[];
}

interface BackchannelData {
  left: number;
  messages: { round: number; mine: boolean; text: string; at: number }[];
}

export const SabotagePage: React.FC = () => {
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const { data, error, reload } = useLive<SabotageState>('/api/role/sabotage', { interval: 2500 });
  const inbox = useLive<BackchannelData>('/api/role/backchannel', { interval: 4000, enabled: Boolean(data) });

  const [vent, setVent] = useState(false);
  const [wild, setWild] = useState({ open: false, diff: '', note: '' });
  const [smear, setSmear] = useState({ open: false, target: '', text: '' });
  const [chat, setChat] = useState('');
  const [busyKey, setBusyKey] = useState('');

  if (!state) return null;

  const act = async (key: string, fn: () => Promise<unknown>, okMsg: string) => {
    setBusyKey(key);
    try {
      await fn();
      playSfx('sabotage');
      pushToast('SABOTAGE UPDATED', okMsg, 'danger');
      reload();
      inbox.reload();
    } catch (e: any) {
      playSfx('err');
      pushToast('ACTION BLOCKED', e?.message || 'Request failed', 'danger');
    } finally {
      setBusyKey('');
    }
  };

  if (error && !data) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="impostor" scene="impostor" scrim="medium" />
        <Navbar />
        <main className="relative z-10 mx-auto flex max-w-lg flex-1 items-center justify-center px-4">
          <HudPanel tone="red" className="w-full p-7 text-center">
            <ShieldAlert className="mx-auto h-11 w-11 text-[#FF3B3B]" />
            <h1 className="font-display mt-3 text-3xl uppercase tracking-wider text-white">
              Impostor Clearance Required
            </h1>
            <p className="mt-2 text-xs text-[#94A3B8]">
              {error.message || 'Screen 08 is strictly restricted to active Impostor squads.'}
            </p>
            <Link to="/gameplay" className="mt-5 inline-block">
              <TacticalButton variant="accent" size="md">
                <Terminal className="h-4 w-4" />
                Return to Mission Workspace
              </TacticalButton>
            </Link>
          </HudPanel>
        </main>
      </div>
    );
  }

  const crew = state.voting?.candidates || [];
  const tierColors = {
    minor: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    major: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
    critical: 'bg-[#FF3B3B]/20 text-[#FF8A8A] border-[#FF3B3B]/60',
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="impostor" scene="impostor" scrim="medium" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 space-y-5 px-4 py-6 sm:px-6 lg:px-8">
        <HudPanel tone="red" className="px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <motion.span
                  animate={{ opacity: [0.4, 1, 0.4] }}
                  transition={{ duration: 2.2, repeat: Infinity }}
                  className="h-2.5 w-2.5 rounded-full bg-[#FF3B3B]"
                />
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#FF3B3B]">
                  Screen 08 · Authorized Impostor Terminal
                </span>
              </div>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0]">
                IMPOSTOR — <span className="text-[#FF3B3B]">SABOTAGE</span>
              </h1>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {data && (
                <>
                  <StatusBadge label={`Budget ${data.budget?.used ?? 0}/${data.budget?.total ?? 2}`} tone="cyan" />
                  <StatusBadge label={`Cooldown ${mmss(data.cooldown || 0)}`} tone="waiting" />
                </>
              )}
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3.5 py-1.5 ring-1 ring-inset ring-[#FF3B3B]/60">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-extrabold text-[#E2E8F0]">
                  R{state.event.round} · {mmss(state.event.round_seconds - rt)}
                </span>
              </div>
              <Link to="/gameplay">
                <TacticalButton variant="ghost" size="sm">
                  <Terminal className="h-3.5 w-3.5" />
                  Mission IDE
                </TacticalButton>
              </Link>
            </div>
          </div>
        </HudPanel>

        {!data ? (
          <HudPanel tone="red" className="p-6 text-sm text-[#94A3B8]">
            Loading sabotage telemetry…
          </HudPanel>
        ) : (
          <div className="grid gap-5 lg:grid-cols-12">
            {/* LEFT: Sabotage Menu + Red Herrings + Heat */}
            <div className="space-y-4 lg:col-span-7">
              <HudPanel tone="red" className="p-5">
                <div className="flex items-center justify-between">
                  <span className="font-heading flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-amber-300">
                    <Flame className="h-4 w-4" />
                    Own Heat Meter (Confidential)
                  </span>
                  <span className="font-mono text-xs font-bold text-amber-300">{data.heat?.total ?? 0} of 7+</span>
                </div>
                <div className="mt-2.5 flex gap-1.5" role="img" aria-label={`Heat ${data.heat?.total ?? 0} of 7`}>
                  {Array.from({ length: 7 }, (_, i) => (
                    <div
                      key={i}
                      className={`h-2.5 flex-1 rounded ${i < (data.heat?.total || 0) ? 'bg-amber-400' : 'bg-[#0B0F1A]'}`}
                    />
                  ))}
                </div>
                <p className="mt-2 text-[11px] text-[#94A3B8]">
                  Heat sharpens the clue: 1–2 module, 3–4 plus drop window, 5–6 plus change type, 7+ plus cleared teams. Halves each round.
                </p>
              </HudPanel>

              {!data.open && data.reason && (
                <div className="rounded-xl border border-amber-500/50 bg-[#3A2C08]/85 px-4 py-2.5 text-xs font-bold text-amber-200">
                  {data.reason}
                </div>
              )}

              <HudPanel tone="red" className="space-y-3 p-5">
                <h2 className="font-heading text-xs font-bold uppercase tracking-wider text-[#FF6B6B]">
                  Reversible Sabotage Catalog
                </h2>
                <div className="space-y-2.5">
                  {data.menu?.map((m) => (
                    <div
                      key={m.id}
                      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 bg-[#0B0F1A]/90 px-4 py-3 ${
                        m.tier === 'critical' ? 'border-[#FF3B3B]/60' : 'border-[#243047]'
                      }`}
                    >
                      <div className="min-w-48 flex-1">
                        <div className="flex items-center gap-2">
                          <span className={`rounded border px-2 py-0.5 text-[10px] font-bold uppercase ${tierColors[m.tier]}`}>
                            {m.tier}
                          </span>
                          <span className="font-heading text-sm font-bold text-[#E2E8F0]">{m.title}</span>
                        </div>
                        <p className="mt-1 text-xs text-[#94A3B8]">
                          {m.module} · +{m.points} pts · heat +{m.heat}
                          {m.visible ? ' · visible in ship test' : ''}
                        </p>
                      </div>
                      <TacticalButton
                        variant={m.tier === 'critical' ? 'primary' : 'accent'}
                        size="sm"
                        disabled={!data.open || Boolean(m.locked) || busyKey === m.id}
                        title={m.locked || ''}
                        onClick={() =>
                          void act(
                            m.id,
                            () => api('/api/role/sabotage', { method: 'POST', body: { patch: m.id, vent } }),
                            `${m.id} queued for ${data.next_window?.label || 'the next drop'}`,
                          )
                        }
                      >
                        {m.tier === 'critical'
                          ? 'Trigger Meltdown'
                          : data.next_window
                            ? `Queue @ ${mmss(data.next_window.at)}`
                            : 'Closed'}
                      </TacticalButton>
                    </div>
                  ))}

                  {data.herrings?.map((h) => (
                    <div
                      key={h.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-[#3A4A75] bg-[#0B0F1A]/65 px-4 py-3"
                    >
                      <div>
                        <span className="rounded bg-white/10 px-2 py-0.5 text-[10px] font-bold uppercase text-[#94A3B8]">
                          Red Herring
                        </span>
                        <div className="font-heading mt-1 text-sm font-bold text-[#E2E8F0]">{h.title}</div>
                        <div className="text-xs text-[#94A3B8]">{h.module} · 1 budget · 0 pts · 0 heat</div>
                      </div>
                      <TacticalButton
                        variant="ghost"
                        size="sm"
                        disabled={!data.open || Boolean(busyKey)}
                        onClick={() =>
                          void act(
                            h.id,
                            () => api('/api/role/sabotage', { method: 'POST', body: { patch: h.id, herring: true } }),
                            'Red herring queued',
                          )
                        }
                      >
                        Queue Herring
                      </TacticalButton>
                    </div>
                  ))}
                </div>
              </HudPanel>
            </div>

            {/* RIGHT: Special Abilities, Wildcard, Smear & Back Channel */}
            <div className="space-y-4 lg:col-span-5">
              <HudPanel tone="default" className="space-y-3 p-5">
                <h2 className="font-heading text-xs font-bold uppercase tracking-wider text-[#E2E8F0]">
                  Tactical Abilities
                </h2>
                <div className="flex flex-wrap gap-2">
                  <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs font-semibold text-[#E2E8F0]">
                    <input
                      type="checkbox"
                      checked={vent}
                      disabled={Boolean(data.vent_used)}
                      onChange={(e) => setVent(e.target.checked)}
                      className="accent-[#00E5FF]"
                    />
                    Vent Next Drop{data.vent_used ? ' (Used)' : ''}
                  </label>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    disabled={Boolean(data.wildcard?.used) || !data.open}
                    onClick={() => setWild((w) => ({ ...w, open: !w.open }))}
                  >
                    Wildcard Diff{data.wildcard?.used ? ' (Used)' : ''}
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    disabled={Boolean(data.smear?.used)}
                    onClick={() => setSmear((s) => ({ ...s, open: !s.open }))}
                  >
                    Smear Tip (-{data.smear?.cost ?? 15})
                  </TacticalButton>
                  {data.last_stand?.available && (
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      onClick={() => {
                        const c = data.menu.find((m) => m.tier === 'critical');
                        if (c) {
                          void act(
                            'laststand',
                            () => api('/api/role/sabotage', { method: 'POST', body: { patch: c.id, last_stand: true } }),
                            'Last Stand launched',
                          );
                        }
                      }}
                    >
                      Last Stand (Free Critical)
                    </TacticalButton>
                  )}
                </div>

                {wild.open && (
                  <div className="space-y-2.5 rounded-xl border border-[#324261] bg-[#0B0F1A] p-3 text-xs">
                    <textarea
                      rows={5}
                      value={wild.diff}
                      onChange={(e) => setWild({ ...wild, diff: e.target.value })}
                      placeholder="diff --git a/orbitmart/billing.py b/orbitmart/billing.py ..."
                      className="w-full rounded-lg border border-[#243047] bg-[#060A14] p-2 font-mono text-xs text-[#E2E8F0]"
                    />
                    <input
                      type="text"
                      value={wild.note}
                      onChange={(e) => setWild({ ...wild, note: e.target.value })}
                      placeholder="Note for your moderator"
                      className="w-full rounded-lg border border-[#243047] bg-[#060A14] px-3 py-2 text-xs text-[#E2E8F0]"
                    />
                    <TacticalButton
                      variant="accent"
                      size="sm"
                      onClick={() =>
                        void act(
                          'wildcard',
                          () => api('/api/role/wildcard', { method: 'POST', body: { diff: wild.diff, note: wild.note } }),
                          'Wildcard sent for moderator vetting',
                        )
                      }
                    >
                      <Send className="h-3.5 w-3.5" />
                      Submit Wildcard
                    </TacticalButton>
                  </div>
                )}

                {smear.open && (
                  <div className="space-y-2.5 rounded-xl border border-[#FF3B3B]/40 bg-[#0B0F1A] p-3 text-xs">
                    <select
                      value={smear.target}
                      onChange={(e) => setSmear({ ...smear, target: e.target.value })}
                      className="w-full rounded-lg border border-[#243047] bg-[#060A14] px-3 py-2 text-xs text-[#E2E8F0]"
                    >
                      <option value="">Target team…</option>
                      {crew.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.id} · {c.name}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      maxLength={140}
                      value={smear.text}
                      onChange={(e) => setSmear({ ...smear, text: e.target.value })}
                      placeholder="Unverified tip text (max 140 chars)"
                      className="w-full rounded-lg border border-[#243047] bg-[#060A14] px-3 py-2 text-xs text-[#E2E8F0]"
                    />
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      onClick={() =>
                        void act(
                          'smear',
                          () => api('/api/role/smear', { method: 'POST', body: { target: smear.target, text: smear.text } }),
                          'Smear Tip posted',
                        )
                      }
                    >
                      Post Unverified Tip
                    </TacticalButton>
                  </div>
                )}
              </HudPanel>

              {/* Back Channel */}
              <HudPanel tone="red" className="p-5">
                <div className="flex items-center justify-between">
                  <span className="font-heading flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#FF6B6B]">
                    <MessageSquare className="h-4 w-4" />
                    Ally Back Channel
                  </span>
                  <span className="font-mono text-xs text-[#94A3B8]">{inbox.data?.left ?? 0} left</span>
                </div>
                <p className="mt-1 text-[11px] text-[#94A3B8]">
                  Up to 3 short messages per round to your ally (moderators can read logs).
                </p>
                <div className="mt-3 max-h-36 space-y-1.5 overflow-y-auto rounded-lg border border-[#243047] bg-[#0B0F1A] p-2.5 text-xs">
                  {!inbox.data?.messages?.length && <span className="text-[#64748B]">No back-channel messages yet.</span>}
                  {inbox.data?.messages?.map((msg, i) => (
                    <div key={i} className={msg.mine ? 'text-[#00E5FF]' : 'text-violet-300'}>
                      <strong>{msg.mine ? 'You' : 'Ally'}</strong> (R{msg.round}): {msg.text}
                    </div>
                  ))}
                </div>
                <form
                  className="mt-3 flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!chat.trim()) return;
                    void act(
                      'chat',
                      () => api('/api/role/backchannel', { method: 'POST', body: { text: chat } }),
                      'Encrypted ally message sent',
                    ).then(() => setChat(''));
                  }}
                >
                  <input
                    type="text"
                    maxLength={140}
                    aria-label="Back channel message"
                    value={chat}
                    onChange={(e) => setChat(e.target.value)}
                    placeholder="Coordinate next drop…"
                    className="min-w-0 flex-1 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-[#E2E8F0]"
                  />
                  <TacticalButton type="submit" variant="ghost" size="sm">
                    Send
                  </TacticalButton>
                </form>
              </HudPanel>

              {data.queue && data.queue.length > 0 && (
                <HudPanel tone="default" className="p-4 text-xs text-[#94A3B8]">
                  <strong className="text-[#E2E8F0]">Queued This Round:</strong>{' '}
                  {data.queue.map((q) => `${q.patch_id} (${q.status})`).join(', ')}. Your own workspace never receives
                  your sabotage drops.
                </HudPanel>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
};
