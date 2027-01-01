import React, { useMemo, useState } from 'react';
import {
  CheckCircle2,
  RefreshCw,
  ShieldAlert,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useToast } from '@/context/ToastContext';
import { liveApi, useLive } from '@/services/liveClient';

interface SecurityEventRow {
  id: number;
  team_id: string;
  team_name: string;
  zone: number | null;
  round_no: number;
  kind: string;
  label: string;
  detail: string;
  created_at: number;
  dismissed_at: number | null;
  dismissed_by: string | null;
  team_active_total: number;
  team_total: number;
  connection_status: 'online' | 'polling' | 'offline';
}

interface SecurityTeamSummary {
  team_id: string;
  team_name: string;
  zone: number | null;
  active_count: number;
  total_count: number;
  last_event_at: number | null;
  connection_status: 'online' | 'polling' | 'offline';
}

interface SecurityOverviewResponse {
  now: number;
  event_status: string;
  round: number;
  monitoring_active: boolean;
  summary: {
    active_events: number;
    dismissed_events: number;
    total_events: number;
    flagged_teams: number;
    online_teams: number;
    registered_teams: number;
  };
  totals_by_team: SecurityTeamSummary[];
  events: SecurityEventRow[];
}

function formatStamp(unixSec: number): string {
  const d = new Date(unixSec * 1000);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

const ConnBadge: React.FC<{ status: 'online' | 'polling' | 'offline' }> = ({ status }) => {
  if (status === 'online') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/50 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-300">
        <Wifi className="h-3 w-3" />
        Online
      </span>
    );
  }
  if (status === 'polling') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/50 bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-300">
        <Wifi className="h-3 w-3" />
        Polling
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[#475569] bg-[#0B0F1A] px-2 py-0.5 text-[10px] font-bold uppercase text-[#94A3B8]">
      <WifiOff className="h-3 w-3" />
      Offline
    </span>
  );
};

export const SecurityMonitorPanel: React.FC<{ enabled: boolean }> = ({ enabled }) => {
  const { pushToast } = useToast();
  const feed = useLive<SecurityOverviewResponse>('/api/admin/security', {
    kind: 'staff',
    interval: 4000,
    safetyPoll: 10000,
    enabled,
  });
  const [filter, setFilter] = useState<'active' | 'all'>('active');
  const [busyId, setBusyId] = useState<number | null>(null);

  const dismiss = async (eventId: number, teamId: string) => {
    setBusyId(eventId);
    try {
      await liveApi(`/api/admin/security/${eventId}/dismiss`, {
        method: 'POST',
        kind: 'staff',
      });
      pushToast('VIOLATION DISMISSED', `Reviewed alert #${eventId} for ${teamId}.`, 'cyan');
      feed.reload();
    } catch (e) {
      pushToast('DISMISS FAILED', (e as Error).message, 'danger');
    } finally {
      setBusyId(null);
    }
  };

  const data = feed.data;
  const visibleEvents = useMemo(() => {
    const list = data?.events || [];
    return filter === 'active' ? list.filter((e) => !e.dismissed_at) : list;
  }, [data?.events, filter]);

  return (
    <HudPanel tone={data?.summary.active_events ? 'red' : 'default'} className="p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-[#FF4B4B]" />
          <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-white">
            Live Security Monitor
          </h2>
          <span
            className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase ${
              data?.monitoring_active === false
                ? 'border border-[#475569] bg-[#0B0F1A] text-[#94A3B8]'
                : 'border border-emerald-500/50 bg-emerald-500/15 text-emerald-300'
            }`}
          >
            {data?.monitoring_active === false ? 'Stopped (Event Ended)' : 'Monitoring Live'}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setFilter('active')}
            className={`rounded-lg border px-2.5 py-1 text-[10px] font-bold uppercase ${
              filter === 'active'
                ? 'border-[#FF4B4B] bg-[#FF3B3B]/20 text-[#FCA5A5]'
                : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8]'
            }`}
          >
            Active ({data?.summary.active_events ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setFilter('all')}
            className={`rounded-lg border px-2.5 py-1 text-[10px] font-bold uppercase ${
              filter === 'all'
                ? 'border-[#22D3EE] bg-[#22D3EE]/15 text-[#67E8F9]'
                : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8]'
            }`}
          >
            All ({data?.summary.total_events ?? 0})
          </button>
          <TacticalButton variant="ghost" size="sm" onClick={() => feed.reload()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </TacticalButton>
        </div>
      </div>

      <p className="mb-3 text-xs text-[#94A3B8]">
        Fullscreen exits, tab switches, window focus loss, and non-fullscreen reconnects pushed in real time via WebSocket. Violations are deduplicated and never trigger automatic disqualification.
      </p>

      {/* Summary KPIs */}
      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-lg border border-[#243047] bg-[#0B0F1A] px-3 py-2">
          <div className="text-[10px] font-bold uppercase text-[#94A3B8]">Active Alerts</div>
          <div className="font-mono text-xl font-bold text-[#FF6B6B]">
            {data?.summary.active_events ?? 0}
          </div>
        </div>
        <div className="rounded-lg border border-[#243047] bg-[#0B0F1A] px-3 py-2">
          <div className="text-[10px] font-bold uppercase text-[#94A3B8]">Flagged Teams</div>
          <div className="font-mono text-xl font-bold text-amber-300">
            {data?.summary.flagged_teams ?? 0}
          </div>
        </div>
        <div className="rounded-lg border border-[#243047] bg-[#0B0F1A] px-3 py-2">
          <div className="text-[10px] font-bold uppercase text-[#94A3B8]">Connected Teams</div>
          <div className="font-mono text-xl font-bold text-emerald-300">
            {data?.summary.online_teams ?? 0} / {data?.summary.registered_teams ?? 0}
          </div>
        </div>
        <div className="rounded-lg border border-[#243047] bg-[#0B0F1A] px-3 py-2">
          <div className="text-[10px] font-bold uppercase text-[#94A3B8]">Dismissed</div>
          <div className="font-mono text-xl font-bold text-[#CBD5E1]">
            {data?.summary.dismissed_events ?? 0}
          </div>
        </div>
      </div>

      {/* Team Totals Strip */}
      {data && data.totals_by_team.length > 0 && (
        <div className="mb-4 flex flex-wrap gap-2">
          {data.totals_by_team.map((t) => (
            <div
              key={t.team_id}
              className="flex items-center gap-2 rounded-lg border border-[#243047] bg-[#0B0F1A] px-2.5 py-1.5 text-[11px]"
            >
              <span className="font-mono font-bold text-[#22D3EE]">{t.team_id}</span>
              <span className="text-white">{t.team_name}</span>
              <span className="text-[#64748B]">Z{t.zone ?? '—'}</span>
              <span className="rounded bg-[#FF3B3B]/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#FCA5A5]">
                {t.active_count} active / {t.total_count} total
              </span>
              <ConnBadge status={t.connection_status} />
            </div>
          ))}
        </div>
      )}

      {/* Violations Table */}
      <div className="max-h-72 overflow-auto rounded-lg border border-[#243047]">
        <table className="w-full min-w-[780px] border-collapse text-left text-[11px]">
          <thead className="sticky top-0 bg-[#08111F] text-[10px] uppercase text-[#94A3B8]">
            <tr>
              <th className="p-2">Team</th>
              <th className="p-2">Zone</th>
              <th className="p-2">Violation Type</th>
              <th className="p-2">Server Time</th>
              <th className="p-2">Round</th>
              <th className="p-2">Team Totals</th>
              <th className="p-2">Connection</th>
              <th className="p-2 text-right">Action</th>
            </tr>
          </thead>
          <tbody>
            {visibleEvents.length === 0 ? (
              <tr>
                <td colSpan={8} className="p-5 text-center text-[#94A3B8]">
                  {feed.error
                    ? feed.error.message
                    : filter === 'active'
                      ? 'No active security violations.'
                      : 'No security events recorded yet.'}
                </td>
              </tr>
            ) : (
              visibleEvents.map((e) => {
                const isDismissed = Boolean(e.dismissed_at);
                return (
                  <tr
                    key={e.id}
                    className={`border-t border-[#243047]/70 ${
                      isDismissed ? 'bg-[#0B0F1A]/40 text-[#64748B]' : 'bg-[#1D080D]/40 text-white'
                    }`}
                  >
                    <td className="p-2">
                      <div className="font-semibold">{e.team_name}</div>
                      <div className="font-mono text-[10px] text-[#22D3EE]">{e.team_id}</div>
                    </td>
                    <td className="p-2 font-mono">{e.zone ? `Zone ${e.zone}` : '—'}</td>
                    <td className="p-2">
                      <span
                        className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                          isDismissed
                            ? 'bg-[#1E293B] text-[#94A3B8]'
                            : e.kind === 'fullscreen_exit'
                              ? 'bg-[#FF3B3B]/25 text-[#FCA5A5]'
                              : 'bg-amber-500/20 text-amber-300'
                        }`}
                      >
                        {e.label}
                      </span>
                      {e.detail && (
                        <div className="mt-0.5 max-w-[210px] truncate text-[10px] text-[#94A3B8]" title={e.detail}>
                          {e.detail}
                        </div>
                      )}
                    </td>
                    <td className="p-2 font-mono">{formatStamp(e.created_at)}</td>
                    <td className="p-2 font-mono">R{e.round_no}</td>
                    <td className="p-2 font-mono">
                      <span className="font-bold text-[#FCA5A5]">{e.team_active_total}</span>
                      <span className="text-[#64748B]"> / {e.team_total}</span>
                    </td>
                    <td className="p-2">
                      <ConnBadge status={e.connection_status} />
                    </td>
                    <td className="p-2 text-right">
                      {isDismissed ? (
                        <span className="inline-flex items-center gap-1 text-[10px] text-emerald-400">
                          <CheckCircle2 className="h-3 w-3" />
                          Dismissed
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={busyId === e.id}
                          onClick={() => void dismiss(e.id, e.team_id)}
                          className="rounded border border-[#324261] bg-[#0B0F1A] px-2.5 py-1 text-[10px] font-bold uppercase text-[#CBD5E1] hover:border-[#22D3EE] hover:text-white disabled:opacity-50"
                        >
                          {busyId === e.id ? '...' : 'Dismiss'}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </HudPanel>
  );
};
