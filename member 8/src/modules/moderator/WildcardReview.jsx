import React from 'react';
import { Check, XCircle, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

function DiffViewer({ diff }) {
  const lines = String(diff || '').split('\n');
  return (
    <div className="rounded-sm border border-white/10 bg-[#060A13] overflow-x-auto font-mono-hud text-xs leading-6">
      {lines.map((line, i) => {
        let rowClass = 'text-slate-300 px-3';
        if (line.startsWith('+++') || line.startsWith('---')) {
          rowClass = 'text-[#5CE8FA] bg-[#00D9F5]/8 px-3 font-semibold';
        } else if (line.startsWith('@@')) {
          rowClass = 'text-[#F9DC6D] bg-[#F5C928]/8 px-3';
        } else if (line.startsWith('+')) {
          rowClass = 'text-emerald-300 bg-emerald-500/12 px-3';
        } else if (line.startsWith('-')) {
          rowClass = 'text-[#FF858B] bg-[#FF343E]/14 px-3';
        }
        return (
          <div key={i} className={`whitespace-pre ${rowClass}`}>
            <span className="inline-block w-7 select-none text-slate-600">{i + 1}</span>
            {line}
          </div>
        );
      })}
    </div>
  );
}

export function WildcardReview() {
  const { moderatorSession } = useAuth();
  const { wildcards, reviewWildcard } = useEvent();

  const zoneWildcards = wildcards.filter((w) => w.zoneId === moderatorSession?.zoneId);

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Patch Screening`}
        title="Wildcard Review"
        subtitle="Inspect proposed wildcard diffs and automated vet results before approving or rejecting."
      />

      <div className="space-y-5">
        {zoneWildcards.map((wc) => {
          const isWarn = wc.vetResult.startsWith('WARN');
          return (
            <HudPanel key={wc.id} className="p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="font-mono-hud text-xs font-bold text-[#00D9F5]">{wc.id}</span>
                    <StatusBadge
                      variant={
                        wc.status === 'approved'
                          ? 'success'
                          : wc.status === 'rejected'
                            ? 'danger'
                            : 'warning'
                      }
                      pulse={wc.status === 'pending'}
                    >
                      {wc.status}
                    </StatusBadge>
                    <span className="text-xs text-slate-400">
                      Team: <strong className="text-white">{wc.teamName}</strong> • {wc.submittedAt}
                    </span>
                  </div>
                  <h2 className="font-hud text-lg font-bold text-white">{wc.title}</h2>
                </div>

                <div className="flex items-center gap-2">
                  <NeonButton
                    variant="danger"
                    size="sm"
                    disabled={wc.status === 'rejected'}
                    sfx="reject"
                    onClick={() =>
                      reviewWildcard(wc.id, 'rejected', moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </NeonButton>
                  <NeonButton
                    variant="emerald"
                    size="sm"
                    disabled={wc.status === 'approved'}
                    sfx="approve"
                    onClick={() =>
                      reviewWildcard(wc.id, 'approved', moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <Check className="h-3.5 w-3.5" /> Approve
                  </NeonButton>
                </div>
              </div>

              <div
                className={`mb-3 flex items-center gap-2 rounded-sm border px-3 py-2 text-xs ${
                  isWarn
                    ? 'border-[#F5C928]/45 bg-[#F5C928]/10 text-[#F9DC6D]'
                    : 'border-emerald-400/40 bg-emerald-500/10 text-emerald-300'
                }`}
              >
                {isWarn ? <AlertTriangle className="h-4 w-4 shrink-0" /> : <ShieldCheck className="h-4 w-4 shrink-0" />}
                <span className="font-mono-hud">{wc.vetResult}</span>
              </div>

              <DiffViewer diff={wc.diff} />
            </HudPanel>
          );
        })}
      </div>
    </div>
  );
}
