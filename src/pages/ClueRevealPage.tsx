import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Code2, Clock, Activity, ArrowRight, ArrowLeft, Info } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { mmss } from '@/services/liveApi';

export const ClueRevealPage: React.FC = () => {
  const navigate = useNavigate();
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();

  useEffect(() => {
    if (state?.clue) playSfx('clue');
  }, [state?.clue?.round]);

  if (!state) return null;

  const ev = state.event;
  const clue = state.clue;
  const round = clue?.round ?? ev.round;
  const discussionAt = ev.discussion_at ?? 1500;
  const votingAt = ev.voting_at ?? 1650;
  const votingLock = ev.voting_lock ?? 1740;

  const phaseLabel =
    rt < discussionAt
      ? 'Discussion opens'
      : rt < votingAt
        ? 'Discussion'
        : rt < votingLock
          ? 'Votes lock in'
          : 'Round ends';
  const remaining =
    rt < discussionAt
      ? discussionAt - rt
      : rt < votingAt
        ? votingAt - rt
        : rt < votingLock
          ? votingLock - rt
          : ev.round_seconds - rt;

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="crewmate" scene="meeting" scrim="light" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-4 py-10 sm:px-6">
        <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Screen 09 · Evidence-Based Telemetry
              </span>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                {round ? `Round ${round} — Clue Reveal` : 'Clue Reveal'}
              </h1>
            </div>
            {ev.status === 'running' && (
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/90 px-4 py-2 ring-1 ring-inset ring-[#00E5FF]/50">
                <Clock className="h-4 w-4 text-[#00E5FF]" />
                <span className="text-xs font-semibold text-[#94A3B8]">{phaseLabel}:</span>
                <span className="font-mono text-base font-bold text-[#00E5FF]">{mmss(remaining)}</span>
              </div>
            )}
          </div>

          {clue ? (
            <HudPanel tone="cyan" className="relative overflow-hidden p-6 sm:p-10">
              <div className="relative flex flex-col items-center gap-6 text-center sm:flex-row sm:text-left">
                <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-2xl border-2 border-[#00E5FF] bg-[#0B0F1A] shadow-[0_0_30px_rgba(0,229,255,0.35)]">
                  <Code2 className="h-11 w-11 text-[#00E5FF]" />
                </div>
                <div>
                  <div className="mb-2 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                    <StatusBadge label={`Zone ${state.team.zone ?? '—'} Verified Clue`} tone="cyan" />
                    <span className="text-xs text-[#94A3B8]">
                      Moderator-approved · names affected systems, never teams
                    </span>
                  </div>
                  <p className="text-lg font-bold leading-relaxed text-[#E2E8F0] sm:text-xl">
                    &ldquo;{clue.text}&rdquo;
                  </p>
                </div>
              </div>

              {clue.notes && clue.notes.length > 0 && (
                <ul className="mt-6 space-y-2.5 border-t border-[#243047] pt-5">
                  {clue.notes.map((note, idx) => {
                    const isSmear = note.kind === 'smear';
                    return (
                      <li
                        key={idx}
                        className={`rounded-xl border px-4 py-3 text-xs ${
                          isSmear
                            ? 'border-dashed border-[#FF3B3B]/60 bg-[#FF3B3B]/10 text-[#FFD0D0]'
                            : 'border-violet-400/50 bg-violet-950/35 text-violet-100'
                        }`}
                      >
                        <StatusBadge
                          label={isSmear ? 'Unverified Smear Tip' : 'Ghost Whisper (Screened)'}
                          tone={isSmear ? 'danger' : 'waiting'}
                        />
                        <p className="mt-1.5 text-sm font-semibold">{note.text}</p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </HudPanel>
          ) : (
            <HudPanel tone="default" className="p-8 text-center">
              <div className="font-heading text-xs font-bold uppercase tracking-widest text-[#00E5FF]">
                Incoming Zone {state.team.zone ?? '—'} Clue
              </div>
              <div className="font-mono mt-3 text-4xl font-extrabold text-[#FF3B3B]">
                Arrives @ {mmss(ev.hard_stop || 1320)}
              </div>
              <p className="mx-auto mt-2 max-w-md text-xs text-[#94A3B8]">
                Verified clues broadcast automatically at the 22:00 hard stop once approved by your zone
                moderator.
              </p>
            </HudPanel>
          )}

          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <HudPanel tone="default" className="p-5">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Info className="h-4 w-4" />
                How to Read Evidence
              </div>
              <ul className="space-y-2 text-xs leading-relaxed text-[#94A3B8]">
                <li>• Verified clues point to a sabotaged module or drop window, never a team name.</li>
                <li>• Higher Impostor Heat sharpens the leaked telemetry across later windows.</li>
                <li>• Notes badged &ldquo;Unverified Smear Tip&rdquo; may be misinformation paid for by Impostors.</li>
                <li>• Ghost Whispers are screened by moderators before publishing anonymously.</li>
              </ul>
            </HudPanel>

            <HudPanel tone="default" className="p-5">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Activity className="h-4 w-4" />
                Zone {state.team.zone ?? '—'} Clue Log
              </div>
              {(!state.history || state.history.length === 0) ? (
                <p className="text-xs text-[#94A3B8]">Prior round clues will appear here after Round 1.</p>
              ) : (
                <ol className="space-y-2 text-xs">
                  {state.history.map((h) => (
                    <li
                      key={h.round}
                      className="rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2 text-[#E2E8F0]"
                    >
                      <span className="mr-2 font-mono font-bold text-[#00E5FF]">R{h.round}</span>
                      {h.text}
                    </li>
                  ))}
                </ol>
              )}
            </HudPanel>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-between gap-4">
            <TacticalButton variant="ghost" size="md" onClick={() => navigate('/gameplay')}>
              <ArrowLeft className="h-4 w-4" />
              Back to Mission
            </TacticalButton>
            <TacticalButton variant="primary" size="lg" onClick={() => navigate('/voting')}>
              Proceed to Zone Voting
              <ArrowRight className="h-4 w-4" />
            </TacticalButton>
          </div>
        </motion.div>
      </main>
    </div>
  );
};
