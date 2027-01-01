import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Shield,
  Tv,
  Sparkles,
  Printer,
  Timer,
  PlaySquare,
  Trophy,
  ChevronRight,
} from 'lucide-react';
import { EVENT_META } from '../../data/mockData';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { SoundToggle } from '../../components/common/SoundToggle';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';
import { DemoNotice } from '../../components/common/DemoNotice';
import { formatTimeMMSS } from '../../utils/formatters';

export function EntryPage() {
  const { roundState } = useEvent();
  const { playSfx } = useSound();

  return (
    <div className="relative min-h-screen flex flex-col bg-[#050811] overflow-x-hidden">
      {/* Exact spaceship observation corridor backdrop */}
      <div
        className="pointer-events-none fixed inset-0 z-0 spaceship-backdrop"
        aria-hidden="true"
      />
      {/* Subtle readability vignette keeping left red / right cyan crewmates crisp */}
      <div
        className="pointer-events-none fixed inset-0 z-0"
        style={{
          background:
            'radial-gradient(ellipse 48% 52% at 50% 48%, rgba(5,8,17,0.62) 0%, rgba(5,8,17,0.22) 65%, rgba(5,8,17,0.5) 100%), linear-gradient(180deg, rgba(5,8,17,0.55) 0%, transparent 18%, transparent 80%, rgba(5,8,17,0.78) 100%)',
        }}
        aria-hidden="true"
      />

      {/* Top Reference-Matched Header Bar */}
      <header className="relative z-20 border-b border-white/[0.08] bg-[#060913]/82 backdrop-blur-md">
        <div className="mx-auto max-w-[1440px] px-5 sm:px-8 h-16 flex items-center justify-between gap-4">
          {/* Left Branding matching reference */}
          <Link to="/control" className="flex items-center gap-3 shrink-0">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border-2 border-[#FF3B3E]/85 bg-[#1C080B] shadow-[0_0_16px_rgba(255,52,62,0.5)]">
              <CrewmateGlyph color="#FF3B3E" size={22} />
            </div>
            <div className="leading-none">
              <p className="font-display-italic text-xl sm:text-2xl tracking-wide text-white">
                AMONG <span className="text-[#FF3B3E]">US</span>
              </p>
              <p className="font-hud text-[9px] font-semibold uppercase tracking-[0.22em] text-[#00D9F5] mt-0.5">
                CODE. CONFUSE. DETECT
              </p>
            </div>
          </Link>

          {/* Center Minimal Navigation (existing dedicated routes only) */}
          <nav className="hidden lg:flex items-center gap-6 font-hud text-xs font-medium tracking-wider text-slate-300">
            <Link
              to="/control"
              onClick={() => playSfx('navigate')}
              className="text-white hover:text-[#00D9F5] transition-colors"
            >
              Home
            </Link>
            <Link
              to="/control/projector"
              onClick={() => playSfx('navigate')}
              className="hover:text-[#00D9F5] transition-colors"
            >
              Projector
            </Link>
            <Link
              to="/control/finale/reveal"
              onClick={() => playSfx('navigate')}
              className="hover:text-[#00D9F5] transition-colors"
            >
              Reveal
            </Link>
            <Link
              to="/control/finale/replay"
              onClick={() => playSfx('navigate')}
              className="hover:text-[#00D9F5] transition-colors"
            >
              Replay
            </Link>
            <Link
              to="/control/finale/results"
              onClick={() => playSfx('navigate')}
              className="hover:text-[#00D9F5] transition-colors"
            >
              Results
            </Link>
          </nav>

          {/* Right Audio Pill + ADMIN DECK Pill matching reference */}
          <div className="flex items-center gap-3 shrink-0">
            <SoundToggle />
            <Link
              to="/control/admin/login"
              onClick={() => playSfx('navigate')}
              className="font-hud inline-flex items-center gap-2 rounded-full border border-white/20 bg-[#0D1320]/90 px-4 py-1.5 text-xs font-semibold uppercase tracking-wider text-white hover:border-[#FF3B3E]/70 hover:shadow-[0_0_18px_rgba(255,52,62,0.3)] transition-all"
            >
              <Shield className="h-3.5 w-3.5 text-[#FF3B3E]" />
              <span>Admin Deck</span>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Centered Hero matching reference proportions & positioning */}
      <main className="relative z-10 flex-1 flex flex-col items-center justify-center px-5 py-12 text-center">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
          className="flex flex-col items-center max-w-3xl mx-auto"
        >
          {/* Technical Event Pill Badge */}
          <div className="inline-flex items-center gap-2.5 rounded-full border border-white/20 bg-[#0B1220]/78 px-4 py-1.5 mb-5 backdrop-blur-md shadow-[0_6px_20px_rgba(0,0,0,0.45)]">
            <span className="h-2 w-2 rounded-full bg-[#FF3B3E] shadow-[0_0_8px_#FF3B3E] animate-pulse" />
            <span className="font-hud text-[11px] font-semibold uppercase tracking-[0.26em] text-slate-100">
              Technical Event
            </span>
          </div>

          {/* Hero Title matching reference split white / red italic style */}
          <h1
            className="font-display-italic text-[clamp(3.6rem,9.5vw,7.4rem)] leading-[0.88] tracking-wide text-white select-none"
            style={{ textShadow: '0 8px 34px rgba(0, 0, 0, 0.78)' }}
          >
            AMONG{' '}
            <span
              className="text-[#FF3B3E]"
              style={{ textShadow: '0 0 32px rgba(255, 52, 62, 0.48), 0 8px 28px rgba(0, 0, 0, 0.78)' }}
            >
              US
            </span>
          </h1>
          <span className="sr-only">{EVENT_META.title}</span>

          {/* Tagline with red left slashes & cyan right slashes */}
          <p className="mt-4 mb-8 font-hud text-base sm:text-xl font-semibold tracking-wider text-white drop-shadow-[0_2px_10px_rgba(0,0,0,0.9)]">
            <span className="text-[#FF3B3E] mr-2 font-bold">///</span>
            Code. Confuse. Detect.
            <span className="text-[#00D9F5] ml-2 font-bold">///</span>
          </p>

          {/* Two Primary Side-by-Side Reference Buttons */}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 w-full sm:w-auto mb-6">
            <Link
              to="/control/moderator/login"
              onClick={() => playSfx('navigate')}
              className="ref-btn-red font-hud inline-flex items-center justify-center gap-2 rounded-xl px-8 py-4 text-base sm:text-lg font-bold uppercase tracking-wider text-white transition-all duration-200 hover:-translate-y-0.5 w-full sm:w-auto min-w-[230px]"
            >
              <span>Moderator Access</span>
              <ChevronRight className="h-5 w-5" />
            </Link>

            <Link
              to="/control/admin/login"
              onClick={() => playSfx('navigate')}
              className="ref-btn-cyan font-hud inline-flex items-center justify-center gap-2 rounded-xl px-8 py-4 text-base sm:text-lg font-bold uppercase tracking-wider text-[#00D9F5] transition-all duration-200 hover:-translate-y-0.5 w-full sm:w-auto min-w-[230px]"
            >
              <span>Admin Access</span>
            </Link>
          </div>

          {/* Subtle translucent pill links for existing dedicated routes */}
          <div className="flex flex-wrap items-center justify-center gap-2 max-w-2xl">
            {[
              { to: '/control/projector', label: 'Global Projector', icon: Tv, tone: 'border-[#00D9F5]/40 text-[#5CE8FA] hover:border-[#00D9F5] hover:bg-[#00D9F5]/12' },
              { to: '/control/finale/reveal', label: 'Reveal Wall', icon: Sparkles, tone: 'border-[#00D9F5]/35 text-[#5CE8FA] hover:border-[#00D9F5] hover:bg-[#00D9F5]/12' },
              { to: '/control/finale/replay', label: 'Sabotage Replay', icon: PlaySquare, tone: 'border-[#FF3B3E]/40 text-[#FF858B] hover:border-[#FF3B3E] hover:bg-[#FF3B3E]/12' },
              { to: '/control/finale/results', label: 'Final Results', icon: Trophy, tone: 'border-[#FF3B3E]/35 text-[#FF858B] hover:border-[#FF3B3E] hover:bg-[#FF3B3E]/12' },
              { to: '/control/print/ballots', label: 'Paper Ballots', icon: Printer, tone: 'border-white/20 text-slate-200 hover:border-[#00D9F5]/60 hover:text-white' },
              { to: '/control/print/scripts', label: 'Mod Script', icon: Printer, tone: 'border-white/20 text-slate-200 hover:border-[#00D9F5]/60 hover:text-white' },
              { to: '/control/print/certificates', label: 'Certificates', icon: Printer, tone: 'border-white/20 text-slate-200 hover:border-[#00D9F5]/60 hover:text-white' },
              { to: '/control/countdown', label: 'MC Countdown', icon: Timer, tone: 'border-[#00D9F5]/35 text-[#5CE8FA] hover:border-[#00D9F5] hover:bg-[#00D9F5]/12' },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => playSfx('navigate')}
                  className={`font-hud inline-flex items-center gap-1.5 rounded-full border bg-[#07101C]/82 px-3 py-1 text-[11px] font-medium tracking-wider backdrop-blur-md transition-all ${item.tone}`}
                >
                  <Icon className="h-3 w-3" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </motion.div>
      </main>

      {/* Bottom slim dark status strip matching reference bottom pill aesthetic */}
      <footer className="relative z-10 px-5 sm:px-8 py-3 flex flex-wrap items-center justify-between gap-2">
        <div className="rounded-full border border-white/15 bg-[#060913]/85 backdrop-blur-md px-3.5 py-1 text-[11px] font-hud text-slate-300 inline-flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-[#00D9F5]" />
          <span>{EVENT_META.title}</span>
          <span className="text-slate-600">•</span>
          <span className="font-mono-hud text-[#00D9F5]">
            R{roundState.number} {formatTimeMMSS(roundState.secondsLeft)}
          </span>
        </div>
        <DemoNotice label="Frontend simulation • Mock login & sample data only" className="rounded-full" />
      </footer>
    </div>
  );
}
