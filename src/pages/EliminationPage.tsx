import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { Ban, ShieldCheck, ArrowRight, Trophy } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { StarfieldLayer } from '@/components/game/StarfieldLayer';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { mmss } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

const REASON: Record<string, string> = {
  ejected: 'Held the highest vote total and met the one-third valid vote floor.',
  tie: 'Vote tied for first place: nobody was ejected.',
  floor: 'Highest vote holder held under one-third of valid votes: nobody ejected.',
  skip: 'Skip received the winning plurality: nobody ejected.',
  no_votes: 'No ballots were cast this round.',
};

export const EliminationPage: React.FC = () => {
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();
  const reduceMotion = useReducedMotion();

  const r = state?.resolution;
  const ev = state?.event;
  const out = r?.ejected;

  useEffect(() => {
    if (r) playSfx(out ? 'elimination' : 'ok');
  }, [r?.status, out?.id, playSfx]);

  if (!state || !ev) return null;

  const isMe = Boolean(out && out.id === state.team.id);

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground
        variant={out ? 'impostor' : 'crewmate'}
        scene="elimination"
        scrim="light"
      />
      <StarfieldLayer />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-between px-4 py-10 text-center sm:px-6">
        <div>
          <span className="font-heading inline-block rounded-full border border-[#324261] bg-[#0B0F1A]/80 px-4 py-1 text-xs font-bold uppercase tracking-[0.26em] text-[#94A3B8]">
            Screen 11 · Round {ev.round || '—'} Vote Result · Zone {state.team.zone ?? '—'}
          </span>

          <h1
            className={`font-display game-title-stroke mt-3 text-4xl uppercase tracking-wider sm:text-6xl ${
              out ? 'text-[#FF6B6B]' : 'text-[#00E5FF]'
            }`}
          >
            {!r
              ? 'No Tally Yet'
              : out
                ? isMe
                  ? 'You Were Ejected'
                  : `${out.name} Was Ejected`
                : 'No Team Ejected'}
          </h1>
        </div>

        <div className="relative flex min-h-[160px] flex-1 items-center justify-center overflow-hidden sm:min-h-[200px]">
          {out ? (
            <motion.div
              initial={reduceMotion ? false : { x: -120, y: 20, rotate: -20, opacity: 0.4 }}
              animate={
                reduceMotion
                  ? { opacity: 1 }
                  : { x: [-90, 50, 110], y: [10, -14, 8], rotate: [-10, 140, 260], opacity: [0.5, 1, 0.9] }
              }
              transition={{ duration: 6, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
            >
              <CrewmateSprite variant={teamSuitColor(out.id)} pose="floating" className="h-32 w-28" />
            </motion.div>
          ) : (
            <div className="flex h-28 w-28 items-center justify-center rounded-full border-2 border-[#00E5FF] bg-[#0B0F1A]/80 shadow-[0_0_32px_rgba(0,229,255,0.4)]">
              <ShieldCheck className="h-14 w-14 text-[#00E5FF]" />
            </div>
          )}
        </div>

        <HudPanel tone={out ? 'red' : 'cyan'} className="mx-auto w-full max-w-2xl p-6 sm:p-7">
          {!r ? (
            <>
              <p className="text-sm font-semibold text-[#94A3B8]">
                The server tallies all zone ballots automatically when voting locks{' '}
                {ev.status === 'running' ? `in ${mmss((ev.voting_lock || 1740) - rt)}` : ''}.
              </p>
              <Link to="/voting" className="mt-5 inline-block">
                <TacticalButton variant="primary" size="md">
                  Return to Ballot
                </TacticalButton>
              </Link>
            </>
          ) : (
            <>
              {out && (
                <>
                  <div className="flex flex-wrap items-center justify-center gap-2">
                    <Ban className="h-6 w-6 text-[#FF3B3B]" />
                    <span className="font-heading text-xl font-bold text-white">
                      {out.id} — {out.name}
                    </span>
                  </div>
                  <div className="mt-4 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] py-3.5 ring-1 ring-inset ring-[#243047]">
                    <div className="text-[11px] font-bold uppercase tracking-widest text-[#94A3B8]">
                      Verified Role Reveal
                    </div>
                    <div
                      className={`font-display mt-1 text-3xl uppercase tracking-wider ${
                        out.role === 'impostor'
                          ? 'text-[#FF3B3B]'
                          : out.role === 'detective'
                            ? 'text-violet-300'
                            : 'text-[#00E5FF]'
                      }`}
                    >
                      {out.role === 'impostor'
                        ? 'They Were an Impostor!'
                        : out.role === 'detective'
                          ? 'They Were the Detective!'
                          : 'They Were a Crewmate.'}
                    </div>
                  </div>
                </>
              )}

              <p className="mt-4 text-xs text-[#94A3B8]">
                {REASON[r.reason] || ''} ({r.valid} valid votes, {r.skips} skips)
              </p>

              {r.status === 'pending' && (
                <div
                  role="status"
                  className="mt-3 rounded-lg border border-amber-500/50 bg-[#3A2C08]/85 px-3 py-2 text-xs font-bold text-amber-200"
                >
                  Awaiting zone moderator confirmation of the ejection.
                </div>
              )}

              {r.counts && r.counts.length > 0 && (
                <div className="mt-4 flex flex-wrap justify-center gap-2" aria-label="Vote tally">
                  {r.counts.map((c) => (
                    <StatusBadge
                      key={c.id}
                      label={`${c.id} ${c.name} · ${c.votes}`}
                      tone={out && c.id === out.id ? 'danger' : 'cyan'}
                    />
                  ))}
                </div>
              )}

              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <Link to="/voting">
                  <TacticalButton variant="ghost" size="md">
                    Back to Voting
                  </TacticalButton>
                </Link>
                <Link to={ev.status === 'finished' ? '/leaderboard' : '/gameplay'}>
                  <TacticalButton variant="primary" size="md">
                    {ev.status === 'finished' ? (
                      <>
                        <Trophy className="h-4 w-4" />
                        Final Leaderboard
                      </>
                    ) : (
                      <>
                        Back to Mission
                        <ArrowRight className="h-4 w-4" />
                      </>
                    )}
                  </TacticalButton>
                </Link>
              </div>
            </>
          )}
        </HudPanel>
      </main>
    </div>
  );
};
