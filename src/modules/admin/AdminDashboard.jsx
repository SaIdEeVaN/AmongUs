import React from 'react';
import { Link } from 'react-router-dom';
import { Users, MapPin, Clock, AlertTriangle, Activity, ChevronRight } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { formatTimeMMSS } from '../../utils/formatters';

export function AdminDashboard() {
  const { adminSession } = useAuth();
  const {
    zones,
    teams,
    roundState,
    clues,
    wildcards,
    conflicts,
    whispers,
    disputes,
    activityLog,
  } = useEvent();

  const totalPendingOps =
    clues.filter((c) => c.status === 'pending').length +
    wildcards.filter((w) => w.status === 'pending').length +
    conflicts.filter((cf) => cf.manualStatus === 'pending').length +
    whispers.filter((wh) => wh.status === 'pending').length +
    disputes.filter((d) => d.status !== 'resolved').length;

  return (
    <div>
      <PageHeader
        eyebrow={`Command Bridge • ${adminSession?.adminRoleLabel}`}
        title="Event Control Dashboard"
        subtitle="Global telemetry snapshot across all five zones, pending staff queues, and synchronized round clock."
        actions={
          <Link
            to="/control/admin/round-control"
            className="font-hud inline-flex items-center gap-1.5 rounded-sm border border-[#FF343E]/55 bg-[#FF343E]/15 px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-[#FF6B72] hover:bg-[#FF343E]/25 transition-colors"
          >
            Open Round Control <ChevronRight className="h-4 w-4" />
          </Link>
        }
      />

      {/* Top Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <HudPanel className="p-5">
          <div className="flex items-center justify-between text-slate-400 text-xs font-hud uppercase tracking-wider mb-2">
            <span>Total Teams</span>
            <Users className="h-4 w-4 text-[#00D9F5]" />
          </div>
          <p className="font-mono-hud text-3xl font-bold text-white">{teams.length}</p>
          <p className="text-[11px] text-slate-400 mt-1">
            {teams.filter((t) => !t.isEjected && !t.isDisqualified).length} active on floor
          </p>
        </HudPanel>

        <HudPanel className="p-5">
          <div className="flex items-center justify-between text-slate-400 text-xs font-hud uppercase tracking-wider mb-2">
            <span>Active Zones</span>
            <MapPin className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="font-mono-hud text-3xl font-bold text-white">{zones.length}</p>
          <p className="text-[11px] text-emerald-300 mt-1">All decks reporting (sample)</p>
        </HudPanel>

        <HudPanel variant={roundState.status === 'frozen' ? 'danger' : 'default'} className="p-5">
          <div className="flex items-center justify-between text-slate-400 text-xs font-hud uppercase tracking-wider mb-2">
            <span>Master Timer</span>
            <Clock className="h-4 w-4 text-[#F5C928]" />
          </div>
          <AnimatedDigits
            value={formatTimeMMSS(roundState.secondsLeft)}
            className="text-3xl font-bold text-[#00D9F5]"
          />
          <p className="text-[11px] text-slate-400 mt-1">
            Round {roundState.number} • {roundState.phase}
          </p>
        </HudPanel>

        <HudPanel variant={totalPendingOps > 0 ? 'gold' : 'default'} className="p-5">
          <div className="flex items-center justify-between text-slate-400 text-xs font-hud uppercase tracking-wider mb-2">
            <span>Pending Ops</span>
            <AlertTriangle className="h-4 w-4 text-[#F5C928]" />
          </div>
          <p className="font-mono-hud text-3xl font-bold text-[#F9DC6D]">{totalPendingOps}</p>
          <p className="text-[11px] text-slate-400 mt-1">
            {disputes.filter((d) => d.status !== 'resolved').length} open disputes globally
          </p>
        </HudPanel>
      </div>

      {/* Zone Status Cards */}
      <h2 className="font-hud text-xs font-bold uppercase tracking-[0.2em] text-slate-400 mb-3">
        Five-Zone Status Matrix
      </h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3.5 mb-6">
        {zones.map((z, idx) => {
          const zTeams = teams.filter((t) => t.zoneId === z.id);
          const zConflicts = conflicts.filter((cf) => cf.zoneId === z.id && cf.manualStatus === 'pending').length;
          const zClues = clues.filter((c) => c.zoneId === z.id && c.status === 'pending').length;
          const zWildcards = wildcards.filter((w) => w.zoneId === z.id && w.status === 'pending').length;
          return (
            <HudPanel
              key={z.id}
              delay={idx * 0.04}
              variant={zConflicts > 0 ? 'danger' : 'default'}
              className="p-4"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="font-mono-hud text-[10px] text-slate-400">{z.code}</span>
                <StatusBadge variant={zConflicts > 0 ? 'danger' : 'success'}>
                  {zConflicts > 0 ? `${zConflicts} Conflict` : 'Nominal'}
                </StatusBadge>
              </div>
              <p className="font-display-italic text-xl text-white leading-tight">{z.name}</p>
              <p className="text-[11px] text-slate-400 truncate mb-3">{z.moderatorName}</p>
              <div className="space-y-1 text-[11px] border-t border-white/10 pt-2.5 font-mono-hud">
                <div className="flex justify-between text-slate-300">
                  <span>Teams</span>
                  <span>{zTeams.length}</span>
                </div>
                <div className="flex justify-between text-slate-300">
                  <span>Clues Q</span>
                  <span className={zClues > 0 ? 'text-[#F9DC6D]' : 'text-emerald-300'}>{zClues}</span>
                </div>
                <div className="flex justify-between text-slate-300">
                  <span>Wildcards</span>
                  <span className={zWildcards > 0 ? 'text-[#5CE8FA]' : 'text-emerald-300'}>{zWildcards}</span>
                </div>
              </div>
            </HudPanel>
          );
        })}
      </div>

      {/* Recent Event Activity */}
      <HudPanel className="p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#FF6B72]" /> Recent Global Event Activity
          </h2>
          <Link
            to="/control/admin/exports"
            className="font-hud text-xs uppercase tracking-wider text-[#00D9F5] hover:underline"
          >
            Export Audit CSV →
          </Link>
        </div>
        <div className="space-y-2">
          {activityLog.slice(0, 8).map((entry) => (
            <div
              key={entry.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-white/[0.07] bg-[#080D18]/75 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="font-mono-hud text-[11px] text-[#00D9F5]">{entry.timestamp}</span>
                <StatusBadge variant="muted">{entry.zone}</StatusBadge>
                <span className="font-hud text-[11px] font-bold text-[#F9DC6D]">{entry.action}</span>
                <span className="text-slate-200 truncate">{entry.details}</span>
              </div>
              <span className="text-[11px] text-slate-400">{entry.actor}</span>
            </div>
          ))}
        </div>
      </HudPanel>
    </div>
  );
}
