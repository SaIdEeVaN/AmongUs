import React from 'react';
import { Link } from 'react-router-dom';
import {
  FileSearch,
  GitPullRequest,
  AlertTriangle,
  MessageSquareDashed,
  Users,
  Activity,
  ChevronRight,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { formatTimeMMSS } from '../../utils/formatters';

export function ModeratorOverview() {
  const { moderatorSession } = useAuth();
  const { roundState, clues, wildcards, conflicts, whispers, voteTallies, activityLog, teams } = useEvent();

  const zoneId = moderatorSession?.zoneId;
  const zoneTeams = teams.filter((t) => t.zoneId === zoneId);
  const pendingClues = clues.filter((c) => c.zoneId === zoneId && c.status === 'pending').length;
  const pendingWildcards = wildcards.filter((w) => w.zoneId === zoneId && w.status === 'pending').length;
  const pendingConflicts = conflicts.filter((cf) => cf.zoneId === zoneId && cf.manualStatus === 'pending').length;
  const pendingWhispers = whispers.filter((wh) => wh.zoneId === zoneId && wh.status === 'pending').length;
  const tally = voteTallies[zoneId];
  const zoneActivity = activityLog.filter(
    (entry) => entry.zone === moderatorSession?.zoneName || entry.zone === 'GLOBAL'
  ).slice(0, 6);

  const cards = [
    { label: 'Pending Clues', value: pendingClues, to: '/control/moderator/clues', icon: FileSearch, variant: pendingClues > 0 ? 'warning' : 'success' },
    { label: 'Wildcard Reviews', value: pendingWildcards, to: '/control/moderator/wildcards', icon: GitPullRequest, variant: pendingWildcards > 0 ? 'cyan' : 'success' },
    { label: 'Patch Conflicts', value: pendingConflicts, to: '/control/moderator/conflicts', icon: AlertTriangle, variant: pendingConflicts > 0 ? 'danger' : 'success' },
    { label: 'Ghost Whispers', value: pendingWhispers, to: '/control/moderator/whispers', icon: MessageSquareDashed, variant: pendingWhispers > 0 ? 'gold' : 'success' },
  ];

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneCode} • ${moderatorSession?.deck}`}
        title={`${moderatorSession?.zoneName} Overview`}
        subtitle={`Round ${roundState.number}: ${roundState.title} — All operational queues are strictly filtered to your assigned zone.`}
        actions={
          <StatusBadge variant={roundState.status === 'frozen' ? 'danger' : 'cyan'} pulse>
            Clock: {formatTimeMMSS(roundState.secondsLeft)}
          </StatusBadge>
        }
      />

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {cards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <Link key={card.label} to={card.to} className="group">
              <HudPanel
                delay={idx * 0.05}
                variant={card.variant === 'danger' ? 'danger' : 'default'}
                className="p-4 h-full transition-all group-hover:border-[#00D9F5] group-hover:-translate-y-0.5"
              >
                <div className="flex items-start justify-between mb-3">
                  <div className="p-2 rounded-sm border border-white/10 bg-white/[0.04] text-[#00D9F5]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <StatusBadge variant={card.variant}>{card.value > 0 ? 'Action' : 'Clear'}</StatusBadge>
                </div>
                <p className="font-mono-hud text-3xl font-bold text-white leading-none">{card.value}</p>
                <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
                  <span className="font-hud uppercase tracking-wider">{card.label}</span>
                  <ChevronRight className="h-3.5 w-3.5 text-[#00D9F5] group-hover:translate-x-0.5 transition-transform" />
                </div>
              </HudPanel>
            </Link>
          );
        })}
      </div>

      {/* Round / Meeting Status + Teams */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        <HudPanel className="p-5 lg:col-span-1">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2">
              <Users className="h-4 w-4 text-[#00D9F5]" /> Meeting Status
            </h2>
            <StatusBadge variant={tally?.ejectionConfirmed ? 'danger' : 'cyan'}>
              {tally?.ejectionConfirmed ? 'Concluded' : 'Standby'}
            </StatusBadge>
          </div>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-2 border-b border-white/10">
              <span className="text-slate-400">Current Round</span>
              <span className="font-mono-hud text-white font-semibold">Round {roundState.number}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-white/10">
              <span className="text-slate-400">Current Phase</span>
              <span className="font-hud text-[#00D9F5] font-semibold">{roundState.phase}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-white/10">
              <span className="text-slate-400">Floor Check</span>
              <span className={tally?.floorCheckComplete ? 'text-emerald-300 font-semibold' : 'text-amber-300 font-semibold'}>
                {tally?.floorCheckComplete ? 'Verified' : 'Pending'}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-slate-400">Teams in Zone</span>
              <span className="font-mono-hud text-white font-semibold">{zoneTeams.length}</span>
            </div>
          </div>
          <Link
            to="/control/moderator/meeting"
            className="mt-4 block text-center font-hud text-xs uppercase tracking-wider rounded-sm border border-[#00D9F5]/45 bg-[#00D9F5]/10 py-2 text-[#00D9F5] hover:bg-[#00D9F5]/20 transition-colors"
          >
            Open Meeting & Voting Console
          </Link>
        </HudPanel>

        <HudPanel className="p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white">
              Assigned Zone Teams
            </h2>
            <span className="font-mono-hud text-[11px] text-slate-400">Roles masked in moderator view</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 font-hud uppercase tracking-wider text-slate-400">
                  <th className="pb-2.5 pr-3">Team</th>
                  <th className="pb-2.5 pr-3">Callsign</th>
                  <th className="pb-2.5 pr-3">Tasks</th>
                  <th className="pb-2.5 pr-3">Score</th>
                  <th className="pb-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {zoneTeams.map((t) => (
                  <tr key={t.id} className="hover:bg-white/[0.02]">
                    <td className="py-2.5 pr-3 font-medium text-white">{t.name}</td>
                    <td className="py-2.5 pr-3 font-mono-hud text-slate-400">{t.callsign}</td>
                    <td className="py-2.5 pr-3 font-mono-hud text-slate-300">{t.tasksCompleted}</td>
                    <td className="py-2.5 pr-3 font-mono-hud font-semibold text-[#00D9F5]">{t.score}</td>
                    <td className="py-2.5">
                      <StatusBadge variant={t.isEjected ? 'danger' : t.isDisqualified ? 'danger' : 'success'}>
                        {t.status}
                      </StatusBadge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </HudPanel>
      </div>

      {/* Recent Zone Activity */}
      <HudPanel className="p-5">
        <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2 mb-4">
          <Activity className="h-4 w-4 text-[#00D9F5]" /> Recent Activity Feed
        </h2>
        <div className="space-y-2.5">
          {zoneActivity.map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-white/[0.08] bg-[#080D18]/70 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-3 min-w-0">
                <span className="font-mono-hud text-[11px] text-[#00D9F5] shrink-0">{item.timestamp}</span>
                <StatusBadge variant="muted">{item.action}</StatusBadge>
                <span className="text-slate-200 truncate">{item.details}</span>
              </div>
              <span className="text-[11px] text-slate-400">{item.actor}</span>
            </div>
          ))}
        </div>
      </HudPanel>
    </div>
  );
}
