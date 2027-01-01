import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Flame,
  Sparkles,
  Trophy,
  LayoutGrid,
  Maximize2,
  Minimize2,
  ShieldCheck,
  TrendingUp,
  TrendingDown,
  Minus,
  ArrowLeft,
} from 'lucide-react';
import { EVENT_META } from '../../data/mockData';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { sanitizeTextAgainstRoleLeak } from '../../services/privacyGuard';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { ScanLine } from '../../components/animations/ScanLine';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { SoundToggle } from '../../components/common/SoundToggle';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';
import { formatTimeMMSS } from '../../utils/formatters';

export function GlobalProjector() {
  const {
    roundState,
    activeChaosCard,
    publicLeaderboard,
    zoneLeaderboards,
    zones,
  } = useEvent();
  const { playSfx } = useSound();

  const [viewMode, setViewMode] = useState('overall'); // 'overall' | 'zones'
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const toggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      // Ignore fullscreen denial
    }
  };

  const safeChaosTitle = sanitizeTextAgainstRoleLeak(activeChaosCard.title);
  const safeChaosDesc = sanitizeTextAgainstRoleLeak(activeChaosCard.description);
  const safeAlertMessage = sanitizeTextAgainstRoleLeak(roundState.reactorAlert.message);

  return (
    <div
      className="relative min-h-screen flex flex-col bg-[#060A13] overflow-x-hidden"
      data-testid="projector-screen"
      data-privacy-mode="roles-masked"
    >
      <StarfieldBackground intensity="high" />
      <ScanLine color={roundState.reactorAlert.active ? '#FF343E' : '#00D9F5'} />

      {/* Reactor Meltdown Alert Overlay Banner */}
      <AnimatePresence>
        {roundState.reactorAlert.active && (
          <motion.div
            initial={{ opacity: 0, y: -32 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -32 }}
            transition={{ duration: 0.28 }}
            role="alert"
            className="relative z-30 border-b-2 border-[#FF343E] bg-[#2B0A0F]/95 px-6 py-4 animate-reactor-pulse"
          >
            <div className="mx-auto max-w-[1600px] flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <div className="flex h-12 w-12 items-center justify-center rounded-sm border border-[#FF343E] bg-[#FF343E]/25 text-[#FF343E]">
                  <Flame className="h-7 w-7 animate-pulse" />
                </div>
                <div>
                  <p className="font-display-italic text-2xl sm:text-3xl text-[#FF5E66] leading-none tracking-wider">
                    {roundState.reactorAlert.label}
                  </p>
                  <p className="text-sm text-red-100/90 mt-1">{safeAlertMessage}</p>
                </div>
              </div>
              <div className="flex items-center gap-3 rounded-sm border border-[#FF343E] bg-[#140508] px-5 py-2">
                <span className="font-hud text-xs uppercase tracking-widest text-[#FF858B]">
                  Countdown
                </span>
                <AnimatedDigits
                  value={formatTimeMMSS(roundState.reactorAlert.secondsLeft)}
                  className="text-4xl font-bold text-[#FF343E]"
                />
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Cinematic Event Header */}
      <header className="relative z-20 border-b border-[#00D9F5]/22 bg-[#080D18]/85 backdrop-blur-md px-6 py-4">
        <div className="mx-auto max-w-[1600px] flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-sm border border-[#00D9F5]/60 bg-[#00D9F5]/12 shadow-[0_0_24px_rgba(0,217,245,0.28)]">
              <CrewmateGlyph color="#00D9F5" size={30} />
            </div>
            <div>
              <h1 className="font-display-italic text-3xl sm:text-4xl text-white leading-none tracking-wide">
                <Link to="/control">{EVENT_META.title}</Link>
              </h1>
              <p className="font-hud text-xs uppercase tracking-[0.24em] text-[#00D9F5] mt-1">
                {EVENT_META.venue} • Public Command Display
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge variant="cyan">
              <ShieldCheck className="h-3.5 w-3.5" /> Public Safe View
            </StatusBadge>
            <StatusBadge
              variant={
                roundState.status === 'frozen'
                  ? 'danger'
                  : roundState.status === 'running'
                    ? 'success'
                    : 'gold'
              }
              pulse
            >
              {roundState.status === 'frozen'
                ? 'FROZEN'
                : roundState.status === 'running'
                  ? 'LIVE'
                  : 'STANDBY'}
            </StatusBadge>
            <SoundToggle compact />
            <button
              type="button"
              onClick={toggleFullscreen}
              aria-label={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
              className="rounded-sm border border-[#00D9F5]/30 bg-[#0B1120] p-2 text-[#00D9F5] hover:bg-[#00D9F5]/15 transition-colors cursor-pointer"
            >
              {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
            </button>
            <Link
              to="/control"
              className="font-hud hidden sm:inline-flex items-center gap-1 rounded-sm border border-white/15 bg-white/[0.03] px-2.5 py-1.5 text-[11px] uppercase tracking-wider text-slate-300 hover:text-white"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Exit
            </Link>
          </div>
        </div>
      </header>

      {/* Main Projector Grid */}
      <main className="relative z-10 flex-1 mx-auto w-full max-w-[1600px] px-6 py-6 grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Left Column: Round Clock + Chaos Card */}
        <section className="xl:col-span-4 flex flex-col gap-6">
          {/* Synchronized Round Display */}
          <HudPanel
            variant={roundState.status === 'frozen' ? 'danger' : 'default'}
            className="p-7 text-center"
          >
            <p className="font-hud text-xs font-bold uppercase tracking-[0.28em] text-[#00D9F5]">
              Round {roundState.number} • {roundState.phase}
            </p>
            <h2 className="font-display-italic text-3xl text-white mt-1 mb-5">
              {roundState.title}
            </h2>
            <div className="rounded-md border border-[#00D9F5]/30 bg-[#050911]/90 py-6 px-4 shadow-[inset_0_0_30px_rgba(0,217,245,0.08)]">
              <AnimatedDigits
                value={formatTimeMMSS(roundState.secondsLeft)}
                className={`text-6xl sm:text-7xl lg:text-[84px] font-bold leading-none tracking-wider ${
                  roundState.status === 'frozen'
                    ? 'text-[#FF343E]'
                    : 'text-[#00D9F5] drop-shadow-[0_0_24px_rgba(0,217,245,0.45)]'
                }`}
              />
            </div>
            <p className="font-mono-hud text-xs uppercase tracking-[0.2em] text-slate-400 mt-4">
              {roundState.status === 'frozen'
                ? 'Clock Halted by Command Override'
                : roundState.status === 'running'
                  ? 'Synchronized Live Mission Clock'
                  : 'Waiting for Round Clock Start'}
            </p>
          </HudPanel>

          {/* Active Chaos Card */}
          <HudPanel variant="gold" className="p-6 flex-1 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="font-hud text-xs font-bold uppercase tracking-[0.24em] text-[#F5C928] inline-flex items-center gap-2">
                  <Sparkles className="h-4 w-4" /> Active Chaos Card
                </span>
                <StatusBadge variant={activeChaosCard.severity === 'CRITICAL' ? 'danger' : 'gold'}>
                  {activeChaosCard.code} • {activeChaosCard.severity}
                </StatusBadge>
              </div>
              <motion.div
                key={activeChaosCard.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.35 }}
              >
                <h3 className="font-display-italic text-4xl text-[#F9DC6D] leading-tight mb-3">
                  {safeChaosTitle}
                </h3>
                <p className="text-base text-amber-50/90 leading-relaxed mb-4">
                  {safeChaosDesc}
                </p>
              </motion.div>
            </div>
            <div className="pt-3 border-t border-[#F5C928]/25 flex items-center justify-between text-xs font-mono-hud text-[#F9DC6D]">
              <span>{activeChaosCard.durationLabel}</span>
              <span>ALL 5 ZONES</span>
            </div>
          </HudPanel>
        </section>

        {/* Right Column: Overall / Five-Zone Leaderboard */}
        <section className="xl:col-span-8 flex flex-col">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="font-display-italic text-3xl text-white inline-flex items-center gap-2.5">
              <Trophy className="h-6 w-6 text-[#F5C928]" />
              {viewMode === 'overall' ? 'Global Standings' : 'Five-Zone Standings'}
            </h2>

            <div className="inline-flex rounded-sm border border-[#00D9F5]/30 bg-[#0B1120] p-1 gap-1">
              <button
                type="button"
                onClick={() => {
                  setViewMode('overall');
                  playSfx('click');
                }}
                className={`font-hud inline-flex items-center gap-1.5 rounded-sm px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider transition-all cursor-pointer ${
                  viewMode === 'overall'
                    ? 'bg-[#00D9F5] text-[#050911]'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                <Trophy className="h-3.5 w-3.5" /> Overall
              </button>
              <button
                type="button"
                onClick={() => {
                  setViewMode('zones');
                  playSfx('click');
                }}
                className={`font-hud inline-flex items-center gap-1.5 rounded-sm px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider transition-all cursor-pointer ${
                  viewMode === 'zones'
                    ? 'bg-[#00D9F5] text-[#050911]'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                <LayoutGrid className="h-3.5 w-3.5" /> Five Zones
              </button>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {viewMode === 'overall' ? (
              <motion.div
                key="overall-board"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }}
                className="flex-1"
              >
                <HudPanel className="overflow-hidden h-full">
                  <div className="divide-y divide-white/[0.06]">
                    {publicLeaderboard.slice(0, 12).map((team) => {
                      const delta = team.previousRank ? team.previousRank - team.rank : 0;
                      const isTop3 = team.rank <= 3;
                      return (
                        <motion.div
                          key={team.id}
                          layout
                          transition={{ type: 'spring', stiffness: 320, damping: 28 }}
                          className={`px-5 py-3.5 flex items-center justify-between gap-4 ${
                            team.rank === 1
                              ? 'bg-gradient-to-r from-[#F5C928]/14 via-transparent to-transparent'
                              : isTop3
                                ? 'bg-gradient-to-r from-[#00D9F5]/8 via-transparent to-transparent'
                                : ''
                          }`}
                        >
                          <div className="flex items-center gap-4 min-w-0">
                            <span
                              className={`font-display-italic text-3xl w-12 text-center leading-none ${
                                team.rank === 1
                                  ? 'text-[#F5C928]'
                                  : team.rank === 2
                                    ? 'text-slate-200'
                                    : team.rank === 3
                                      ? 'text-amber-500'
                                      : 'text-slate-500'
                              }`}
                            >
                              #{team.rank}
                            </span>

                            <div className="flex items-center justify-center w-6">
                              {delta > 0 ? (
                                <TrendingUp className="h-4 w-4 text-emerald-400" />
                              ) : delta < 0 ? (
                                <TrendingDown className="h-4 w-4 text-[#FF6B72]" />
                              ) : (
                                <Minus className="h-3.5 w-3.5 text-slate-600" />
                              )}
                            </div>

                            <CrewmateGlyph color={team.color} size={30} className="shrink-0" />

                            <div className="min-w-0">
                              <p className="font-hud text-lg sm:text-xl font-bold text-white truncate leading-tight">
                                {team.name}
                              </p>
                              <p className="font-mono-hud text-xs text-slate-400">
                                {team.zoneName} • {team.tasksCompleted} tasks cleared
                              </p>
                            </div>
                          </div>

                          <div className="flex items-center gap-4 shrink-0">
                            {team.status !== 'Active' && (
                              <StatusBadge variant="danger">{team.status}</StatusBadge>
                            )}
                            <span
                              className={`font-mono-hud text-2xl sm:text-3xl font-bold ${
                                isTop3 ? 'text-[#F9DC6D]' : 'text-[#00D9F5]'
                              }`}
                            >
                              {team.score}
                            </span>
                          </div>
                        </motion.div>
                      );
                    })}
                  </div>
                </HudPanel>
              </motion.div>
            ) : (
              <motion.div
                key="zones-board"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }}
                className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
              >
                {zones.map((zone) => {
                  const list = zoneLeaderboards[zone.id] || [];
                  return (
                    <HudPanel key={zone.id} className="p-5 flex flex-col">
                      <div className="flex items-center justify-between pb-3 mb-3 border-b border-white/10">
                        <div>
                          <p className="font-mono-hud text-[10px] uppercase tracking-widest text-[#00D9F5]">
                            {zone.code}
                          </p>
                          <h3 className="font-display-italic text-2xl text-white leading-tight">
                            {zone.name}
                          </h3>
                        </div>
                        <span className="text-[11px] font-hud text-slate-400">{zone.deck}</span>
                      </div>

                      <div className="space-y-2.5 flex-1">
                        {list.map((team) => (
                          <div
                            key={team.id}
                            className="flex items-center justify-between gap-2 rounded-sm border border-white/[0.06] bg-[#080D18]/80 px-3 py-2"
                          >
                            <div className="flex items-center gap-2.5 min-w-0">
                              <span className="font-mono-hud text-xs font-bold text-[#F5C928] w-5">
                                #{team.rank}
                              </span>
                              <CrewmateGlyph color={team.color} size={20} className="shrink-0" />
                              <span className="font-hud text-sm font-semibold text-white truncate">
                                {team.name}
                              </span>
                            </div>
                            <span className="font-mono-hud text-sm font-bold text-[#00D9F5]">
                              {team.score}
                            </span>
                          </div>
                        ))}
                      </div>
                    </HudPanel>
                  );
                })}
              </motion.div>
            )}
          </AnimatePresence>
        </section>
      </main>
    </div>
  );
}
