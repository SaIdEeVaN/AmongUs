import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ShieldCheck, CheckCircle2, ArrowRight, Terminal } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';

export const CrewmateRevealPage: React.FC = () => {
  const navigate = useNavigate();
  const { currentTeam, currentRound } = useGame();
  const { playSfx } = useSound();
  const reduceMotion = useReducedMotion();
  const [introDone, setIntroDone] = useState(Boolean(reduceMotion));

  useEffect(() => {
    if (reduceMotion) {
      setIntroDone(true);
      return;
    }
    const timer = window.setTimeout(() => {
      setIntroDone(true);
      playSfx('roleCrewmate');
    }, 750);
    return () => window.clearTimeout(timer);
  }, [reduceMotion]);

  const objectives = [
    'Inspect the shared zone codebase and resolve syntax, boundary, and logic defects.',
    'Run automated tests to verify patches before each 22-minute coding timer expires.',
    'Analyze evidence-backed clues and vote out Impostors: the leader goes with a third of the valid votes.',
  ];

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      {/* Full-screen original Crewmate artwork at full clarity */}
      <SpaceshipBridgeBackground variant="crewmate" scene="crewmate" scrim="none" />

      {/* Subtle cyan environmental light & edge vignettes keeping central character huge and clear */}
      <div className="pointer-events-none fixed inset-x-0 top-0 z-[1] h-52 bg-gradient-to-b from-[#060A14]/85 via-[#060A14]/35 to-transparent" />
      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[1] h-64 bg-gradient-to-t from-[#060A14]/92 via-[#060A14]/45 to-transparent" />
      <motion.div
        animate={reduceMotion ? undefined : { opacity: [0.2, 0.36, 0.2] }}
        transition={{ duration: 4, repeat: Infinity, ease: 'easeInOut' }}
        className="pointer-events-none fixed left-1/2 top-1/3 z-[1] h-[420px] w-[420px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#00E5FF] blur-[150px]"
      />

      <Navbar />

      {/* Dark "Shhh..." Role Intro Curtain */}
      <AnimatePresence>
        {!introDone && (
          <motion.div
            initial={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.35 }}
            onClick={() => setIntroDone(true)}
            className="fixed inset-0 z-50 flex cursor-pointer flex-col items-center justify-center bg-[#04070E]"
          >
            <motion.div
              initial={{ scale: 0.85, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="text-center"
            >
              <div className="font-display text-5xl tracking-widest text-[#E2E8F0] sm:text-7xl">
                Shhh...
              </div>
              <p className="font-heading mt-3 text-xs uppercase tracking-[0.28em] text-[#00E5FF]">
                Decrypting Squad Role · Click to Skip
              </p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <main className="relative z-10 mx-auto flex w-full max-w-6xl flex-1 flex-col justify-between px-4 py-6 sm:px-6 sm:py-8">
        {/* Top Dramatic Role Header */}
        <motion.div
          initial={{ opacity: 0, y: -18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="text-center"
        >
          <span className="font-heading inline-block rounded-full border border-[#00E5FF]/55 bg-[#070B14]/80 px-4 py-1 text-[11px] font-bold uppercase tracking-[0.26em] text-[#E2E8F0] backdrop-blur-xs">
            Screen 05 · Role Assignment · {currentTeam.id} ({currentTeam.name})
          </span>

          <h2
            className="font-heading mt-3 text-lg font-bold uppercase tracking-[0.24em] text-[#E2E8F0] sm:text-2xl"
            style={{ textShadow: '0 3px 16px rgba(0,0,0,0.95)' }}
          >
            Your Role Is
          </h2>

          <motion.h1
            initial={{ opacity: 0, scale: 0.82 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.12, type: 'spring', stiffness: 120 }}
            className="font-display game-title-stroke mt-1 text-5xl uppercase tracking-[0.14em] text-[#00E5FF] sm:text-7xl"
            style={{
              textShadow: '0 0 36px rgba(0,229,255,0.75), 0 8px 24px rgba(0,0,0,0.95)',
            }}
          >
            CREWMATE
          </motion.h1>
        </motion.div>

        {/* Wide Open Center Stage so full-screen Crewmate artwork dominates */}
        <div className="min-h-[240px] flex-1 sm:min-h-[320px]" />

        {/* Bottom Compact Horizontal Objectives & Premium CTA */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25, duration: 0.55 }}
          className="mx-auto w-full max-w-4xl"
        >
          <HudPanel tone="cyan" className="p-5 sm:p-6">
            <div className="grid grid-cols-1 items-center gap-5 md:grid-cols-12">
              <div className="md:col-span-8">
                <div className="mb-2 flex flex-wrap items-center gap-2.5">
                  <span className="font-heading flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-[#00E5FF]">
                    <ShieldCheck className="h-4 w-4" />
                    Crewmate Mission Objectives · Round {currentRound}
                  </span>
                  <span className="rounded bg-[#0B0F1A] px-2 py-0.5 font-mono text-[11px] text-[#94A3B8]">
                    Zone {currentTeam.zone}
                  </span>
                </div>
                <ul className="space-y-1.5">
                  {objectives.map((obj, idx) => (
                    <motion.li
                      key={obj}
                      initial={{ opacity: 0, x: -12 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.35 + idx * 0.1 }}
                      className="flex items-start gap-2 text-xs font-medium text-[#E2E8F0]"
                    >
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                      <span>{obj}</span>
                    </motion.li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-col items-stretch justify-center gap-2 md:col-span-4">
                <TacticalButton
                  variant="accent"
                  size="lg"
                  className="w-full"
                  onClick={() => navigate('/gameplay')}
                >
                  <Terminal className="h-4 w-4" />
                  Continue to Mission
                  <ArrowRight className="h-4 w-4" />
                </TacticalButton>
              </div>
            </div>
          </HudPanel>
        </motion.div>
      </main>
    </div>
  );
};
