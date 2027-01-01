import React, { useState } from 'react';
import { Download, FileSpreadsheet, CheckCircle2, ClipboardList, Vote } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { eventService } from '../../services/eventService';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { StatusBadge } from '../../components/common/StatusBadge';

export function ExportsPage() {
  const { teams, voteRecords, activityLog, addToast, logActivity } = useEvent();
  const { adminSession } = useAuth();
  const [history, setHistory] = useState([]);

  const runExport = (type) => {
    let result;
    if (type === 'scores') result = eventService.exportScoresCsv(teams);
    else if (type === 'votes') result = eventService.exportVotesCsv(voteRecords);
    else result = eventService.exportAuditLogCsv(activityLog);

    const record = {
      id: `${type}-${Date.now()}`,
      type: type.toUpperCase(),
      filename: result.filename,
      rowCount: result.rowCount,
      at: new Date().toTimeString().slice(0, 8),
    };
    setHistory((prev) => [record, ...prev]);
    logActivity(
      adminSession?.displayName || 'Admin',
      'CSV_EXPORT',
      `Exported ${result.filename} (${result.rowCount} rows).`
    );
    addToast(`Downloaded ${result.filename} (${result.rowCount} rows).`, 'success', 'Export Ready');
  };

  const exports = [
    {
      id: 'scores',
      title: 'Scores CSV',
      desc: 'Sanitized rankings, zones, total points, completed tasks, and statuses (no private role columns).',
      rows: teams.length,
      icon: FileSpreadsheet,
      variant: 'solidCyan',
    },
    {
      id: 'votes',
      title: 'Votes CSV',
      desc: 'Round-by-round voting ledger including zone, voter team, suspect target, module, and window.',
      rows: voteRecords.length,
      icon: Vote,
      variant: 'solidGold',
    },
    {
      id: 'audit',
      title: 'Audit Log CSV',
      desc: 'Chronological operational log of round actions, clue approvals, rulings, and score adjustments.',
      rows: activityLog.length,
      icon: ClipboardList,
      variant: 'solidDanger',
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Archival & Offline Backups"
        title="Data Exports"
        subtitle="Generate real downloadable CSV files directly from the temporary frontend event dataset."
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mb-6">
        {exports.map((exp) => {
          const Icon = exp.icon;
          return (
            <HudPanel key={exp.id} className="p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex h-11 w-11 items-center justify-center rounded-sm border border-white/15 bg-white/[0.04] text-[#00D9F5]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <StatusBadge variant="muted">{exp.rows} rows</StatusBadge>
                </div>
                <h2 className="font-display-italic text-2xl text-white mb-2">{exp.title}</h2>
                <p className="text-xs text-slate-300 leading-relaxed mb-6">{exp.desc}</p>
              </div>
              <NeonButton
                variant={exp.variant}
                size="md"
                className="w-full"
                onClick={() => runExport(exp.id)}
                sfx="approve"
              >
                <Download className="h-4 w-4" /> Download {exp.title}
              </NeonButton>
            </HudPanel>
          );
        })}
      </div>

      {history.length > 0 && (
        <HudPanel className="p-5">
          <h3 className="font-hud text-xs font-bold uppercase tracking-wider text-white mb-3">
            Session Download History
          </h3>
          <div className="space-y-2">
            {history.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-emerald-400/30 bg-emerald-500/8 px-3.5 py-2.5 text-xs"
              >
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span className="font-mono-hud text-white">{item.filename}</span>
                  <StatusBadge variant="success">{item.rowCount} rows</StatusBadge>
                </div>
                <span className="font-mono-hud text-slate-400">{item.at}</span>
              </div>
            ))}
          </div>
        </HudPanel>
      )}
    </div>
  );
}
