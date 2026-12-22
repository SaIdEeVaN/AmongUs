import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { Ban, ShieldCheck, ArrowRight, Trophy, Eye } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { StarfieldLayer } from '@/components/game/StarfieldLayer';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';

export const EliminationPage: React.FC = () => {
  const navigate = useNavigate();
  const { lastElimination, teams, currentRound, isAdmin, isSpectator, advanceToNextRound } = useGame();
  const { playSfx } = useSound();
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    playSfx('elimination');
  }, []);

  const runsEvent = DEMO_MODE || isAdmin;
  const wasEliminated = Boolean(lastElimination.eliminatedTeamId);
  const zone = lastElimination.zone;
  const remainingTeams = teams.filter((t) => t.zone === zone && !t.eliminated);
  const remainingImpostors = remainingTeams.filter((t) => t.role === 'impostor').length;
  const eliminatedTeamObj = teams.find((t) => t.id === lastElimination.eliminatedTeamId);

  const handleNextStep = () => {
    if (!runsEvent) {
      navigate(currentRound >= 5 ? '/leaderboard' : '/gameplay');
      return;
    }
    if (currentRound >= 5) {
      advanceToNextRound();
      navigate('/leaderboard');
      return;
    }
    advanceToNextRound();
    navigate('/gameplay');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground
        variant={wasEliminated ? 'impostor' : 'crewmate'}
        scene="elimination"
        scrim="light"
      />
      <StarfieldLayer />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-between px-4 py-8 text-center sm:px-6 sm:py-10">
        <motion.div
          initial={{ opacity: 0, y: -12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="w-full"
        >
          <span className="font-heading inline-block rounded-full border border-[#324261] bg-[#0B0F1A]/80 px-4 py-1 text-xs font-bold uppercase tracking-[0.26em] text-[#94A3B8]">
            Screen 11 · Round {lastElimination.round} Vote Result · Zone {zone}
          </span>

          <h1
            className={`font-display game-title-stroke mt-3 text-4xl uppercase tracking-wider sm:text-6xl ${
              wasEliminated ? 'text-[#E2E8F0]' : 'text-[#00E5FF]'
            }`}
            style={{ textShadow: '0 4px 20px rgba(0,0,0,0.92)' }}
          >
            {wasEliminated ? 'Team Eliminated' : 'No Team Eliminated'}
          </h1>
        </motion.div>

        {/* Space Ejection Float Animation (Uses actual dynamically eliminated team!) */}
        <div className="relative flex min-h-[170px] flex-1 items-center justify-center overflow-hidden sm:min-h-[210px]">
          {wasEliminated && eliminatedTeamObj ? (
            <motion.div
              initial={reduceMotion ? false : { x: -160, y: 20, rotate: -25, opacity: 0 }}
              animate={
                reduceMotion
                  ? { opacity: 1 }
                  : { x: [-120, 60, 140], y: [10, -18, 6], rotate: [-15, 160, 290], opacity: [0.3, 1, 0.9] }
              }
              transition={{ duration: 6, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
            >
              <CrewmateSprite
                variant={eliminatedTeamObj.suitColor}
                pose="floating"
                className="h-32 w-28 sm:h-36 sm:w-32"
              />
            </motion.div>
          ) : (
            <motion.div
              initial={{ scale: 0.85, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="flex h-28 w-28 items-center justify-center rounded-full border-2 border-[#00E5FF] bg-[#0B0F1A]/75 shadow-[0_0_32px_rgba(0,229,255,0.4)]"
            >
              <ShieldCheck className="h-14 w-14 text-[#00E5FF]" />
            </motion.div>
          )}
        </div>

        {/* Dynamic Verdict Card */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2, duration: 0.55 }}
          className="w-full"
        >
          <HudPanel tone={wasEliminated ? 'red' : 'cyan'} className="mx-auto max-w-2xl p-6 sm:p-7">
            {wasEliminated ? (
              <>
                <div className="flex flex-wrap items-center justify-center gap-3">
                  <Ban className="h-6 w-6 text-[#FF3B3B]" />
                  <span className="font-heading text-xl font-bold text-[#E2E8F0] sm:text-2xl">
                    {lastElimination.eliminatedTeamId} — {lastElimination.eliminatedTeamName}
                  </span>
                </div>
                <p className="mt-1 text-sm text-[#94A3B8]">was ejected from Zone {zone}.</p>

                <div className="mt-4 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] py-3.5 ring-1 ring-inset ring-[#243047]">
                  <div className="text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                    Verified Role Reveal
                  </div>
                  <div
                    className={`font-display mt-1 text-3xl uppercase tracking-wider ${
                      lastElimination.revealedRole === 'impostor'
                        ? 'text-[#FF3B3B]'
                        : 'text-[#00E5FF]'
                    }`}
                  >
                    {lastElimination.revealedRole === 'impostor'
                      ? 'They were an Impostor!'
                      : 'They were NOT an Impostor.'}
                  </div>
                </div>
              </>
            ) : (
              <div>
                <h2 className="font-display text-2xl uppercase tracking-wider text-[#E2E8F0]">
                  No One Was Ejected
                </h2>
              </div>
            )}

            <p className="mt-4 text-xs text-[#94A3B8]">{lastElimination.reason}</p>

            <div className="mt-5 grid grid-cols-3 gap-3 border-t border-[#243047] pt-4 text-center">
              <div>
                <div className="font-heading text-lg font-bold text-[#00E5FF]">
                  {remainingTeams.length}
                </div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">
                  Active Teams
                </div>
              </div>
              <div>
                <div className="font-heading text-lg font-bold text-[#FF3B3B]">
                  {remainingImpostors}
                </div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">
                  Impostors Left
                </div>
              </div>
              <div>
                <div className="font-heading text-lg font-bold text-[#E2E8F0]">
                  {lastElimination.totalVotesCast}/{lastElimination.totalActiveVoters}
                </div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">
                  Valid Ballots
                </div>
              </div>
            </div>

            {isSpectator && (
              <div className="mt-4 flex items-center justify-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 px-3 py-2 text-xs font-semibold text-amber-300">
                <Eye className="h-4 w-4" />
                Your squad is eliminated and will continue in Spectator Mode.
              </div>
            )}
          </HudPanel>

          <div className="mt-6 flex flex-wrap justify-center gap-4">
            <TacticalButton variant="primary" size="lg" onClick={handleNextStep}>
              {currentRound >= 5 ? (
                <>
                  <Trophy className="h-4 w-4" />
                  View Final Standings & Winners
                </>
              ) : !runsEvent ? (
                <>
                  Back to the Mission
                  <ArrowRight className="h-4 w-4" />
                </>
              ) : (
                <>
                  Restore Snapshot & Start Round {currentRound + 1}
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </TacticalButton>
          </div>
        </motion.div>
      </main>
    </div>
  );
};
