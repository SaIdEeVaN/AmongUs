import React, { useState } from 'react';
import { Activity, HardDrive, RefreshCw, Database, Server, AlertCircle } from 'lucide-react';
import { eventService } from '../../services/eventService';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

export function SystemHealth() {
  const [health, setHealth] = useState(() => eventService.getSystemHealthSample());
  const [simulatedError, setSimulatedError] = useState(false);

  const handleRefresh = () => {
    setSimulatedError(false);
    setHealth({
      ...eventService.getSystemHealthSample(),
      scoringQueueLength: Math.floor(Math.random() * 7),
      standbySyncLatencyMs: 95 + Math.floor(Math.random() * 90),
      standbyLastSyncAt: `${new Date().toTimeString().slice(0, 8)} (sample)`,
    });
  };

  return (
    <div>
      <PageHeader
        eyebrow="Telemetry Diagnostics • Sample Values"
        title="System Health"
        subtitle="Clearly labeled placeholder health indicators until live backend API telemetry is connected."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <NeonButton variant="ghost" size="sm" onClick={() => setSimulatedError((v) => !v)}>
              <AlertCircle className="h-3.5 w-3.5" />
              {simulatedError ? 'Clear Error Preview' : 'Preview Error State'}
            </NeonButton>
            <NeonButton variant="cyan" size="sm" onClick={handleRefresh}>
              <RefreshCw className="h-3.5 w-3.5" /> Refresh Sample
            </NeonButton>
          </div>
        }
      />

      {/* Explicit Sample Data Warning */}
      <div className="mb-6 rounded-sm border border-[#F5C928]/45 bg-[#F5C928]/10 px-4 py-3 text-xs text-[#F9DC6D] flex items-start gap-2.5">
        <Database className="h-4 w-4 shrink-0 mt-0.5" />
        <span>
          <strong>Sample Values Only:</strong> Backend monitoring endpoints are not connected yet. Metrics
          shown below are clearly marked placeholder values for interface verification.
        </span>
      </div>

      {simulatedError ? (
        <HudPanel variant="danger" className="p-10 text-center">
          <AlertCircle className="h-10 w-10 text-[#FF343E] mx-auto mb-3" />
          <h2 className="font-display-italic text-2xl text-white mb-2">
            Telemetry Feed Unavailable (Preview)
          </h2>
          <p className="text-sm text-slate-300 max-w-md mx-auto mb-5">
            Fallback empty/error state displayed when backend health APIs cannot be reached. Use the
            Lean-Stack Countdown and Paper Ballots if needed.
          </p>
          <NeonButton variant="cyan" size="sm" onClick={handleRefresh}>
            Restore Sample Metrics
          </NeonButton>
        </HudPanel>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <HudPanel className="p-5">
              <div className="flex items-center justify-between mb-2">
                <span className="font-hud text-xs uppercase tracking-wider text-slate-400">
                  Scoring Queue Length
                </span>
                <Activity className="h-4 w-4 text-[#00D9F5]" />
              </div>
              <p className="font-mono-hud text-4xl font-bold text-white">
                {health.scoringQueueLength}
                <span className="text-base text-slate-500 font-normal"> / {health.scoringQueueLimit}</span>
              </p>
              <div className="mt-3 h-2 rounded-full bg-white/10 overflow-hidden">
                <div
                  className="h-full bg-[#00D9F5] transition-all"
                  style={{ width: `${(health.scoringQueueLength / health.scoringQueueLimit) * 100}%` }}
                />
              </div>
              <p className="mt-2 font-mono-hud text-[10px] text-[#F9DC6D] uppercase">Sample value</p>
            </HudPanel>

            <HudPanel className="p-5">
              <div className="flex items-center justify-between mb-2">
                <span className="font-hud text-xs uppercase tracking-wider text-slate-400">
                  Backup Status
                </span>
                <HardDrive className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="flex items-center gap-2 mt-1">
                <StatusBadge variant="success" pulse>
                  {health.backupStatus} (Sample)
                </StatusBadge>
              </div>
              <p className="text-xs text-slate-300 mt-3">Last snapshot: {health.lastBackupAt}</p>
              <p className="mt-1 font-mono-hud text-[10px] text-[#F9DC6D] uppercase">Sample value</p>
            </HudPanel>

            <HudPanel className="p-5">
              <div className="flex items-center justify-between mb-2">
                <span className="font-hud text-xs uppercase tracking-wider text-slate-400">
                  Standby Sync Time
                </span>
                <Server className="h-4 w-4 text-[#00D9F5]" />
              </div>
              <p className="font-mono-hud text-4xl font-bold text-white">
                {health.standbySyncLatencyMs}
                <span className="text-base text-slate-400 font-normal"> ms</span>
              </p>
              <p className="text-xs text-slate-300 mt-2">Last sync: {health.standbyLastSyncAt}</p>
              <p className="mt-1 font-mono-hud text-[10px] text-[#F9DC6D] uppercase">Sample value</p>
            </HudPanel>
          </div>

          <HudPanel className="p-5">
            <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4">
              Service Nodes (Simulated Telemetry)
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {health.nodes.map((node) => (
                <div
                  key={node.name}
                  className="rounded-sm border border-white/10 bg-[#080D18]/80 p-4"
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-hud text-sm font-semibold text-white">{node.name}</span>
                    <StatusBadge variant="cyan">{node.status}</StatusBadge>
                  </div>
                  <div className="flex items-center justify-between text-[11px] font-mono-hud text-slate-400 mb-1.5">
                    <span>Simulated Load</span>
                    <span>{node.load}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                    <div className="h-full bg-[#00D9F5]" style={{ width: `${node.load}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </HudPanel>
        </>
      )}
    </div>
  );
}
