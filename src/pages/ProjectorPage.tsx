import React, { useEffect, useState } from 'react';
import { AlertTriangle, Trophy, Zap } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { ConfettiOverlay } from '@/components/game/ConfettiOverlay';
import { formatMmSs, noteServerTime, roundTime, useLive, useNow } from '@/services/liveClient';
import { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => SUIT_CYCLE[(Number(id.replace(/\D+/g, '')) || 0) % SUIT_CYCLE.length];

interface ProjectorData {
  now: number;
  demo?: boolean;
  finale?: boolean;
  event: {
    status: string;
    round: number;
    title: string;
    phase: string;
    paused: boolean;
    started_at: number | null;
    paused_at: number | null;
    paused_total: number;
    scale: number;
    round_seconds: number;
    hard_stop: number;
    discussion_at: number;
    voting_at: number;
    voting_lock: number;
    windows: number[];
    notice?: string | null;
  };
  chaos?: { card: string; text: string } | null;
  reactor: { zone: number; ends_rt: number; count: number }[];
  teams: number;
  ejected: number;
  roster: Record<string, { id: string; name: string; status: string }[]>;
}

/**
 * Live 1920x1080 auto-scaled venue projector stage (public endpoint, zero secret roles before finale).
 */
export const ProjectorPage: React.FC = () => {
  const { data, error } = useLive<ProjectorData>('/api/projector', {
    kind: 'public',
    interval: 1500,
  });
  const now = useNow(200);
  const [scale, setScale] = useState(1);

  useEffect(() => {
    const fit = () => setScale(Math.min(window.innerWidth / 1920, window.innerHeight / 1080));
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, []);

  useEffect(() => {
    if (data?.now) noteServerTime(data.now);
  }, [data?.now]);

  if (!data) {
    return (
      <div className="relative flex h-screen w-screen items-center justify-center overflow-hidden bg-[#0B0F1A] text-white">
        <SpaceshipBridgeBackground variant="default" scene="bridge" scrim="medium" />
        <p className="font-display relative z-10 text-4xl tracking-wider">
          {error ? error.message : 'Connecting to Ship Projector...'}
        </p>
      </div>
    );
  }

  const ev = data.event;
  const rt = roundTime(ev as never, now);
  const phase = ev.status === 'running' ? ev.phase : ev.status;
  const alarm = data.reactor.length > 0;
  const zones = Object.entries(data.roster || {});
  const nextMilestone =
    ev.status === 'running'
      ? [
          ['hard_stop', ev.hard_stop, 'Hands Off In'],
          ['discussion_at', ev.discussion_at, 'Discussion In'],
          ['voting_at', ev.voting_at, 'Voting Opens In'],
          ['voting_lock', ev.voting_lock, 'Votes Lock In'],
          ['round_seconds', ev.round_seconds, 'Round Ends In'],
        ].find(([, t]) => (t as number) > rt)
      : null;

  const clockLabel =
    ev.status !== 'running'
      ? ev.status === 'finished'
        ? 'Event Complete'
        : 'Waiting For Next Round'
      : phase === 'live'
        ? 'Round Elapsed'
        : (nextMilestone?.[2] as string) || 'Round Ends In';

  const clockValue =
    ev.status !== 'running'
      ? '--:--'
      : phase === 'live'
        ? formatMmSs(rt)
        : formatMmSs(Math.max(0, ((nextMilestone?.[1] as number) || 0) - rt));

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-[#070B14]">
      <SpaceshipBridgeBackground
        variant={data.finale ? 'victory' : alarm ? 'meeting' : 'default'}
        scene={data.finale ? 'podium' : alarm ? 'meeting' : 'bridge'}
        scrim="medium"
      />
      {data.finale && <ConfettiOverlay />}

      <div
        className="relative z-10 box-border flex flex-col gap-7 overflow-hidden px-16 py-10 text-white"
        style={{ width: 1920, height: 1080, transform: `scale(${scale})`, transformOrigin: 'top left' }}
      >
        <header className="flex items-center justify-between">
          <div>
            <h1 className="font-display game-title-stroke text-[64px] uppercase leading-none tracking-wider">
              {ev.round ? `Round ${ev.round}: ${ev.title}` : 'Among Us Live'}
            </h1>
            <p className="font-heading mt-2 text-2xl font-bold uppercase tracking-[0.22em] text-[#22D3EE]">
              Code. Confuse. Detect. Dominate.{data.demo ? ' · Showcase' : ''}
            </p>
          </div>
          <span className="font-heading rounded-full border-4 border-[#070A12] bg-[#22D3EE] px-9 py-3 text-3xl font-black uppercase tracking-wider text-[#061826]">
            {phase}
            {ev.paused ? ' · PAUSED' : ''}
          </span>
        </header>

        {ev.notice && (
          <div className="rounded-2xl border-2 border-amber-400 bg-[#2B1F06]/90 px-8 py-4 font-heading text-3xl font-bold text-amber-200">
            {ev.notice}
          </div>
        )}

        {alarm && (
          <div className="flex items-center justify-between rounded-2xl border-4 border-[#FF3B3B] bg-[#3B0A12]/95 px-10 py-5">
            <div className="flex items-center gap-6">
              <AlertTriangle className="h-16 w-16 animate-pulse text-[#FF6B6B]" />
              <span className="font-display text-5xl uppercase tracking-wider text-[#FF8A8A]">
                Reactor Meltdown · Zones {data.reactor.map((r) => r.zone).join(' · ')}
              </span>
            </div>
            <span className="font-mono text-7xl font-black text-[#FF5C5C]">
              {formatMmSs(Math.max(0, Math.min(...data.reactor.map((r) => r.ends_rt)) - rt))}
            </span>
          </div>
        )}

        <div className="flex min-h-0 flex-1 gap-10">
          <section className="flex w-[760px] shrink-0 flex-col justify-center gap-6">
            <div className="rounded-3xl border-2 border-[#22D3EE]/45 bg-[#070B14]/88 px-12 py-8">
              <div className="font-heading text-2xl font-bold uppercase tracking-[0.22em] text-[#94A3B8]">
                {clockLabel}
              </div>
              <div className="font-mono text-[190px] font-black leading-none tracking-tight text-[#A5F3FC]">
                {clockValue}
              </div>
            </div>

            {data.chaos && (
              <div className="flex items-center gap-5 rounded-2xl border-2 border-amber-400 bg-[#2B1F06]/90 px-8 py-5">
                <Zap className="h-10 w-10 text-amber-300" />
                <span className="font-heading text-2xl font-bold text-amber-100">{data.chaos.text}</span>
              </div>
            )}

            {data.finale && (
              <div className="flex items-center gap-4 rounded-2xl border-2 border-[#FACC15] bg-[#2B2006]/90 px-8 py-5 text-[#FACC15]">
                <Trophy className="h-12 w-12" />
                <span className="font-display text-4xl uppercase tracking-wider">Finale Sequence Live</span>
              </div>
            )}
          </section>

          <section className="flex min-w-0 flex-1 flex-col gap-4 rounded-3xl border-2 border-[#324261] bg-[#070B14]/84 p-8">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-4xl uppercase tracking-wider text-white">Active Fleet</h2>
              <span className="font-heading text-2xl font-bold text-[#22D3EE]">
                {data.teams} Teams · {data.ejected} Ghosts
              </span>
            </div>
            <div
              className="grid min-h-0 flex-1 gap-4"
              style={{ gridTemplateColumns: `repeat(${Math.max(1, zones.length)}, minmax(0, 1fr))` }}
            >
              {zones.map(([z, list]) => (
                <div key={z} className="space-y-2 rounded-2xl border border-[#243047] bg-[#0B0F1A]/80 p-4">
                  <div className="font-heading text-2xl font-bold text-[#FF6B6B]">Zone {z}</div>
                  {list.map((t) => (
                    <div
                      key={t.id}
                      className={`flex items-center gap-2 text-lg font-bold ${
                        t.status === 'active' ? 'text-white' : 'text-[#64748B] line-through'
                      }`}
                    >
                      <CrewmateSprite variant={suitForId(t.id)} pose="idle" className="h-7 w-6 shrink-0" />
                      <span className="font-mono text-[#22D3EE]">{t.id}</span>
                      <span className="truncate">{t.name}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </section>
        </div>

        {error && (
          <div className="text-center font-heading text-2xl font-bold text-amber-300">
            Connection interrupted — displaying last received state.
          </div>
        )}
      </div>
    </div>
  );
};
