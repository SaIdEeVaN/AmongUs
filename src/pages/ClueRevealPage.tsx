import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Code2, Clock, FileDiff, Activity, ArrowRight, ArrowLeft } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { ROUND_CHALLENGES } from '@/data/mockGameData';
import { formatTimer } from '@/utils/formatters';

export const ClueRevealPage: React.FC = () => {
  const navigate = useNavigate();
  const { currentTeam, currentRound, zones, activityLogs } = useGame();
  const { playSfx } = useSound();
  const [clueCountdown, setClueCountdown] = useState(3 * 60);

  useEffect(() => {
    playSfx('clue');
    const id = window.setInterval(() => {
      setClueCountdown((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const challenge =
    ROUND_CHALLENGES.find((c) => c.round === currentRound) || ROUND_CHALLENGES[0];
  const zoneState = zones[currentTeam.zone];
  const clueMessage = zoneState.clueText || challenge.defaultClue;
  const zoneLogs = activityLogs.filter(
    (l) => l.zone === currentTeam.zone || l.zone === 'ALL',
  );

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="crewmate" scene="meeting" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-4 py-10 sm:px-6">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Screen 09 · Evidence-Based Telemetry
              </span>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                Round {currentRound} — Clue Reveal
              </h1>
            </div>
            <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/90 px-4 py-2 ring-1 ring-inset ring-[#00E5FF]/50">
              <Clock className="h-4 w-4 text-[#00E5FF]" />
              <span className="text-xs font-semibold text-[#94A3B8]">Discussion:</span>
              <span className="font-mono text-base font-bold text-[#00E5FF]">
                {formatTimer(clueCountdown)}
              </span>
            </div>
          </div>

          {/* Clue Box with Scanner Sweep Animation */}
          <HudPanel tone="cyan" className="relative overflow-hidden p-6 sm:p-10">
            <motion.div
              initial={{ x: '-100%' }}
              animate={{ x: '200%' }}
              transition={{ duration: 1.8, ease: 'easeInOut' }}
              className="pointer-events-none absolute inset-y-0 w-1/3 bg-gradient-to-r from-transparent via-[#00E5FF]/20 to-transparent"
            />
            <div className="relative flex flex-col items-center gap-6 text-center sm:flex-row sm:text-left">
              <motion.div
                initial={{ scale: 0.85, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ delay: 0.15, type: 'spring' }}
                className="flex h-24 w-24 shrink-0 items-center justify-center rounded-2xl border-2 border-[#00E5FF] bg-[#0B0F1A] shadow-[0_0_30px_rgba(0,229,255,0.35)]"
              >
                <Code2 className="h-11 w-11 text-[#00E5FF]" />
              </motion.div>
              <div>
                <div className="mb-2 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                  <StatusBadge label={`Zone ${currentTeam.zone} Verified Clue`} tone="cyan" />
                  <span className="text-xs text-[#94A3B8]">
                    Narrows suspect pool without revealing author
                  </span>
                </div>
                <p className="text-lg font-bold leading-relaxed text-[#E2E8F0] sm:text-xl">
                  “{clueMessage}”
                </p>
              </div>
            </div>
          </HudPanel>

          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <HudPanel tone="red" className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <div className="font-heading flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#FF3B3B]">
                  <FileDiff className="h-4 w-4" />
                  Suspicious Code Modification
                </div>
                <span className="font-mono text-[11px] text-[#94A3B8]">
                  {challenge.suspiciousDiff.timestamp}
                </span>
              </div>
              <div className="rounded-xl border border-[#243047] bg-[#080B14] p-3.5 font-mono text-xs">
                <div className="mb-2 text-[#00E5FF]">File: {challenge.suspiciousDiff.file}</div>
                <motion.div
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.2 }}
                  className="rounded bg-emerald-500/10 px-2.5 py-1 text-emerald-300"
                >
                  - {challenge.suspiciousDiff.removed}
                </motion.div>
                <motion.div
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.35 }}
                  className="mt-1 rounded bg-[#FF3B3B]/15 px-2.5 py-1 text-[#FF6B6B]"
                >
                  + {challenge.suspiciousDiff.added}
                </motion.div>
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-5">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Activity className="h-4 w-4" />
                Zone {currentTeam.zone} Activity Timeline
              </div>
              <div className="max-h-36 space-y-2 overflow-y-auto pr-1 text-xs">
                {zoneLogs.slice(0, 5).map((log) => (
                  <div
                    key={log.id}
                    className="flex items-start gap-2.5 rounded-xl border border-[#243047]/80 bg-[#0B0F1A]/80 px-3 py-2"
                  >
                    <span className="font-mono text-[11px] text-[#00E5FF]">{log.timestamp}</span>
                    <span className="text-[#94A3B8]">{log.message}</span>
                  </div>
                ))}
              </div>
            </HudPanel>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-between gap-4">
            <TacticalButton variant="ghost" size="md" onClick={() => navigate('/gameplay')}>
              <ArrowLeft className="h-4 w-4" />
              Back to Coding IDE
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
