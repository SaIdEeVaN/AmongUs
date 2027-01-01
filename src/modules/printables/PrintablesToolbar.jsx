import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowLeft, Printer } from 'lucide-react';
import { NeonButton } from '../../components/common/NeonButton';
import { SoundToggle } from '../../components/common/SoundToggle';

const PRINT_LINKS = [
  { to: '/control/print/ballots', label: 'Paper Ballots' },
  { to: '/control/print/scripts', label: 'Mod Script' },
  { to: '/control/print/certificates', label: 'Certificates' },
  { to: '/control/countdown', label: 'MC Countdown' },
];

export function PrintablesToolbar({ title, showPrint = true, onPrint }) {
  const { pathname } = useLocation();

  return (
    <header className="no-print sticky top-0 z-30 border-b border-[#00D9F5]/20 bg-[#080D18]/92 backdrop-blur-md px-5 py-3">
      <div className="mx-auto max-w-6xl flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/control"
            className="font-hud inline-flex items-center gap-1.5 text-xs uppercase tracking-wider text-slate-300 hover:text-[#00D9F5]"
          >
            <ArrowLeft className="h-4 w-4" /> Staff Entry
          </Link>
          <span className="text-slate-600">|</span>
          <span className="font-display-italic text-xl text-white">{title}</span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="hidden md:flex items-center gap-1 rounded-sm border border-white/10 bg-[#0B1120] p-0.5">
            {PRINT_LINKS.map((l) => (
              <Link
                key={l.to}
                to={l.to}
                className={`font-hud rounded-sm px-2.5 py-1 text-[11px] uppercase tracking-wider transition-colors ${
                  pathname === l.to
                    ? 'bg-[#00D9F5]/18 text-[#00D9F5]'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {l.label}
              </Link>
            ))}
          </div>
          <SoundToggle compact />
          {showPrint && (
            <NeonButton
              variant="solidCyan"
              size="sm"
              onClick={onPrint || (() => window.print())}
            >
              <Printer className="h-3.5 w-3.5" /> Print / Save PDF
            </NeonButton>
          )}
        </div>
      </div>
    </header>
  );
}
