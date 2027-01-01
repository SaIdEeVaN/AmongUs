import React, { useState } from 'react';
import { Shuffle, Printer, Lock, Eye, EyeOff } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { ConfirmModal } from '../../components/modals/ConfirmModal';
import { getRoleTheme } from '../../utils/formatters';

export function RosterRoles() {
  const { adminSession, canAdmin } = useAuth();
  const {
    teams,
    zones,
    zoneSplitMode,
    setZoneSplitMode,
    assignTeamZone,
    runRoleAssignment,
    rolesAssignedAt,
    addToast,
  } = useEvent();

  const [revealSealed, setRevealSealed] = useState(false);
  const [confirmShuffle, setConfirmShuffle] = useState(false);
  const [printMode, setPrintMode] = useState(null); // null | 'cards' | 'sealed'

  const canAssign = canAdmin('assign_roles');
  const canPrintSealed = canAdmin('print_sealed_roles');

  const handlePrint = (mode) => {
    setPrintMode(mode);
    addToast(
      mode === 'sealed' ? 'Prepared sealed role list for printing.' : 'Prepared team cards for printing.',
      'info'
    );
    setTimeout(() => {
      window.print();
      setPrintMode(null);
    }, 180);
  };

  return (
    <div>
      <div className="no-print">
        <PageHeader
          eyebrow="Restricted Administrative Roster"
          title="Roster & Roles"
          subtitle="Manage team-to-zone assignments, zone split layout, and sealed role assignment. Never shared with the public projector."
          actions={
            <div className="flex flex-wrap gap-2">
              <NeonButton variant="ghost" size="sm" onClick={() => handlePrint('cards')}>
                <Printer className="h-3.5 w-3.5" /> Print Team Cards
              </NeonButton>
              <NeonButton
                variant="gold"
                size="sm"
                disabled={!canPrintSealed}
                onClick={() => handlePrint('sealed')}
              >
                <Printer className="h-3.5 w-3.5" /> Print Sealed Role List
              </NeonButton>
            </div>
          }
        />

        {/* Zone Split & Sealed Controls */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
          <HudPanel className="p-5 lg:col-span-2 flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="font-hud text-[11px] uppercase tracking-[0.2em] text-[#00D9F5] mb-1">
                Zone-Split Management
              </p>
              <p className="font-hud text-base font-bold text-white">{zoneSplitMode}</p>
              <p className="text-xs text-slate-400">Last role seal: {rolesAssignedAt}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <select
                value={zoneSplitMode}
                onChange={(e) => setZoneSplitMode(e.target.value)}
                aria-label="Zone split layout"
                className="rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-xs font-hud text-white focus:border-[#00D9F5] focus:outline-none"
              >
                <option>Balanced 4×5 Zones</option>
                <option>Dynamic Overflow Split</option>
                <option>Custom Manual Deck Split</option>
              </select>
              <NeonButton
                variant="solidDanger"
                size="sm"
                disabled={!canAssign}
                onClick={() => setConfirmShuffle(true)}
                sfx="click"
              >
                <Shuffle className="h-3.5 w-3.5" /> Run Role Assignment
              </NeonButton>
            </div>
          </HudPanel>

          <HudPanel variant="gold" className="p-5 flex flex-col justify-between">
            <div className="flex items-center gap-2 text-[#F5C928] text-xs font-hud uppercase tracking-wider mb-2">
              <Lock className="h-4 w-4" /> Sealed Role Masking
            </div>
            <p className="text-[11px] text-slate-300 mb-3">
              Roles remain masked by default to prevent accidental shoulder-surfing.
            </p>
            <NeonButton
              variant="gold"
              size="sm"
              className="w-full"
              onClick={() => setRevealSealed((v) => !v)}
              sfx="click"
            >
              {revealSealed ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {revealSealed ? 'Hide Sealed Roles' : 'Preview Sealed Roles'}
            </NeonButton>
          </HudPanel>
        </div>

        {/* Team Roster Table */}
        <HudPanel className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 bg-[#080D18]/85 font-hud uppercase tracking-wider text-slate-400">
                  <th className="px-4 py-3">Team</th>
                  <th className="px-4 py-3">Members</th>
                  <th className="px-4 py-3">Zone Assignment</th>
                  <th className="px-4 py-3">Sealed Role</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {teams.map((t) => {
                  const roleMeta = getRoleTheme(t.role);
                  return (
                    <tr key={t.id} className="hover:bg-white/[0.02]">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-white">{t.name}</p>
                        <p className="font-mono-hud text-[10px] text-slate-400">
                          {t.id} • {t.callsign}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-slate-300">{t.members.join(', ')}</td>
                      <td className="px-4 py-3">
                        <select
                          value={t.zoneId}
                          aria-label={`Zone for ${t.name}`}
                          onChange={(e) =>
                            assignTeamZone(t.id, e.target.value, adminSession?.displayName)
                          }
                          className="rounded-sm border border-white/15 bg-[#080D18] px-2.5 py-1.5 text-xs text-white focus:border-[#00D9F5] focus:outline-none"
                        >
                          {zones.map((z) => (
                            <option key={z.id} value={z.id}>
                              {z.name}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-4 py-3">
                        {revealSealed ? (
                          <StatusBadge variant={roleMeta.badgeVariant}>{roleMeta.label}</StatusBadge>
                        ) : (
                          <StatusBadge variant="muted">SEALED</StatusBadge>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge variant={t.isEjected || t.isDisqualified ? 'danger' : 'success'}>
                          {t.status}
                        </StatusBadge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </HudPanel>
      </div>

      {/* Print-Only Ink-Friendly Sheet */}
      {printMode && (
        <div className="print-surface hidden print:block p-6 text-slate-900 bg-white">
          <h1 className="text-2xl font-bold mb-1">
            {printMode === 'sealed' ? 'SEALED ROLE LIST — CONFIDENTIAL' : 'TEAM ASSIGNMENT CARDS'}
          </h1>
          <p className="text-xs text-slate-600 mb-5">
            Generated for event staff • Last assigned: {rolesAssignedAt}
          </p>
          <div className="grid grid-cols-2 gap-3">
            {teams.map((t) => (
              <div key={t.id} className="border border-slate-400 p-3 rounded print-avoid-break">
                <p className="font-bold text-sm">
                  {t.name} ({t.callsign})
                </p>
                <p className="text-xs text-slate-700">Zone: {t.zoneName}</p>
                <p className="text-xs text-slate-600">Members: {t.members.join(', ')}</p>
                {printMode === 'sealed' && (
                  <p className="mt-1.5 text-xs font-bold uppercase border-t border-slate-300 pt-1">
                    Role: {t.role}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <ConfirmModal
        open={confirmShuffle}
        onClose={() => setConfirmShuffle(false)}
        title="Run Role Assignment?"
        variant="danger"
        confirmLabel="Reassign Roles"
        message="This executes a new simulated balanced role draw across all five zones. Existing sealed role printouts will become outdated."
        onConfirm={() => runRoleAssignment(adminSession?.displayName)}
      />
    </div>
  );
}
