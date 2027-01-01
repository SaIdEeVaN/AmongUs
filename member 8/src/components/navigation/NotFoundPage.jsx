import React from 'react';
import { Link } from 'react-router-dom';
import { Compass, ArrowLeft } from 'lucide-react';
import { HudPanel } from '../common/HudPanel';
import { NeonButton } from '../common/NeonButton';
import { StarfieldBackground } from '../animations/StarfieldBackground';

export function NotFoundPage() {
  return (
    <div className="relative min-h-screen flex items-center justify-center p-6">
      <StarfieldBackground />
      <HudPanel variant="danger" className="relative z-10 max-w-md w-full p-8 text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-sm border border-[#FF343E]/50 bg-[#FF343E]/15 text-[#FF343E]">
          <Compass className="h-7 w-7" />
        </div>
        <p className="font-mono-hud text-xs tracking-[0.25em] text-[#FF6B72] mb-1">ERROR 404 • SECTOR UNMAPPED</p>
        <h1 className="font-display-italic text-4xl text-white mb-2">Airlock Not Found</h1>
        <p className="text-sm text-slate-400 mb-6">
          The requested command route does not exist on this orbital console.
        </p>
        <Link to="/control">
          <NeonButton variant="solidCyan" size="md">
            <ArrowLeft className="h-4 w-4" />
            Return to Staff Entry
          </NeonButton>
        </Link>
      </HudPanel>
    </div>
  );
}
