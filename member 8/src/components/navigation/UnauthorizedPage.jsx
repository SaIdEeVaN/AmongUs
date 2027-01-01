import React from 'react';
import { Link } from 'react-router-dom';
import { Lock, ArrowLeft } from 'lucide-react';
import { HudPanel } from '../common/HudPanel';
import { NeonButton } from '../common/NeonButton';

export function UnauthorizedPage({
  reason = 'You do not have clearance for this operational section.',
  backTo = '/control',
  backLabel = 'Return to Entry',
}) {
  return (
    <div className="flex items-center justify-center py-12 px-4">
      <HudPanel variant="danger" className="max-w-lg w-full p-8 text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-sm border border-[#FF343E]/55 bg-[#FF343E]/15 text-[#FF343E]">
          <Lock className="h-7 w-7" />
        </div>
        <p className="font-mono-hud text-xs tracking-[0.22em] text-[#FF6B72] mb-1">ACCESS RESTRICTED</p>
        <h2 className="font-display-italic text-3xl text-white mb-2">Clearance Required</h2>
        <p className="text-sm text-slate-300 leading-relaxed mb-6">{reason}</p>
        <Link to={backTo}>
          <NeonButton variant="cyan" size="md">
            <ArrowLeft className="h-4 w-4" />
            {backLabel}
          </NeonButton>
        </Link>
      </HudPanel>
    </div>
  );
}
