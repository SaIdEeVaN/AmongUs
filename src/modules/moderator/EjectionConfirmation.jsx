import React, { useState } from 'react';
import { UserX, CheckCircle2, ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { ConfirmModal } from '../../components/modals/ConfirmModal';

export function EjectionConfirmation() {
  const { moderatorSession } = useAuth();
  const { voteTallies, confirmZoneEjection, teams } = useEvent();

  const zoneId = moderatorSession?.zoneId;
  const tally = voteTallies[zoneId];
  const highest = tally
    ? [...tally.votes].sort((a, b) => b.count - a.count)[0]
    : null;

  const [selectedTeamId, setSelectedTeamId] = useState(highest?.teamId || 'SKIP');
  const [confirmOpen, setConfirmOpen] = useState(false);

  const selectedTeam = teams.find((t) => t.id === selectedTeamId);
  const totalVotes = tally ? tally.votes.reduce((sum, v) => sum + v.count, 0) : 0;

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Round ${tally?.round || 2} Decision Gate`}
        title="Ejection Confirmation"
        subtitle="Review the verified vote tally and physical floor check before confirming an ejection."
        actions={
          <StatusBadge variant={tally?.ejectionConfirmed ? 'danger' : 'warning'}>
            {tally?.ejectionConfirmed ? 'Ejection Confirmed' : 'Awaiting Confirmation'}
          </StatusBadge>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
        <HudPanel className="p-6 lg:col-span-3">
          <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4">
            Vote Tally ({totalVotes} Cast)
          </h2>
          <div className="space-y-3">
            {(tally?.votes || []).map((entry) => {
              const pct = totalVotes > 0 ? Math.round((entry.count / totalVotes) * 100) : 0;
              const isSelected = selectedTeamId === entry.teamId;
              return (
                <button
                  key={entry.teamId}
                  type="button"
                  disabled={tally?.ejectionConfirmed}
                  onClick={() => setSelectedTeamId(entry.teamId)}
                  className={`w-full text-left rounded-sm border p-3.5 transition-all cursor-pointer ${
                    isSelected
                      ? 'border-[#FF343E] bg-[#FF343E]/12'
                      : 'border-white/10 bg-[#080D18]/80 hover:border-[#00D9F5]/45'
                  } ${tally?.ejectionConfirmed ? 'opacity-80 cursor-default' : ''}`}
                >
                  <div className="flex items-center justify-between text-sm mb-2">
                    <span className="font-hud font-bold text-white">{entry.teamName}</span>
                    <span className="font-mono-hud text-[#00D9F5] font-bold">
                      {entry.count} vote{entry.count === 1 ? '' : 's'} ({pct}%)
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                    <div
                      className={`h-full transition-all duration-300 ${
                        entry.teamId === 'SKIP' ? 'bg-slate-400' : 'bg-[#FF343E]'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </button>
              );
            })}
          </div>
        </HudPanel>

        <HudPanel
          variant={tally?.ejectionConfirmed ? 'danger' : 'default'}
          className="p-6 lg:col-span-2 flex flex-col justify-between"
        >
          <div>
            <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4">
              Floor Check & Decision
            </h2>

            <div
              className={`rounded-sm border p-3.5 mb-4 flex items-start gap-2.5 text-xs ${
                tally?.floorCheckComplete
                  ? 'border-emerald-400/45 bg-emerald-500/10 text-emerald-200'
                  : 'border-[#F5C928]/45 bg-[#F5C928]/10 text-[#F9DC6D]'
              }`}
            >
              {tally?.floorCheckComplete ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
              ) : (
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
              )}
              <div>
                <p className="font-hud font-bold uppercase tracking-wider mb-0.5">
                  {tally?.floorCheckComplete ? 'Floor Check Verified' : 'Floor Check Incomplete'}
                </p>
                <p>{tally?.floorCheckNote}</p>
              </div>
            </div>

            <div className="rounded-sm border border-white/10 bg-[#080D18]/85 p-3.5 text-xs space-y-1.5 mb-5">
              <p className="text-slate-400">Selected Outcome</p>
              <p className="font-display-italic text-2xl text-white">
                {selectedTeam ? selectedTeam.name : 'Skip — No Ejection'}
              </p>
              {selectedTeam && (
                <p className="font-mono-hud text-slate-400">Callsign: {selectedTeam.callsign}</p>
              )}
            </div>
          </div>

          <NeonButton
            variant="solidDanger"
            size="lg"
            className="w-full"
            disabled={Boolean(tally?.ejectionConfirmed)}
            onClick={() => setConfirmOpen(true)}
            sfx="click"
          >
            <UserX className="h-4 w-4" />
            {tally?.ejectionConfirmed ? 'Ejection Locked In' : 'Confirm Ejection'}
          </NeonButton>
        </HudPanel>
      </div>

      <ConfirmModal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Confirm Zone Ejection?"
        variant="danger"
        confirmLabel="Confirm Ejection"
        message={
          selectedTeam ? (
            <>
              You are about to confirm the ejection of{' '}
              <strong className="text-white">{selectedTeam.name}</strong> in{' '}
              <strong className="text-white">{moderatorSession?.zoneName}</strong>. This marks the team
              as ejected in the local simulation.
            </>
          ) : (
            <>
              You are confirming <strong className="text-white">No Ejection (Skip)</strong> for{' '}
              {moderatorSession?.zoneName}.
            </>
          )
        }
        onConfirm={() =>
          confirmZoneEjection(
            zoneId,
            selectedTeamId,
            moderatorSession.zoneName,
            moderatorSession.displayName
          )
        }
      />
    </div>
  );
}
