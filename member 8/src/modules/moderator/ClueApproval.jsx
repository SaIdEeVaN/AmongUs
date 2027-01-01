import React from 'react';
import { Check, RefreshCw, Clock, FileText } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

export function ClueApproval() {
  const { moderatorSession } = useAuth();
  const { clues, approveClue, rerollClue } = useEvent();

  const zoneClues = clues.filter((c) => c.zoneId === moderatorSession?.zoneId);

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • 20:00 Broadcast Gate`}
        title="Clue Approval"
        subtitle="Inspect the 20:00 draft clue alongside its source telemetry event. Approve for release or reroll for an alternate sample draft."
      />

      {zoneClues.length === 0 ? (
        <HudPanel className="p-10 text-center text-slate-400 text-sm">
          No clue drafts queued for {moderatorSession?.zoneName}.
        </HudPanel>
      ) : (
        <div className="space-y-4">
          {zoneClues.map((clue) => (
            <HudPanel key={clue.id} className="p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono-hud text-xs font-bold text-[#00D9F5]">{clue.id}</span>
                    <StatusBadge
                      variant={clue.status === 'approved' ? 'success' : 'warning'}
                      pulse={clue.status === 'pending'}
                    >
                      {clue.status === 'approved' ? 'Approved' : 'Pending Review'}
                    </StatusBadge>
                    {clue.rerollCount > 0 && (
                      <StatusBadge variant="muted">Rerolled ×{clue.rerollCount}</StatusBadge>
                    )}
                  </div>
                  <p className="font-hud text-xs uppercase tracking-wider text-slate-400 inline-flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-[#00D9F5]" /> Draft Timestamp: {clue.draftTime}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <NeonButton
                    variant="ghost"
                    size="sm"
                    sfx="click"
                    onClick={() =>
                      rerollClue(clue.id, moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Reroll
                  </NeonButton>
                  <NeonButton
                    variant="emerald"
                    size="sm"
                    disabled={clue.status === 'approved'}
                    sfx="approve"
                    onClick={() =>
                      approveClue(clue.id, moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <Check className="h-3.5 w-3.5" />
                    {clue.status === 'approved' ? 'Approved' : 'Approve Clue'}
                  </NeonButton>
                </div>
              </div>

              <div className="rounded-sm border border-[#00D9F5]/20 bg-[#080D18]/85 p-4 mb-3">
                <p className="font-hud text-[10px] uppercase tracking-[0.2em] text-[#00D9F5] mb-1.5 inline-flex items-center gap-1.5">
                  <FileText className="h-3 w-3" /> Draft Clue Content
                </p>
                <p className="text-sm sm:text-base text-white leading-relaxed">{clue.content}</p>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                <span>
                  <strong className="text-slate-200 font-medium">Source Event:</strong>{' '}
                  <span className="font-mono-hud">{clue.sourceEvent}</span>
                </span>
                <span className="text-[11px] text-slate-500">
                  Local simulation — broadcast release requires backend sync
                </span>
              </div>
            </HudPanel>
          ))}
        </div>
      )}
    </div>
  );
}
