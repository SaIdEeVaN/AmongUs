import React from 'react';
import { AlertTriangle, Radio, Zap } from 'lucide-react';
import { useLiveGame } from '@/context/LiveContext';
import { formatMmSs } from '@/services/liveClient';

/**
 * Compact shared live alert strip for Reactor Meltdown (4-min countdown), Chaos Cards,
 * Organizer notices, and 60s Emergency Huddle. Renders nothing unless the server emits an alert.
 */
export const LiveAlertsBanner: React.FC = () => {
  const { teamState, rt, isLiveTeam, wsConnected } = useLiveGame();
  if (!isLiveTeam || !teamState) return null;

  const myZone = teamState.team.zone;
  const activeReactor = teamState.reactor.find((r) => r.zone === myZone) || teamState.reactor[0];
  const notice = teamState.event.notice;
  const chaos = teamState.chaos;
  const huddle = teamState.huddle;

  if (!activeReactor && !chaos && !notice && !huddle && wsConnected) return null;

  return (
    <div className="mx-auto mb-4 w-full max-w-7xl space-y-2 px-4 sm:px-6 lg:px-8">
      {!wsConnected && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-amber-400/50 bg-[#2B1F06]/90 px-3.5 py-2 text-xs font-semibold text-[#FDE68A]"
        >
          <Radio className="h-3.5 w-3.5 animate-pulse" />
          <span>Live WebSocket reconnecting — polling server fallback active.</span>
        </div>
      )}

      {activeReactor && (
        <section
          aria-label="Reactor meltdown alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-[#FF3B3B] bg-[#3B0A12]/95 px-4 py-3 text-white shadow-[0_0_24px_rgba(255,59,59,0.45)]"
        >
          <div className="flex items-center gap-3">
            <AlertTriangle className="h-6 w-6 shrink-0 animate-pulse text-[#FF6B6B]" />
            <div>
              <div className="font-display text-lg uppercase tracking-wider text-[#FF8A8A]">
                Reactor Meltdown — Zone {activeReactor.zone}
                {activeReactor.zone === myZone ? ' (Your Zone)' : ''}
              </div>
              <p className="text-xs text-[#FECACA]">
                {activeReactor.zone === myZone
                  ? 'Fix the critical defect and run Reactor Check before countdown hits 00:00.'
                  : 'Another zone is experiencing a meltdown. Stay focused on your own code.'}
              </p>
            </div>
          </div>
          <div className="font-mono rounded-lg border border-[#FF6B6B]/60 bg-[#0B0F1A]/90 px-3 py-1 text-2xl font-extrabold text-[#FF5C5C]">
            {formatMmSs(Math.max(0, activeReactor.ends_rt - rt))}
          </div>
        </section>
      )}

      {chaos && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-400/60 bg-[#2B1F06]/90 px-4 py-2 text-xs font-semibold text-[#FDE68A]"
        >
          <span className="inline-flex items-center gap-2">
            <Zap className="h-4 w-4 text-amber-300" />
            <strong className="font-heading uppercase tracking-wider">Chaos Card:</strong>
            <span>{chaos.text}</span>
          </span>
          {chaos.ends_rt != null && rt < chaos.ends_rt && (
            <span className="font-mono text-sm font-bold text-amber-200">
              {formatMmSs(chaos.ends_rt - rt)}
            </span>
          )}
        </div>
      )}

      {huddle && rt < huddle.until_rt && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#22D3EE]/60 bg-[#082132]/90 px-4 py-2 text-xs font-semibold text-[#A5F3FC]"
        >
          <span>Emergency Buzzer Huddle active — pause keyboards and discuss with your zone.</span>
          <span className="font-mono text-sm font-bold text-[#22D3EE]">
            {formatMmSs(huddle.until_rt - rt)}
          </span>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="rounded-xl border border-[#22D3EE]/45 bg-[#0A1826]/90 px-4 py-2 text-xs font-semibold text-[#E2E8F0]"
        >
          <span className="font-heading mr-2 uppercase tracking-wider text-[#22D3EE]">Notice:</span>
          {notice}
        </div>
      )}
    </div>
  );
};
