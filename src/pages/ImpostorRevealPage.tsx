import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Bug, AlertTriangle, ArrowRight, Terminal } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';

export const ImpostorRevealPage: React.FC = () => {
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
      playSfx('roleImpostor');
    }, 750);
    return () => window.clearTimeout(timer);
  }, [reduceMotion]);

  const instructions = [
    'Submit reversible, organizer-approved sabotage changes via the Sabotage Console.',
    'Keep defects subtle (logic flips, boundary shifts, or output tweaks) to evade clues.',
    'Blend into zone debugging discussions and survive all 5 voting phases.',
  ];

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      {/* Full-screen original Impostor artwork at full clarity */}
      <SpaceshipBridgeBackground variant="impostor" scene="impostor" scrim="none" />

      {/* Dramatic crimson environmental light & edge vignettes keeping central character huge and clear */}
      <div className="pointer-events-none fixed inset-x-0 top-0 z-[1] h-52 bg-gradient-to-b from-[#080409]/85 via-[#080409]/35 to-transparent" />
      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[1] h-64 bg-gradient-to-t from-[#080409]/92 via-[#080409]/45 to-transparent" />
      <motion.div
        animate={reduceMotion ? undefined : { opacity: [0.22, 0.4, 0.22] }}
        transition={{ duration: 3.8, repeat: Infinity, ease: 'easeInOut' }}
        className="pointer-events-none fixed left-1/2 top-1/3 z-[1] h-[420px] w-[420px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#FF3B3B] blur-[150px]"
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
            className="fixed inset-0 z-50 flex cursor-pointer flex-col items-center justify-center bg-[#060308]"
          >
            <motion.div
              initial={{ scale: 0.85, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="text-center"
            >
              <div className="font-display text-5xl tracking-widest text-[#FF3B3B] sm:text-7xl">
                Shhh...
              </div>
              <p className="font-heading mt-3 text-xs uppercase tracking-[0.28em] text-[#FF8A8A]">
                Classified Sabotage Directive · Click to Skip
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
          <span className="font-heading inline-block rounded-full border border-[#FF3B3B]/55 bg-[#080409]/80 px-4 py-1 text-[11px] font-bold uppercase tracking-[0.26em] text-[#E2E8F0] backdrop-blur-xs">
            Screen 06 · Secret Assignment · {currentTeam.id} ({currentTeam.name})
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
            className="font-display game-title-stroke mt-1 text-5xl uppercase tracking-[0.14em] text-[#FF3B3B] sm:text-7xl"
            style={{
              textShadow: '0 0 6px rgba(0,0,0,0.95), 0 0 18px rgba(0,0,0,0.9), 0 8px 24px rgba(0,0,0,0.95)',
            }}
          >
            IMPOSTOR
          </motion.h1>
        </motion.div>

        {/* Wide Open Center Stage so full-screen Impostor artwork dominates */}
        <div className="min-h-[240px] flex-1 sm:min-h-[320px]" />

        {/* Bottom Compact Secret Protocol & Premium CTAs */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25, duration: 0.55 }}
          className="mx-auto w-full max-w-4xl"
        >
          <HudPanel tone="red" className="p-5 sm:p-6">
            <div className="grid grid-cols-1 items-center gap-5 md:grid-cols-12">
              <div className="md:col-span-7">
                <div className="mb-2 flex flex-wrap items-center gap-2.5">
                  <span className="font-heading flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-[#FF3B3B]">
                    <Bug className="h-4 w-4" />
                    Secret Sabotage Protocol · Round {currentRound}
                  </span>
                  <span className="rounded bg-[#0B0F1A] px-2 py-0.5 font-mono text-[11px] text-[#94A3B8]">
                    Zone {currentTeam.zone}
                  </span>
                </div>
                <ul className="space-y-1.5">
                  {instructions.map((item, idx) => (
                    <motion.li
                      key={item}
                      initial={{ opacity: 0, x: -12 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.35 + idx * 0.1 }}
                      className="flex items-start gap-2 text-xs font-medium text-[#E2E8F0]"
                    >
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
                      <span>{item}</span>
                    </motion.li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-col gap-2.5 md:col-span-5">
                <TacticalButton
                  variant="primary"
                  size="lg"
                  className="w-full"
                  onClick={() => navigate('/sabotage')}
                >
                  <Bug className="h-4 w-4" />
                  Continue to Sabotage
                  <ArrowRight className="h-4 w-4" />
                </TacticalButton>
                <TacticalButton
                  variant="ghost"
                  size="sm"
                  className="w-full"
                  onClick={() => navigate('/gameplay')}
                >
                  <Terminal className="h-4 w-4" />
                  Open Coding IDE
                </TacticalButton>
              </div>
            </div>
          </HudPanel>
        </motion.div>
      </main>
    </div>
  );
};
