import React from 'react';
import { Lock, RadioTower } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';

export function BackChannelReader() {
  const { moderatorSession } = useAuth();
  const { backChannel } = useEvent();

  // Strictly filtered to assigned zone; read-only view with no compose/edit controls.
  const messages = backChannel.filter((m) => m.zoneId === moderatorSession?.zoneId);

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Passive Relay Monitor`}
        title="Back Channel Reader"
        subtitle="Read-only feed of allied messages inside your assigned zone. Sending and editing are permanently disabled on this view."
        actions={
          <StatusBadge variant="muted">
            <Lock className="h-3 w-3" /> Read-Only Access
          </StatusBadge>
        }
      />

      <HudPanel className="overflow-hidden">
        <div className="border-b border-white/10 bg-[#080D18]/90 px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-hud text-xs uppercase tracking-wider text-[#00D9F5]">
            <RadioTower className="h-4 w-4" />
            <span>{moderatorSession?.zoneCode} Allied History ({messages.length} records)</span>
          </div>
          <span className="font-mono-hud text-[11px] text-slate-500">NO WRITE CONTROLS</span>
        </div>

        {messages.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            No allied back-channel messages recorded in {moderatorSession?.zoneName}.
          </div>
        ) : (
          <div className="divide-y divide-white/[0.06]">
            {messages.map((msg) => (
              <article key={msg.id} className="px-5 py-4 hover:bg-white/[0.02] transition-colors">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-2">
                    <span className="font-hud text-xs font-bold uppercase tracking-wider text-[#5CE8FA]">
                      {msg.sender}
                    </span>
                    <StatusBadge variant="cyan">{msg.channel}</StatusBadge>
                  </div>
                  <span className="font-mono-hud text-[11px] text-slate-400">{msg.timestamp}</span>
                </div>
                <p className="text-sm text-slate-200 leading-relaxed">{msg.text}</p>
              </article>
            ))}
          </div>
        )}

        <div className="border-t border-white/10 bg-[#080D18]/75 px-4 py-2.5 flex items-center gap-2 text-[11px] text-slate-400">
          <Lock className="h-3.5 w-3.5 text-slate-500 shrink-0" />
          <span>Back-channel reader is passive. Moderators cannot inject, edit, or delete messages here.</span>
        </div>
      </HudPanel>
    </div>
  );
}
