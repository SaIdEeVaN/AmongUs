import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { ShieldCheck, ArrowRight, Trophy } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { StarfieldLayer } from '@/components/game/StarfieldLayer';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { formatMmSs } from '@/services/liveClient';
import { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => SUIT_CYCLE[(Number(id.replace(/\D+/g, '')) || 0) % SUIT_CYCLE.length];

const REASON_TEXT: Record<string, string> = {
  ejected: 'Highest votes, and at least one third of valid votes.',
  tie: 'A tie for the most votes: nobody is ejected.',
  floor: 'The leader held under one third of valid votes: nobody is ejected.',
  pending: 'Waiting for your zone moderator to confirm the ejection.',
  cancelled: 'The zone moderator cancelled the ejection.',
  skip: 'Skip won: nobody is ejected.',
  no_votes: 'Nobody cast a vote.',
};

export const EliminationPage: React.FC = () => {
  const navigate = useNavigate();
  const { teamState, rt } = useLiveGame();
  const { playSfx } = useSound();
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    playSfx('elimination');
  }, [playSfx]);

  if (!teamState) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="default" scene="elimination" scrim="light" />
        <Navbar />
        <main className="relative z-10 mx-auto flex max-w-4xl flex-1 items-center justify-center p-8 text-sm text-[#94A3B8]">
          Loading round result...
        </main>
      </div>
    );
  }

  const r = teamState.resolution;
  const ev = teamState.event;
  const out = r?.ejected;
  const pending = r?.status === 'pending';
  const reasonKey = out || r?.reason !== 'ejected' ? r?.reason || '' : pending ? 'pending' : 'cancelled';

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground
        variant={out ? 'impostor' : 'crewmate'}
        scene="elimination"
        scrim="light"
      />
      <StarfieldLayer />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col justify-between px-4 py-8 text-center sm:px-6 sm:py-10">
        <LiveAlertsBanner />

        <div>
          <span className="font-heading inline-block rounded-full border border-[#324261] bg-[#0B0F1A]/80 px-4 py-1 text-xs font-bold uppercase tracking-[0.26em] text-[#94A3B8]">
            Round {ev.round} Vote Result · Zone {teamState.team.zone ?? '—'}
          </span>
          <h1
            className={`font-display game-title-stroke mt-3 text-4xl uppercase tracking-wider sm:text-6xl ${
              out ? 'text-[#FF6B6B]' : pending ? 'text-amber-300' : 'text-[#00E5FF]'
            }`}
          >
            {!r
              ? 'No Tally Yet'
              : out
                ? out.id === teamState.team.id
                  ? 'You Were Ejected'
                  : `${out.name} Was Ejected`
                : pending
                  ? 'Awaiting Moderator'
                  : 'Nobody Was Ejected'}
          </h1>
        </div>

        <div className="my-8 flex items-center justify-center">
          {out ? (
            <motion.div
              initial={{ x: -80, rotate: -10, opacity: 0.4 }}
              animate={reduceMotion ? { opacity: 1 } : { x: [-90, 70], rotate: [-12, 160], opacity: [0.6, 1] }}
              transition={{ duration: 6, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
            >
              <CrewmateSprite variant={suitForId(out.id)} pose="floating" className="h-32 w-28 sm:h-36 sm:w-32" />
            </motion.div>
          ) : (
            <div className="flex h-28 w-28 items-center justify-center rounded-full border-2 border-[#00E5FF] bg-[#0B0F1A]/75 shadow-[0_0_32px_rgba(0,229,255,0.4)]">
              <ShieldCheck className="h-14 w-14 text-[#00E5FF]" />
            </div>
          )}
        </div>

        <HudPanel tone={out ? 'red' : 'cyan'} className="mx-auto w-full max-w-2xl p-6">
          {!r ? (
            <p className="text-sm text-[#CBD5E1]">
              The tally runs when the ballot locks
              {ev.status === 'running' ? ` in ${formatMmSs(Math.max(0, (ev.voting_lock || 1740) - rt))}` : ''}.
            </p>
          ) : (
            <div className="space-y-3">
              {out && (
                <p className="font-heading text-xl font-bold text-white">
                  {out.id} · {out.name} was{' '}
                  <span className={out.role === 'impostor' ? 'text-[#FF6B6B]' : 'text-emerald-300'}>
                    {out.role === 'impostor' ? 'an IMPOSTOR' : 'a CREWMATE'}
                  </span>
                </p>
              )}
              <p className="text-sm text-[#CBD5E1]">
                {REASON_TEXT[reasonKey] || ''} ({r.valid} valid votes, {r.skips} skips)
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-1">
                {r.counts.map((c) => (
                  <StatusBadge
                    key={c.id}
                    label={`${c.id} ${c.name}: ${c.votes}`}
                    tone={out && c.id === out.id ? 'danger' : 'cyan'}
                  />
                ))}
              </div>
            </div>
          )}

          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <TacticalButton variant="ghost" size="sm" onClick={() => navigate('/voting')}>
              Back to Ballot
            </TacticalButton>
            <TacticalButton
              variant="primary"
              size="md"
              onClick={() => navigate(ev.status === 'finished' ? '/leaderboard' : '/gameplay')}
            >
              {ev.status === 'finished' ? <Trophy className="h-4 w-4" /> : <ArrowRight className="h-4 w-4" />}
              {ev.status === 'finished' ? 'Final Leaderboard' : 'Return to Mission'}
            </TacticalButton>
          </div>
        </HudPanel>
      </main>
    </div>
  );
};
