import React, { useState } from 'react';
import { Ghost } from 'lucide-react';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { api } from '@/services/liveApi';

export const GhostWhisperBox: React.FC<{
  toast: (msg: string, tone?: 'ok' | 'err', title?: string) => void;
}> = ({ toast }) => {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);

  const words = text.trim() ? text.trim().split(/\s+/).length : 0;

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim() || words > 10 || busy) return;
    setBusy(true);
    try {
      await api('/api/whisper', { method: 'POST', body: { text } });
      toast('Whisper queued for anonymous moderator screening', 'ok');
      setText('');
    } catch (err: any) {
      toast(err?.message || 'Whisper rejected', 'err');
    } finally {
      setBusy(false);
    }
  };

  return (
    <HudPanel tone="default" className="border-violet-400/50 p-5">
      <div className="flex items-center justify-between gap-2">
        <div className="font-heading flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-violet-300">
          <Ghost className="h-4 w-4" />
          Ghost Whisper
        </div>
        <StatusBadge label="1 per round · max 10 words" tone="waiting" />
      </div>
      <p className="mt-1.5 text-xs text-[#94A3B8]">
        Submit a brief clue (up to 10 words). Moderators screen and publish eligible whispers anonymously alongside the round clue.
      </p>
      <form onSubmit={send} className="mt-3 flex flex-wrap items-center gap-2">
        <input
          type="text"
          aria-label="Whisper"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ten words for the living…"
          className="min-w-48 flex-1 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3.5 py-2 text-xs text-[#E2E8F0] ring-1 ring-inset ring-violet-500/40"
        />
        <span className={`font-mono text-xs ${words > 10 ? 'text-[#FF6B6B]' : 'text-[#94A3B8]'}`}>{words}/10</span>
        <TacticalButton type="submit" variant="ghost" size="sm" disabled={busy || !words || words > 10}>
          {busy ? 'Sending…' : 'Send Whisper'}
        </TacticalButton>
      </form>
    </HudPanel>
  );
};
