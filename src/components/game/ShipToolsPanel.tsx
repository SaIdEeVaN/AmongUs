import React, { useState } from 'react';
import { Activity, HelpCircle, RotateCcw, Siren, AlertOctagon } from 'lucide-react';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { api } from '@/services/liveApi';
import { LiveTeamState } from '@/context/LiveContext';

interface ScanBar {
  module: string;
  teams: number;
  green: number;
  share: number | null;
}

interface ShipToolsPanelProps {
  state: LiveTeamState;
  toast: (msg: string, tone?: 'ok' | 'err', title?: string) => void;
  onDone?: () => void;
}

const MOD_FILES = [
  'orbitmart/accounts.py',
  'orbitmart/inventory.py',
  'orbitmart/shipping.py',
  'orbitmart/billing.py',
  'orbitmart/reports.py',
];

export const ShipToolsPanel: React.FC<ShipToolsPanelProps> = ({ state, toast, onDone }) => {
  const [scan, setScan] = useState<{ bars: ScanBar[]; teams_reporting: number } | null>(null);
  const [file, setFile] = useState(MOD_FILES[3]);
  const [disputeText, setDisputeText] = useState('');
  const [busyKey, setBusyKey] = useState('');
  const used = state.tools;

  const runTool = async (key: string, fn: () => Promise<any>, onSuccess?: (r: any) => string) => {
    setBusyKey(key);
    try {
      const r = await fn();
      if (onSuccess) toast(onSuccess(r), 'ok');
      onDone?.();
      return r;
    } catch (e: any) {
      toast(e?.message || 'Tool action failed', 'err');
    } finally {
      setBusyKey('');
    }
    return null;
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {/* Ship Scan — 5-Module Isometric Map Health Indicator */}
      <HudPanel tone="cyan" className="p-5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-heading flex items-center gap-2 text-sm font-bold uppercase text-[#E2E8F0]">
            <Activity className="h-4 w-4 text-[#00E5FF]" />
            Ship Scan (Orbit Mart Health)
          </h3>
          <StatusBadge label={used.scan ? 'Used This Round' : 'Once Per Round'} tone={used.scan ? 'ready' : 'cyan'} />
        </div>
        <p className="mt-2 text-xs text-[#94A3B8]">
          Share of Crewmate teams in your zone whose latest visible test run passes per module. A sudden dip signals sabotage without revealing who dropped it.
        </p>

        <div className="mt-4">
          <TacticalButton
            variant="accent"
            size="sm"
            disabled={(used.scan && !scan) || busyKey === 'scan'}
            onClick={async () => {
              const r = await runTool('scan', () => api('/api/tools/scan'));
              if (r) setScan(r);
            }}
          >
            {used.scan ? 'Show Last Scan' : busyKey === 'scan' ? 'Scanning…' : 'Run Ship Scan'}
          </TacticalButton>
        </div>

        {scan && (
          <div className="mt-4 space-y-2.5 border-t border-[#243047] pt-3">
            {scan.bars.map((b) => {
              const pct = Math.round((b.share || 0) * 100);
              const healthy = b.share == null || b.share >= 0.7;
              return (
                <div key={b.module} className="space-y-1 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold capitalize text-[#E2E8F0]">{b.module}</span>
                    <span className="font-mono text-[#94A3B8]">
                      {b.share == null ? 'no data' : `${b.green}/${b.teams} (${pct}%)`}
                    </span>
                  </div>
                  <div className="h-2.5 overflow-hidden rounded-full bg-[#0B0F1A]">
                    <div
                      className={`h-full transition-all ${b.share == null ? 'bg-[#324261]' : healthy ? 'bg-emerald-400' : 'bg-[#FF3B3B]'}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
            <p className="text-[11px] text-[#94A3B8]">{scan.teams_reporting} zone teams reporting.</p>
          </div>
        )}
      </HudPanel>

      {/* Hint & Revert & Emergency Buzzer */}
      <div className="grid gap-4 sm:grid-cols-2">
        <HudPanel tone="default" className="flex flex-col justify-between p-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-heading flex items-center gap-1.5 text-xs font-bold uppercase text-[#E2E8F0]">
                <HelpCircle className="h-4 w-4 text-amber-400" />
                Hint Token
              </h3>
              <StatusBadge label="5 pts" tone="waiting" />
            </div>
            <p className="mt-2 text-xs text-[#94A3B8]">
              Names a module that currently contains an organic bug. One per round.
            </p>
          </div>
          <TacticalButton
            variant="ghost"
            size="sm"
            className="mt-4 w-full"
            disabled={used.hint || busyKey === 'hint'}
            onClick={() =>
              runTool(
                'hint',
                () => api('/api/tools/hint', { method: 'POST' }),
                (r) => `Inspect module "${r.module}" (-${r.cost} pts)`,
              )
            }
          >
            {used.hint ? 'Used This Round' : 'Use Hint Token'}
          </TacticalButton>
        </HudPanel>

        <HudPanel tone="red" className="flex flex-col justify-between p-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-heading flex items-center gap-1.5 text-xs font-bold uppercase text-[#E2E8F0]">
                <Siren className="h-4 w-4 text-[#FF3B3B]" />
                Emergency Buzzer
              </h3>
              <StatusBadge label="Once / Game" tone="danger" />
            </div>
            <p className="mt-2 text-xs text-[#94A3B8]">
              Calls a 60s standing huddle in your zone. Moderator reveals count of drops so far.
            </p>
          </div>
          <TacticalButton
            variant="primary"
            size="sm"
            className="mt-4 w-full"
            disabled={used.buzzer || busyKey === 'buzzer'}
            onClick={() =>
              runTool('buzzer', () => api('/api/tools/buzzer', { method: 'POST' }), () => 'Emergency huddle called!')
            }
          >
            {used.buzzer ? 'Pressed' : 'Press Buzzer'}
          </TacticalButton>
        </HudPanel>

        <HudPanel tone="default" className="flex flex-col justify-between p-4 sm:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-heading flex items-center gap-1.5 text-xs font-bold uppercase text-[#E2E8F0]">
                <RotateCcw className="h-4 w-4 text-[#00E5FF]" />
                Revert Token (Once Per Event)
              </h3>
              <p className="mt-1 text-xs text-[#94A3B8]">
                Restores one file to round-start clean state (undoes sabotage and edits). On a laptop run{' '}
                <code className="font-mono text-[#00E5FF]">ship revert FILE</code>.
              </p>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <select
              aria-label="File to revert"
              value={file}
              onChange={(e) => setFile(e.target.value)}
              className="flex-1 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3 py-2 font-mono text-xs text-[#E2E8F0] ring-1 ring-inset ring-[#324261]"
            >
              {MOD_FILES.map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </select>
            <TacticalButton
              variant="ghost"
              size="sm"
              disabled={used.revert || busyKey === 'revert'}
              onClick={() =>
                runTool(
                  'revert',
                  () => api('/api/tools/revert', { method: 'POST', body: { file } }),
                  (r) =>
                    r.restored
                      ? `Token spent. ${r.file} restored to round start.`
                      : `Token spent. Run: ship revert ${r.file}`,
                )
              }
            >
              {used.revert ? 'Spent' : 'Spend Revert Token'}
            </TacticalButton>
          </div>
        </HudPanel>
      </div>

      {/* Raise Dispute */}
      <HudPanel tone="default" className="p-4 lg:col-span-2">
        <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#E2E8F0]">
          <AlertOctagon className="h-4 w-4 text-amber-400" />
          <span>Raise a Dispute</span>
        </div>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Log an issue for your zone moderator and event judges. Judges review the append-only audit log before the next round.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            type="text"
            aria-label="Dispute"
            value={disputeText}
            onChange={(e) => setDisputeText(e.target.value)}
            placeholder="Describe what happened..."
            className="min-w-48 flex-1 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3.5 py-2 text-xs text-[#E2E8F0] ring-1 ring-inset ring-[#324261]"
          />
          <TacticalButton
            variant="ghost"
            size="sm"
            disabled={!disputeText.trim() || busyKey === 'dispute'}
            onClick={async () => {
              const r = await runTool(
                'dispute',
                () => api('/api/dispute', { method: 'POST', body: { text: disputeText } }),
                () => 'Dispute logged for moderators',
              );
              if (r) setDisputeText('');
            }}
          >
            Send Dispute
          </TacticalButton>
        </div>
      </HudPanel>
    </div>
  );
};
