import React, { useState } from 'react';
import { Search } from 'lucide-react';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { api } from '@/services/liveApi';

const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports'];

export const DetectiveTerminal: React.FC<{
  toast: (msg: string, tone?: 'ok' | 'err', title?: string) => void;
}> = ({ toast }) => {
  const [answer, setAnswer] = useState<{ module: string; answer: boolean } | null>(null);
  const [busy, setBusy] = useState('');

  const ask = async (module: string) => {
    setBusy(module);
    try {
      const res = await api<{ module: string; answer: boolean }>('/api/role/detective', {
        method: 'POST',
        body: { module },
      });
      setAnswer(res);
    } catch (e: any) {
      toast(e?.message || 'Detective query failed', 'err');
    } finally {
      setBusy('');
    }
  };

  return (
    <HudPanel tone="cyan" className="p-5">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-violet-300">
        <Search className="h-4 w-4" />
        Detective Private Scan (Once Per Round)
      </div>
      <p className="mt-1.5 text-xs text-[#94A3B8]">
        Ask the server privately: &ldquo;Was a sabotage dropped in module X this round?&rdquo; Keep the answer private, share it, or bluff.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {MODULES.map((m) => (
          <TacticalButton key={m} variant="ghost" size="sm" disabled={Boolean(busy)} onClick={() => void ask(m)}>
            {busy === m ? 'Scanning…' : m}
          </TacticalButton>
        ))}
      </div>
      {answer && (
        <div className="mt-4 rounded-xl border-2 border-violet-400/50 bg-violet-950/35 px-4 py-3 text-sm font-bold">
          <span className="capitalize text-[#E2E8F0]">{answer.module}: </span>
          <span className={answer.answer ? 'text-[#FF6B6B]' : 'text-emerald-400'}>
            {answer.answer ? 'YES — a sabotage dropped in this module' : 'NO sabotage recorded in this module'}
          </span>
        </div>
      )}
    </HudPanel>
  );
};
