import React, { useState } from 'react';
import { Trophy, CheckCircle2, AlertCircle, ShieldCheck, ShieldAlert } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { ConfirmModal } from '../../components/modals/ConfirmModal';

export function ScoresWinners() {
  const { adminSession, canAdmin } = useAuth();
  const {
    publicLeaderboard,
    adjustTeamScore,
    scoreAdjustments,
    finaleState,
    setFinaleAuthorization,
    addToast,
  } = useEvent();

  const [selectedTeamId, setSelectedTeamId] = useState(publicLeaderboard[0]?.id || 'T01');
  const [delta, setDelta] = useState(25);
  const [adjType, setAdjType] = useState("Judges' Strategy Score");
  const [reason, setReason] = useState('');
  const [formError, setFormError] = useState('');
  const [verifyModalOpen, setVerifyModalOpen] = useState(false);

  const canVerify = canAdmin('verify_results');

  const handleApply = (e) => {
    e.preventDefault();
    if (!reason.trim()) {
      setFormError('A mandatory reason is required for every score adjustment.');
      return;
    }
    if (Number(delta) === 0 || Number.isNaN(Number(delta))) {
      setFormError('Enter a non-zero numeric point adjustment.');
      return;
    }
    const ok = adjustTeamScore({
      teamId: selectedTeamId,
      delta: Number(delta),
      type: adjType,
      reason,
      actor: adminSession?.displayName || 'Chief Judge',
    });
    if (ok) {
      setReason('');
      setFormError('');
    }
  };

  const quickPreset = (presetType, presetDelta) => {
    setAdjType(presetType);
    setDelta(presetDelta);
    setFormError('');
  };

  return (
    <div>
      <PageHeader
        eyebrow="Judges’ Scoring Ledger"
        title="Scores & Winners"
        subtitle="Adjust team scores with mandatory justification reasons, apply special overrides, and verify the top five before unlocking Final Results."
        actions={
          <StatusBadge variant={finaleState.resultsVerified ? 'success' : 'warning'} pulse>
            {finaleState.resultsVerified ? 'Top 5 Verified' : 'Awaiting Verification'}
          </StatusBadge>
        }
      />

      {/* Top 5 Judge Verification Banner */}
      <HudPanel
        variant={finaleState.resultsVerified ? 'gold' : 'default'}
        className="p-5 mb-6 flex flex-wrap items-center justify-between gap-4"
      >
        <div className="flex items-start gap-3">
          {finaleState.resultsVerified ? (
            <ShieldCheck className="h-6 w-6 text-[#F5C928] shrink-0 mt-0.5" />
          ) : (
            <ShieldAlert className="h-6 w-6 text-[#00D9F5] shrink-0 mt-0.5" />
          )}
          <div>
            <p className="font-hud text-sm font-bold uppercase tracking-wider text-white">
              {finaleState.resultsVerified
                ? 'Final Results Unlocked & Verified'
                : 'Final Results Locked — Judge Verification Required'}
            </p>
            <p className="text-xs text-slate-300 mt-0.5">
              {finaleState.resultsVerified
                ? `Verified by ${finaleState.verifiedBy} at ${finaleState.verifiedAt}. Podium and prize winners are now visible on /control/finale/results.`
                : 'The Final Results finale screen blocks prize-winner presentation until the judges verify the top five teams.'}
            </p>
          </div>
        </div>
        <NeonButton
          variant={finaleState.resultsVerified ? 'ghost' : 'solidGold'}
          size="sm"
          disabled={!canVerify}
          onClick={() => setVerifyModalOpen(true)}
        >
          <Trophy className="h-4 w-4" />
          {finaleState.resultsVerified ? 'Revoke Verification' : 'Verify Top Five Winners'}
        </NeonButton>
      </HudPanel>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-5 mb-6">
        {/* Adjustment Form */}
        <HudPanel className="p-6 lg:col-span-2">
          <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4">
            Score Adjustment Control
          </h2>

          <div className="flex flex-wrap gap-1.5 mb-4">
            <button
              type="button"
              onClick={() => quickPreset("Judges' Strategy Score", 25)}
              className="font-hud rounded-sm border border-[#F5C928]/40 bg-[#F5C928]/10 px-2.5 py-1 text-[10px] uppercase tracking-wider text-[#F9DC6D] cursor-pointer hover:bg-[#F5C928]/20"
            >
              + Strategy Score
            </button>
            <button
              type="button"
              onClick={() => quickPreset('Flaky-Test Override', 15)}
              className="font-hud rounded-sm border border-[#00D9F5]/40 bg-[#00D9F5]/10 px-2.5 py-1 text-[10px] uppercase tracking-wider text-[#5CE8FA] cursor-pointer hover:bg-[#00D9F5]/20"
            >
              + Flaky-Test Override
            </button>
            <button
              type="button"
              onClick={() => quickPreset('Role-Leak Voiding', -50)}
              className="font-hud rounded-sm border border-[#FF343E]/45 bg-[#FF343E]/12 px-2.5 py-1 text-[10px] uppercase tracking-wider text-[#FF6B72] cursor-pointer hover:bg-[#FF343E]/20"
            >
              - Role-Leak Voiding
            </button>
          </div>

          <form onSubmit={handleApply} className="space-y-3.5">
            <div>
              <label htmlFor="score-team" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Team
              </label>
              <select
                id="score-team"
                value={selectedTeamId}
                onChange={(e) => setSelectedTeamId(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                {publicLeaderboard.map((t) => (
                  <option key={t.id} value={t.id}>
                    #{t.rank} {t.name} ({t.score} pts)
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="score-type" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                  Adjustment Type
                </label>
                <select
                  id="score-type"
                  value={adjType}
                  onChange={(e) => setAdjType(e.target.value)}
                  className="w-full rounded-sm border border-white/15 bg-[#080D18] px-2.5 py-2 text-xs text-white focus:border-[#00D9F5] focus:outline-none"
                >
                  <option>Judges' Strategy Score</option>
                  <option>Flaky-Test Override</option>
                  <option>Role-Leak Voiding</option>
                  <option>Manual Correction</option>
                </select>
              </div>
              <div>
                <label htmlFor="score-delta" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                  Point Delta
                </label>
                <input
                  id="score-delta"
                  type="number"
                  value={delta}
                  onChange={(e) => setDelta(e.target.value)}
                  className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 font-mono-hud text-sm text-white focus:border-[#00D9F5] focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="score-reason" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Mandatory Reason <span className="text-[#FF6B72]">*</span>
              </label>
              <textarea
                id="score-reason"
                rows={3}
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  setFormError('');
                }}
                placeholder="Document justification for audit log..."
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none resize-none"
              />
            </div>

            {formError && (
              <div className="flex items-center gap-2 rounded-sm border border-[#FF343E]/50 bg-[#FF343E]/12 px-3 py-2 text-xs text-[#FF6B72]">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            <NeonButton type="submit" variant="solidCyan" size="md" className="w-full" sfx="approve">
              <CheckCircle2 className="h-4 w-4" /> Apply Score Adjustment
            </NeonButton>
          </form>
        </HudPanel>

        {/* Live Scoreboard Table */}
        <HudPanel className="overflow-hidden lg:col-span-3">
          <div className="px-5 py-3.5 border-b border-white/10 bg-[#080D18]/80 flex items-center justify-between">
            <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white">
              Live Standings
            </h2>
            <span className="font-mono-hud text-[11px] text-slate-400">
              Top 5 highlighted
            </span>
          </div>
          <div className="overflow-x-auto max-h-[430px]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-[#0B1120] border-b border-white/10 font-hud uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Rank</th>
                  <th className="px-4 py-2.5">Team</th>
                  <th className="px-4 py-2.5">Zone</th>
                  <th className="px-4 py-2.5 text-right">Score</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {publicLeaderboard.map((t) => (
                  <tr
                    key={t.id}
                    className={`hover:bg-white/[0.02] ${t.rank <= 5 ? 'bg-[#F5C928]/[0.04]' : ''}`}
                  >
                    <td className="px-4 py-2.5 font-mono-hud font-bold text-[#F9DC6D]">
                      #{t.rank}
                    </td>
                    <td className="px-4 py-2.5 font-semibold text-white">{t.name}</td>
                    <td className="px-4 py-2.5 text-slate-400">{t.zoneName}</td>
                    <td className="px-4 py-2.5 text-right font-mono-hud font-bold text-[#00D9F5]">
                      {t.score}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge variant={t.isDisqualified || t.isEjected ? 'danger' : 'success'}>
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

      {/* Recent Adjustments Log */}
      {scoreAdjustments.length > 0 && (
        <HudPanel className="p-5">
          <h3 className="font-hud text-xs font-bold uppercase tracking-wider text-slate-300 mb-3">
            Session Score Adjustments
          </h3>
          <div className="space-y-2">
            {scoreAdjustments.map((adj) => (
              <div
                key={adj.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-white/10 bg-[#080D18]/80 px-3.5 py-2 text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono-hud text-[#00D9F5]">{adj.timestamp}</span>
                  <span className="font-semibold text-white">{adj.teamName}</span>
                  <StatusBadge variant={adj.delta >= 0 ? 'success' : 'danger'}>
                    {adj.delta >= 0 ? `+${adj.delta}` : adj.delta} pts
                  </StatusBadge>
                  <span className="text-slate-400">[{adj.type}]</span>
                  <span className="text-slate-300">{adj.reason}</span>
                </div>
                <span className="text-slate-500">{adj.actor}</span>
              </div>
            ))}
          </div>
        </HudPanel>
      )}

      <ConfirmModal
        open={verifyModalOpen}
        onClose={() => setVerifyModalOpen(false)}
        title={finaleState.resultsVerified ? 'Revoke Winner Verification?' : 'Verify Top Five Winners?'}
        variant={finaleState.resultsVerified ? 'danger' : 'warning'}
        confirmLabel={finaleState.resultsVerified ? 'Revoke Lock' : 'Confirm Verification'}
        message={
          finaleState.resultsVerified
            ? 'This re-locks the Final Results screen until judges verify standings again.'
            : 'Confirm that judges have reviewed all disputes and verified the top five teams for public display.'
        }
        onConfirm={() => {
          const next = !finaleState.resultsVerified;
          setFinaleAuthorization({ resultsVerified: next }, adminSession?.displayName || 'Chief Judge');
          addToast(
            next ? 'Top five verified. Final Results unlocked!' : 'Final Results locked pending review.',
            next ? 'success' : 'warning'
          );
        }}
      />
    </div>
  );
}
