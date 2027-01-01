import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Code2, Clock, Activity, ArrowRight, ArrowLeft, MessageCircle, AlertTriangle } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { formatMmSs } from '@/services/liveClient';

export const ClueRevealPage: React.FC = () => {
  const navigate = useNavigate();
  const { teamState, rt } = useLiveGame();
  const { playSfx } = useSound();

  useEffect(() => {
    playSfx('clue');
  }, [playSfx]);

  if (!teamState) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="meeting" scene="meeting" scrim="light" />
        <Navbar />
        <main className="relative z-10 mx-auto flex max-w-4xl flex-1 items-center justify-center p-8 text-sm text-[#94A3B8]">
          Loading zone clues...
        </main>
      </div>
    );
  }

    const ev = teamState.event;
    const clue = teamState.clue;
    const label =
      rt < ev.discussion_at
        ? 'Discussion Opens'
        : rt < ev.voting_at
          ? 'Discussion'
          : rt < ev.voting_lock
            ? 'Votes Lock In'
            : 'Round Ends';
    const clockSec =
      rt < ev.discussion_at
        ? ev.discussion_at - rt
        : rt < ev.voting_at
          ? ev.voting_at - rt
          : rt < ev.voting_lock
            ? ev.voting_lock - rt
            : ev.round_seconds - rt;

    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="crewmate" scene="meeting" scrim="light" />
        <Navbar />

        <main className="relative z-10 mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-4 py-10 sm:px-6">
          <LiveAlertsBanner />

          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Zone {teamState.team.zone ?? '—'} Evidence-Based Telemetry
              </span>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                Round {clue?.round ?? ev.round} — Clue Reveal
              </h1>
            </div>
            {ev.status === 'running' && (
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/90 px-4 py-2 ring-1 ring-inset ring-[#00E5FF]/50">
                <Clock className="h-4 w-4 text-[#00E5FF]" />
                <span className="text-xs font-semibold text-[#94A3B8]">{label}:</span>
                <span className="font-mono text-base font-bold text-[#00E5FF]">
                  {formatMmSs(Math.max(0, clockSec))}
                </span>
              </div>
            )}
          </div>

          <HudPanel tone="cyan" className="relative overflow-hidden p-6 sm:p-10">
            {clue ? (
              <div className="space-y-4">
                <div className="flex flex-col items-center gap-6 text-center sm:flex-row sm:text-left">
                  <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl border-2 border-[#00E5FF] bg-[#0B0F1A] shadow-[0_0_24px_rgba(0,229,255,0.3)]">
                    <Code2 className="h-10 w-10 text-[#00E5FF]" />
                  </div>
                  <div>
                    <div className="mb-2 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                      <StatusBadge label={`Zone ${teamState.team.zone} Verified Clue`} tone="cyan" />
                      <span className="text-xs text-[#94A3B8]">
                        Approved by moderator — names what changed, never who
                      </span>
                    </div>
                    <p className="text-lg font-bold leading-relaxed text-[#E2E8F0] sm:text-xl">
                      “{clue.text}”
                    </p>
                  </div>
                </div>

                {clue.notes?.length > 0 && (
                  <div className="space-y-2 border-t border-[#243047] pt-4">
                    {clue.notes.map((n, i) => (
                      <div
                        key={i}
                        className={`flex flex-wrap items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs ${
                          n.kind === 'smear'
                            ? 'border-dashed border-[#FF4747]/60 bg-[#3B0E16]/55 text-[#FECACA]'
                            : 'border-violet-400/45 bg-violet-950/55 text-violet-100'
                        }`}
                      >
                        {n.kind === 'smear' ? (
                          <AlertTriangle className="h-4 w-4 shrink-0 text-[#FF6B6B]" />
                        ) : (
                          <MessageCircle className="h-4 w-4 shrink-0 text-violet-300" />
                        )}
                        <StatusBadge
                          label={n.kind === 'smear' ? 'Unverified Tip' : 'Ghost Whisper'}
                          tone={n.kind === 'smear' ? 'danger' : 'cyan'}
                        />
                        <span className="font-semibold">{n.text}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="py-6 text-center">
                <p className="font-heading text-lg font-bold uppercase text-[#22D3EE]">
                  Incoming Zone Clue
                </p>
                <p className="mt-2 text-xs text-[#CBD5E1]">
                  Arrives when the round clock reaches{' '}
                  <span className="font-mono font-bold text-white">
                    {formatMmSs(ev.hard_stop || 1320)}
                  </span>{' '}
                  after moderator approval.
                </p>
              </div>
            )}
          </HudPanel>

          <HudPanel tone="default" className="mt-6 p-5">
            <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
              <Activity className="h-4 w-4" />
              Previous Rounds Clue Log
            </div>
            {teamState.history.length === 0 ? (
              <p className="text-xs text-[#94A3B8]">Earlier rounds’ approved clues will appear here.</p>
            ) : (
              <ol className="space-y-2 text-xs">
                {teamState.history.map((h) => (
                  <li key={h.round} className="rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2 text-[#E2E8F0]">
                    <span className="font-mono mr-2 font-bold text-[#22D3EE]">R{h.round}</span>
                    {h.text}
                  </li>
                ))}
              </ol>
            )}
          </HudPanel>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <TacticalButton variant="ghost" size="md" onClick={() => navigate('/gameplay')}>
              <ArrowLeft className="h-4 w-4" />
              Back to Mission
            </TacticalButton>
            <TacticalButton variant="primary" size="lg" onClick={() => navigate('/voting')}>
              Proceed to Zone Voting
              <ArrowRight className="h-4 w-4" />
            </TacticalButton>
          </div>
        </main>
      </div>
    );
};
