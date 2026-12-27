import React, { useEffect } from 'react';
import { AlertTriangle, Megaphone, Timer } from 'lucide-react';
import { HudPanel } from '@/components/ui/HudPanel';
import { mmss } from '@/services/liveApi';
import { LiveTeamState } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';

interface LiveAlertsBannerProps {
  state: LiveTeamState;
  rt: number;
}

export const LiveAlertsBanner: React.FC<LiveAlertsBannerProps> = ({ state, rt }) => {
  const { playSfx } = useSound();
  const mineMeltdown = state.reactor?.some((r) => r.zone === state.team.zone);

  useEffect(() => {
    if (mineMeltdown) playSfx('alarm');
  }, [mineMeltdown]);

  if (!state.event.notice && !state.reactor?.length && !state.huddle) return null;

  return (
    <div className="relative z-10 mx-auto flex w-full max-w-7xl flex-col gap-3 px-4 pt-4 sm:px-6 lg:px-8">
      {state.event.notice && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-xl border-2 border-[#FACC15]/60 bg-[#3A2F0C]/90 px-4 py-2.5 text-sm font-bold text-[#FFE074]"
        >
          <Megaphone className="h-4 w-4 shrink-0 text-[#FACC15]" />
          <span>{state.event.notice}</span>
        </div>
      )}

      {state.reactor?.map((r) => {
        const mine = r.zone === state.team.zone;
        return (
          <React.Fragment key={r.zone}>
            {mine && <div className="red-flash" aria-hidden="true" />}
            <HudPanel tone="red" className="alarm flex flex-wrap items-center justify-between gap-4 px-5 py-3.5">
              <div className="flex items-center gap-3">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#FF3B3B]/70 bg-[#FF3B3B]/15 text-[#FF3B3B]">
                  <AlertTriangle className="h-6 w-6" />
                </span>
                <div>
                  <div className="font-display text-2xl tracking-wider text-white">
                    REACTOR MELTDOWN — ZONE {r.zone} {mine ? '(YOUR ZONE)' : ''}
                  </div>
                  <p className="text-xs font-semibold text-[#F6D0D4]">
                    {mine ? (
                      <>
                        One new hidden test must pass. Run <code className="font-mono text-[#00E5FF]">ship reactor</code> or check your fix in Gameplay. First three fixers earn +10 pts.
                      </>
                    ) : (
                      'Another zone is fighting a reactor meltdown. Stay focused on your own workspace.'
                    )}
                  </p>
                </div>
              </div>
              <div className="rounded-xl border border-[#FF3B3B]/60 bg-[#0B0F1A] px-4 py-1.5 font-mono text-2xl font-extrabold text-[#FF3B3B]">
                {mmss(r.ends_rt - rt)}
              </div>
            </HudPanel>
          </React.Fragment>
        );
      })}

      {state.huddle && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border-2 border-[#FACC15]/70 bg-[#3A2F0C]/90 px-4 py-3 text-sm font-bold text-[#FFE074]"
        >
          <span className="flex items-center gap-2">
            <Timer className="h-4 w-4 text-[#FACC15]" />
            Emergency huddle called in your zone — the round clock keeps running.
          </span>
          <span className="font-mono text-base font-extrabold">{mmss(state.huddle.until_rt - rt)} left</span>
        </div>
      )}
    </div>
  );
};
