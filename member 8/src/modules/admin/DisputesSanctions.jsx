import React, { useState } from 'react';
import { Gavel, AlertTriangle, Ban, ShieldAlert, Check } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { ConfirmModal } from '../../components/modals/ConfirmModal';

export function DisputesSanctions() {
  const { adminSession, canAdmin } = useAuth();
  const { disputes, ruleDispute } = useEvent();

  const [selectedId, setSelectedId] = useState(disputes[0]?.id || null);
  const [rulingNote, setRulingNote] = useState('');
  const [pendingAction, setPendingAction] = useState(null);

  const selected = disputes.find((d) => d.id === selectedId) || disputes[0];
  const canSanction = canAdmin('apply_sanctions');

  const triggerRuling = (actionType, label, variant) => {
    if (!selected) return;
    if (actionType === 'penalty_20' || actionType === 'disqualify') {
      setPendingAction({ actionType, label, variant });
      return;
    }
    ruleDispute({
      disputeId: selected.id,
      actionType,
      note: rulingNote.trim() || label,
      actor: adminSession?.displayName || 'Chief Judge',
    });
    setRulingNote('');
  };

  return (
    <div>
      <PageHeader
        eyebrow="Tribunal & Enforcement"
        title="Disputes & Sanctions"
        subtitle="Review zone-filed disputes and issue warnings, 20-point penalties, dismissals, or disqualifications with confirmation gates."
      />

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
        {/* Queue List */}
        <div className="lg:col-span-2 space-y-2.5">
          {disputes.map((d) => {
            const active = selected?.id === d.id;
            return (
              <button
                key={d.id}
                type="button"
                onClick={() => {
                  setSelectedId(d.id);
                  setRulingNote('');
                }}
                className={`w-full text-left rounded-md border p-4 transition-all cursor-pointer ${
                  active
                    ? 'border-[#FF343E] bg-[#FF343E]/12 shadow-[0_0_20px_rgba(255,52,62,0.16)]'
                    : 'border-white/10 bg-[#0B1120]/85 hover:border-[#00D9F5]/45'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-mono-hud text-xs font-bold text-[#00D9F5]">{d.id}</span>
                  <StatusBadge
                    variant={
                      d.status === 'resolved'
                        ? 'success'
                        : d.status === 'under_review'
                          ? 'cyan'
                          : 'warning'
                    }
                  >
                    {d.status.replace('_', ' ')}
                  </StatusBadge>
                </div>
                <p className="font-hud text-sm font-bold text-white">{d.teamName}</p>
                <p className="text-[11px] text-slate-400">
                  {d.zoneName} • {d.category}
                </p>
                <div className="mt-2 flex items-center justify-between text-[10px] font-mono-hud text-slate-400">
                  <span>Sanction: {d.sanction}</span>
                  <span>{d.filedAt}</span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Dispute Detail & Ruling */}
        <HudPanel className="p-6 lg:col-span-3">
          {!selected ? (
            <p className="text-sm text-slate-400">Select a dispute to review.</p>
          ) : (
            <div>
              <div className="flex flex-wrap items-start justify-between gap-3 mb-4 pb-4 border-b border-white/10">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <Gavel className="h-4 w-4 text-[#F5C928]" />
                    <span className="font-mono-hud text-xs font-bold text-[#00D9F5]">
                      {selected.id} • {selected.zoneName}
                    </span>
                  </div>
                  <h2 className="font-display-italic text-3xl text-white">{selected.teamName}</h2>
                  <p className="text-xs text-slate-400">
                    Filed by {selected.filedBy} at {selected.filedAt} • {selected.category}
                  </p>
                </div>
                <StatusBadge
                  variant={
                    selected.sanction === 'Disqualified'
                      ? 'danger'
                      : selected.sanction === '-20 Pt Penalty'
                        ? 'warning'
                        : selected.sanction === 'Warning Issued'
                          ? 'gold'
                          : 'muted'
                  }
                >
                  {selected.sanction}
                </StatusBadge>
              </div>

              <div className="rounded-sm border border-white/10 bg-[#080D18]/85 p-4 mb-5">
                <p className="font-hud text-[10px] uppercase tracking-widest text-slate-400 mb-1.5">
                  Incident Description
                </p>
                <p className="text-sm text-slate-200 leading-relaxed">{selected.description}</p>
              </div>

              {selected.rulingNote && (
                <div className="rounded-sm border border-emerald-400/35 bg-emerald-500/10 p-3.5 mb-5 text-xs text-emerald-200">
                  <strong className="font-hud uppercase tracking-wider block mb-0.5">
                    Existing Ruling Note
                  </strong>
                  {selected.rulingNote}
                </div>
              )}

              <div className="mb-4">
                <label
                  htmlFor="ruling-note"
                  className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5"
                >
                  Judge Ruling Note
                </label>
                <textarea
                  id="ruling-note"
                  rows={3}
                  value={rulingNote}
                  onChange={(e) => setRulingNote(e.target.value)}
                  placeholder="Enter reasoning for warning, penalty, dismissal, or disqualification..."
                  className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none resize-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <NeonButton
                  variant="ghost"
                  size="md"
                  onClick={() => triggerRuling('dismiss', 'Dismissed', 'cyan')}
                >
                  <Check className="h-4 w-4" /> Dismiss Dispute
                </NeonButton>
                <NeonButton
                  variant="gold"
                  size="md"
                  disabled={!canSanction}
                  onClick={() => triggerRuling('warning', 'Warning Issued', 'warning')}
                >
                  <AlertTriangle className="h-4 w-4" /> Issue Warning
                </NeonButton>
                <NeonButton
                  variant="danger"
                  size="md"
                  disabled={!canSanction}
                  onClick={() => triggerRuling('penalty_20', '-20 Pt Penalty', 'warning')}
                >
                  <ShieldAlert className="h-4 w-4" /> Apply 20-Point Penalty
                </NeonButton>
                <NeonButton
                  variant="solidDanger"
                  size="md"
                  disabled={!canSanction}
                  onClick={() => triggerRuling('disqualify', 'Disqualification', 'danger')}
                >
                  <Ban className="h-4 w-4" /> Disqualify Team
                </NeonButton>
              </div>
            </div>
          )}
        </HudPanel>
      </div>

      <ConfirmModal
        open={Boolean(pendingAction)}
        onClose={() => setPendingAction(null)}
        title={`Confirm ${pendingAction?.label}?`}
        variant={pendingAction?.variant || 'danger'}
        confirmLabel={`Confirm ${pendingAction?.label}`}
        message={
          pendingAction?.actionType === 'disqualify' ? (
            <>
              Disqualifying <strong className="text-white">{selected?.teamName}</strong> moves them to
              Disqualified status on the standings board (local simulation).
            </>
          ) : (
            <>
              Applying a <strong className="text-white">20-point penalty</strong> deducts 20 points from{' '}
              <strong className="text-white">{selected?.teamName}</strong> and records the ruling in the
              audit log.
            </>
          )
        }
        onConfirm={() => {
          ruleDispute({
            disputeId: selected.id,
            actionType: pendingAction.actionType,
            note: rulingNote.trim() || pendingAction.label,
            actor: adminSession?.displayName || 'Chief Judge',
          });
          setRulingNote('');
        }}
      />
    </div>
  );
}
