import React from 'react';
import { Link } from 'react-router-dom';
import { Terminal, Radio } from 'lucide-react';
import { AmongUsBrandMark } from '@/assets/icons/AmongUsBrandMark';
import { DEMO_MODE } from '@/config/runtimeMode';
import { APP_ROUTES } from '@/data/routes';

// Outside demo mode the directory leaves out the role reveals and the role-only and staff screens.
const FOOTER_ROUTES = DEMO_MODE
  ? APP_ROUTES
  : APP_ROUTES.filter(
      (r) => !['role-crewmate', 'role-impostor', 'sabotage', 'admin'].includes(r.id),
    );

export const Footer: React.FC = () => {
  return (
    <footer className="relative z-10 border-t border-[#243047]/80 bg-[#080B14]/92 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-3">
          {/* Brand */}
          <div>
            <div className="flex items-center gap-3">
              <AmongUsBrandMark className="h-8 w-8" />
              <span className="font-display text-2xl tracking-wider text-[#E2E8F0]">
                AMONG <span className="text-[#FF3B3B]">US</span>
              </span>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-[#94A3B8]">
              Code. Confuse. Detect. Dominate. A 5-round technical debugging and social-deduction
              competition across 5 isolated game zones.
            </p>
            <div className="mt-4 inline-flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#151C2B] px-3 py-1.5 text-xs font-semibold text-[#00E5FF] ring-1 ring-inset ring-[#243047]">
              <Radio className="h-3.5 w-3.5 text-[#FF3B3B]" />
              <span>Frontend Prototype v1.0 · {DEMO_MODE ? 'Local Demo Mode' : 'Sample Data'}</span>
            </div>
          </div>

          {/* 13 Screens Navigation Directory */}
          <div className="md:col-span-2">
            <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[#94A3B8]">
              <Terminal className="h-3.5 w-3.5 text-[#00E5FF]" />
              <span>Platform Screens ({FOOTER_ROUTES.length})</span>
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
              {FOOTER_ROUTES.map((route) => (
                <Link
                  key={route.id}
                  to={route.path}
                  className="group flex items-center gap-2 rounded border border-[#243047]/80 bg-[#151C2B]/60 px-2.5 py-1.5 text-xs text-[#94A3B8] transition-colors hover:border-[#00E5FF]/50 hover:text-[#E2E8F0]"
                >
                  <span className="font-heading text-[10px] font-bold text-[#FF3B3B]">
                    {route.code}
                  </span>
                  <span className="truncate">{route.title}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-center justify-between gap-3 border-t border-[#243047]/60 pt-6 text-center text-xs text-[#94A3B8] sm:flex-row">
          <p>AMONG US Technical Event Platform · 100–120 Participants · 5 Zones</p>
          <p>Bangers + Fredoka + Nunito Game UI · Mock Data Prototype</p>
        </div>
      </div>
    </footer>
  );
};
