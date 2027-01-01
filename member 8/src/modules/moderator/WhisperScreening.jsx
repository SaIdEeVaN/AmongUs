import React, { useState } from 'react';
import { Check, Trash2, Ghost } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

export function WhisperScreening() {
  const { moderatorSession } = useAuth();
  const { whispers, reviewWhisper } = useEvent();
  const [filter, setFilter] = useState('all');

  const zoneWhispers = whispers.filter((wh) => wh.zoneId === moderatorSession?.zoneId);
  const visible = filter === 'all' ? zoneWhispers : zoneWhispers.filter((wh) => wh.status === filter);

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Moderation Queue`}
        title="Whisper Screening"
        subtitle="Screen ghost-whisper submissions before allowing delivery. Filter by pending, approved, or dropped state."
        actions={
          <div className="flex flex-wrap gap-1.5">
            {['all', 'pending', 'approved', 'dropped'].map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`font-hud rounded-sm border px-3 py-1.5 text-xs uppercase tracking-wider cursor-pointer transition-colors ${
                  filter === tab
                    ? 'border-[#00D9F5] bg-[#00D9F5]/16 text-[#00D9F5]'
                    : 'border-white/10 bg-[#0B1120] text-slate-400 hover:text-white'
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        }
      />

      {visible.length === 0 ? (
        <HudPanel className="p-8 text-center text-sm text-slate-400">
          No ghost whispers matching "{filter}" in {moderatorSession?.zoneName}.
        </HudPanel>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {visible.map((wh) => (
            <HudPanel key={wh.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-sm border border-[#00D9F5]/30 bg-[#00D9F5]/10 text-[#00D9F5]">
                    <Ghost className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono-hud text-xs font-bold text-white">{wh.id}</span>
                      <StatusBadge
                        variant={
                          wh.status === 'approved' ? 'success' : wh.status === 'dropped' ? 'danger' : 'warning'
                        }
                      >
                        {wh.status}
                      </StatusBadge>
                    </div>
                    <p className="text-[11px] text-slate-400">
                      Submitted by {wh.fromTeam} • {wh.submittedAt}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <NeonButton
                    variant="danger"
                    size="sm"
                    disabled={wh.status === 'dropped'}
                    sfx="reject"
                    onClick={() =>
                      reviewWhisper(wh.id, 'dropped', moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Drop
                  </NeonButton>
                  <NeonButton
                    variant="emerald"
                    size="sm"
                    disabled={wh.status === 'approved'}
                    sfx="approve"
                    onClick={() =>
                      reviewWhisper(wh.id, 'approved', moderatorSession.zoneName, moderatorSession.displayName)
                    }
                  >
                    <Check className="h-3.5 w-3.5" /> Approve
                  </NeonButton>
                </div>
              </div>

              <div className="rounded-sm border border-white/10 bg-[#080D18]/85 px-4 py-3 text-sm text-slate-200 leading-relaxed">
                “{wh.content}”
              </div>
            </HudPanel>
          ))}
        </div>
      )}
    </div>
  );
}
