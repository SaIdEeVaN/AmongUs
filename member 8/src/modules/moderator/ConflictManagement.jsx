import React from 'react';
import { Laptop, CheckCircle2, AlertOctagon } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

export function ConflictManagement() {
  const { moderatorSession } = useAuth();
  const { conflicts, markConflictApplied } = useEvent();

  const zoneConflicts = conflicts.filter((cf) => cf.zoneId === moderatorSession?.zoneId);

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Patch Reconciliation`}
        title="Conflict Management"
        subtitle="Track laptops whose patches failed to apply cleanly and mark manual resolutions once verified at the bench."
      />

      <HudPanel className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 bg-[#080D18]/80 font-hud uppercase tracking-wider text-slate-400">
                <th className="px-4 py-3">Laptop / Team</th>
                <th className="px-4 py-3">Patch Status</th>
                <th className="px-4 py-3">Error Information</th>
                <th className="px-4 py-3">Resolution</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {zoneConflicts.map((cf) => {
                const resolved = cf.manualStatus === 'applied';
                return (
                  <tr key={cf.id} className="hover:bg-white/[0.02]">
                    <td className="px-4 py-3.5 align-top">
                      <div className="flex items-center gap-2">
                        <Laptop className="h-4 w-4 text-[#00D9F5] shrink-0" />
                        <div>
                          <p className="font-mono-hud font-semibold text-white">{cf.laptopId}</p>
                          <p className="text-slate-400">{cf.teamName}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <StatusBadge variant={resolved ? 'success' : cf.patchStatus === 'FAILED' ? 'danger' : 'warning'}>
                        {cf.patchStatus}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3.5 align-top max-w-sm">
                      <p className="font-mono-hud text-[11px] text-slate-300 leading-relaxed flex items-start gap-1.5">
                        {!resolved && <AlertOctagon className="h-3.5 w-3.5 text-[#FF6B72] shrink-0 mt-0.5" />}
                        <span>{cf.error}</span>
                      </p>
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <StatusBadge variant={resolved ? 'success' : 'muted'}>
                        {resolved ? 'Applied Manually' : 'Pending'}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3.5 align-top text-right">
                      <NeonButton
                        variant={resolved ? 'ghost' : 'cyan'}
                        size="sm"
                        disabled={resolved}
                        sfx="approve"
                        onClick={() =>
                          markConflictApplied(cf.id, moderatorSession.zoneName, moderatorSession.displayName)
                        }
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {resolved ? 'Resolved' : 'Mark Applied Manually'}
                      </NeonButton>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </HudPanel>
    </div>
  );
}
