import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Compass,
  RotateCcw,
  Shield,
  Bug,
  Eye,
  Sliders,
  ChevronUp,
  ChevronDown,
  FlaskConical,
} from 'lucide-react';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { APP_ROUTES } from '@/data/routes';

/**
 * Floating developer & reviewer navigator allowing instant switching across all 13 screens,
 * Crewmate/Impostor/Spectator/Admin personas, and localStorage demo reset.
 */
export const DemoControlBar: React.FC = () => {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const {
    currentTeam,
    effectiveRole,
    isAdmin,
    isSpectator,
    currentRound,
    setDemoPersona,
    resetDemo,
  } = useGame();
  const { playSfx } = useSound();

  const currentScreen = APP_ROUTES.find((r) => r.path === location.pathname);

  const activePersonaLabel = isAdmin
    ? 'Admin'
    : isSpectator
      ? 'Spectator'
      : effectiveRole === 'impostor'
        ? 'Impostor'
        : 'Crewmate';

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col items-end gap-2">
      {open && (
        <div className="w-[340px] max-w-[calc(100vw-2rem)] rounded-xl border border-[#324261] bg-[#0B0F1A]/95 p-4 shadow-[0_20px_50px_rgba(0,0,0,0.85)] backdrop-blur-md">
          <div className="flex items-center justify-between border-b border-[#243047] pb-2.5">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-[#00E5FF]" />
              <span className="font-heading text-xs font-bold uppercase tracking-wider text-[#E2E8F0]">
                Demo Mode & Screen Navigator
              </span>
            </div>
            <span className="rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-300">
              Simulated
            </span>
          </div>

          {/* Persona Quick Switcher */}
          <div className="mt-3">
            <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-[#94A3B8]">
              Switch Active Perspective ({currentTeam.id} · R{currentRound})
            </div>
            <div className="grid grid-cols-4 gap-1.5">
              <button
                type="button"
                onClick={() => setDemoPersona('crewmate')}
                className={`flex cursor-pointer flex-col items-center gap-1 rounded border px-2 py-1.5 text-[10px] font-semibold uppercase transition ${
                  !isAdmin && !isSpectator && effectiveRole === 'crewmate'
                    ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#00E5FF]'
                    : 'border-[#243047] bg-[#151C2B] text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <Shield className="h-3.5 w-3.5" />
                Crew
              </button>
              <button
                type="button"
                onClick={() => setDemoPersona('impostor')}
                className={`flex cursor-pointer flex-col items-center gap-1 rounded border px-2 py-1.5 text-[10px] font-semibold uppercase transition ${
                  !isAdmin && !isSpectator && effectiveRole === 'impostor'
                    ? 'border-[#FF3B3B] bg-[#FF3B3B]/15 text-[#FF3B3B]'
                    : 'border-[#243047] bg-[#151C2B] text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <Bug className="h-3.5 w-3.5" />
                Impostor
              </button>
              <button
                type="button"
                onClick={() => setDemoPersona('spectator')}
                className={`flex cursor-pointer flex-col items-center gap-1 rounded border px-2 py-1.5 text-[10px] font-semibold uppercase transition ${
                  !isAdmin && isSpectator
                    ? 'border-amber-400 bg-amber-400/15 text-amber-300'
                    : 'border-[#243047] bg-[#151C2B] text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <Eye className="h-3.5 w-3.5" />
                Spectator
              </button>
              <button
                type="button"
                onClick={() => {
                  setDemoPersona('admin');
                  navigate('/admin');
                }}
                className={`flex cursor-pointer flex-col items-center gap-1 rounded border px-2 py-1.5 text-[10px] font-semibold uppercase transition ${
                  isAdmin
                    ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#00E5FF]'
                    : 'border-[#243047] bg-[#151C2B] text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <Sliders className="h-3.5 w-3.5" />
                Admin
              </button>
            </div>
          </div>

          {/* 13 Screen Directory */}
          <div className="mt-3">
            <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-[#94A3B8]">
              Jump to Screen (01–13)
            </div>
            <div className="grid max-h-56 grid-cols-1 gap-1 overflow-y-auto pr-1">
              {APP_ROUTES.map((route) => {
                const active = location.pathname === route.path;
                return (
                  <button
                    key={route.id}
                    type="button"
                    onClick={() => {
                      if (route.id === 'admin') setDemoPersona('admin');
                      navigate(route.path);
                    }}
                    className={`flex cursor-pointer items-center justify-between rounded border px-2.5 py-1.5 text-left text-xs transition ${
                      active
                        ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#E2E8F0]'
                        : 'border-[#243047]/80 bg-[#151C2B]/70 text-[#94A3B8] hover:border-[#324261] hover:text-[#E2E8F0]'
                    }`}
                  >
                    <span className="flex items-center gap-2 truncate">
                      <span className="font-heading text-[10px] font-bold text-[#FF3B3B]">
                        {route.code}
                      </span>
                      <span className="truncate">{route.title}</span>
                    </span>
                    <span className="ml-2 font-mono text-[10px] text-[#64748B]">{route.path}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="mt-3 flex items-center justify-between border-t border-[#243047] pt-2.5">
            <span className="text-[10px] text-[#64748B]">LocalStorage Prototype State</span>
            <button
              type="button"
              onClick={() => {
                resetDemo();
                navigate('/');
              }}
              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#FF3B3B]/45 bg-[#FF3B3B]/10 px-2.5 py-1 text-[10px] font-semibold uppercase text-[#FF6B6B] hover:bg-[#FF3B3B]/20"
            >
              <RotateCcw className="h-3 w-3" />
              Reset Demo
            </button>
          </div>
        </div>
      )}

      {/* Floating Toggle Pill */}
      <button
        type="button"
        onClick={() => {
          playSfx('click');
          setOpen((prev) => !prev);
        }}
        className="flex items-center gap-2.5 rounded-full border-2 border-[#070A12] bg-[#0E1424]/95 px-4 py-2 text-xs font-semibold text-[#E2E8F0] shadow-[0_4px_0_#070A12,0_10px_28px_rgba(0,0,0,0.75)] ring-1 ring-inset ring-[#324261] backdrop-blur-md transition hover:ring-[#00E5FF]"
      >
        <Compass className="h-4 w-4 text-[#00E5FF]" />
        <span className="font-heading tracking-wider">
          {currentScreen ? `Demo Nav · ${currentScreen.code} / 13` : 'Demo Nav (13)'}
        </span>
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] uppercase ${
            activePersonaLabel === 'Impostor'
              ? 'bg-[#FF3B3B]/20 text-[#FF6B6B]'
              : activePersonaLabel === 'Spectator'
                ? 'bg-amber-500/20 text-amber-300'
                : 'bg-[#00E5FF]/20 text-[#00E5FF]'
          }`}
        >
          {activePersonaLabel}
        </span>
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronUp className="h-3.5 w-3.5" />}
      </button>
    </div>
  );
};
