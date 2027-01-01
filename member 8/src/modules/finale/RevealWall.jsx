import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  Lock,
  Unlock,
  ArrowLeft,
  Eye,
} from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { getRoleTheme } from '../../utils/formatters';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { ScanLine } from '../../components/animations/ScanLine';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { StatusBadge } from '../../components/common/StatusBadge';
import { SoundToggle } from '../../components/common/SoundToggle';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';

export function RevealWall() {
  const { teams, finaleState, setFinaleAuthorization, addToast } = useEvent();
  const { playSfx } = useSound();

  const [revealedIds, setRevealedIds] = useState({});
  const [cursorIndex, setCursorIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  const authorized = finaleState.revealAuthorized;
  const activeTeam = teams[cursorIndex] || teams[0];
  const revealedCount = Object.values(revealedIds).filter(Boolean).length;

  const revealTeamAt = (idx) => {
    if (!authorized || paused) return;
    const team = teams[idx];
    if (!team) return;
    setCursorIndex(idx);
    setRevealedIds((prev) => ({ ...prev, [team.id]: true }));
    playSfx('reveal');
  };

  const handleRevealNext = () => {
    if (!authorized) {
      addToast('Authorize Finale Reveal Mode first.', 'warning');
      return;
    }
    if (paused) {
      addToast('Reveal Wall is paused. Resume to continue.', 'info');
      return;
    }
    const nextUnrevealed = teams.findIndex((t, i) => i >= cursorIndex && !revealedIds[t.id]);
    const fallbackIdx = teams.findIndex((t) => !revealedIds[t.id]);
    const targetIdx = nextUnrevealed !== -1 ? nextUnrevealed : fallbackIdx;
    if (targetIdx !== -1) {
      revealTeamAt(targetIdx);
    } else {
      addToast('Every team role has been revealed.', 'success');
    }
  };

  const handlePrev = () => {
    const prevIdx = (cursorIndex - 1 + teams.length) % teams.length;
    setCursorIndex(prevIdx);
    playSfx('navigate');
  };

  const handleReplay = () => {
    if (!authorized || !activeTeam) return;
    setRevealedIds((prev) => ({ ...prev, [activeTeam.id]: false }));
    setTimeout(() => {
      setRevealedIds((prev) => ({ ...prev, [activeTeam.id]: true }));
      playSfx('reveal');
    }, 260);
  };

  const handleRevealAll = () => {
    if (!authorized || paused) return;
    const all = {};
    teams.forEach((t) => {
      all[t.id] = true;
    });
    setRevealedIds(all);
    playSfx('victory');
    addToast('All team roles revealed on the Finale Wall.', 'success');
  };

  const handleResetAll = () => {
    setRevealedIds({});
    setCursorIndex(0);
    setPaused(false);
    playSfx('click');
  };

  return (
    <div className="relative min-h-screen flex flex-col bg-[#060912]">
      <StarfieldBackground intensity="high" />
      <ScanLine color="#F5C928" />

      <header className="relative z-20 border-b border-[#F5C928]/25 bg-[#080D18]/88 backdrop-blur-md px-5 py-4">
        <div className="mx-auto max-w-[1500px] flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-hud text-[11px] font-bold uppercase tracking-[0.26em] text-[#F5C928]">
              Grand Finale • Authorized Role Disclosure
            </p>
            <h1 className="font-display-italic text-3xl sm:text-4xl text-white leading-none">
              Finale Reveal Wall
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge variant={authorized ? 'gold' : 'danger'}>
              {authorized ? 'Finale Reveal Authorized' : 'Reveal Locked'}
            </StatusBadge>
            <StatusBadge variant="cyan">
              {revealedCount} / {teams.length} Revealed
            </StatusBadge>
            <NeonButton
              variant={authorized ? 'ghost' : 'solidGold'}
              size="sm"
              onClick={() => {
                const next = !authorized;
                setFinaleAuthorization({ revealAuthorized: next }, 'MC / Stage Host');
                if (!next) setRevealedIds({});
                addToast(
                  next
                    ? 'Authorized Finale Reveal Mode unlocked.'
                    : 'Reveal Wall locked and all cards hidden.',
                  next ? 'success' : 'warning'
                );
              }}
            >
              {authorized ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
              {authorized ? 'Lock Wall' : 'Authorize Reveal'}
            </NeonButton>
            <SoundToggle compact />
            <Link to="/control" className="font-hud text-xs uppercase tracking-wider text-slate-300 hover:text-white inline-flex items-center gap-1 px-2">
              <ArrowLeft className="h-3.5 w-3.5" /> Exit
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1 mx-auto w-full max-w-[1500px] px-5 py-6">
        {/* Controls Toolbar */}
        <HudPanel className="p-4 mb-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <NeonButton variant="ghost" size="sm" onClick={handlePrev}>
              <ChevronLeft className="h-4 w-4" /> Previous
            </NeonButton>
            <NeonButton
              variant="solidGold"
              size="sm"
              disabled={!authorized || paused}
              onClick={handleRevealNext}
            >
              <Sparkles className="h-4 w-4" /> Reveal Next
            </NeonButton>
            <NeonButton
              variant={paused ? 'cyan' : 'ghost'}
              size="sm"
              onClick={() => setPaused((p) => !p)}
            >
              {paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
              {paused ? 'Resume' : 'Pause'}
            </NeonButton>
            <NeonButton
              variant="cyan"
              size="sm"
              disabled={!authorized}
              onClick={handleReplay}
            >
              <RotateCcw className="h-4 w-4" /> Replay Reveal
            </NeonButton>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <NeonButton variant="ghost" size="sm" onClick={handleResetAll}>
              Hide All
            </NeonButton>
            <NeonButton
              variant="danger"
              size="sm"
              disabled={!authorized || paused}
              onClick={handleRevealAll}
            >
              <Eye className="h-4 w-4" /> Reveal All
            </NeonButton>
          </div>
        </HudPanel>

        {/* Sub-navigation across Finale Screens */}
        <div className="flex flex-wrap items-center gap-2 mb-5 text-xs font-hud uppercase tracking-wider">
          <span className="text-slate-500 mr-1">Finale Screens:</span>
          <Link to="/control/finale/reveal" className="rounded-sm border border-[#F5C928] bg-[#F5C928]/15 px-3 py-1 text-[#F9DC6D]">
            Reveal Wall
          </Link>
          <Link to="/control/finale/replay" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#FF343E]/60 hover:text-white">
            Sabotage Replay
          </Link>
          <Link to="/control/finale/results" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#F5C928]/60 hover:text-white">
            Final Results
          </Link>
        </div>

        {/* 3D Flip Card Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5 gap-4">
          {teams.map((team, idx) => {
            const isFlipped = authorized && Boolean(revealedIds[team.id]);
            const isFocused = idx === cursorIndex;
            const roleMeta = getRoleTheme(team.role);

            return (
              <div
                key={team.id}
                className="perspective-1200 h-52 cursor-pointer"
                onClick={() => revealTeamAt(idx)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    revealTeamAt(idx);
                  }
                }}
                aria-label={`${team.name} reveal card`}
              >
                <motion.div
                  animate={{ rotateY: isFlipped ? 180 : 0 }}
                  transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
                  className="relative w-full h-full preserve-3d"
                >
                  {/* Front (Hidden Role) */}
                  <div
                    className={`absolute inset-0 backface-hidden rounded-md border p-4 flex flex-col items-center justify-between text-center bg-gradient-to-b from-[#111827] to-[#080D18] ${
                      isFocused
                        ? 'border-[#00D9F5] shadow-[0_0_24px_rgba(0,217,245,0.28)]'
                        : 'border-white/15 hover:border-[#00D9F5]/55'
                    }`}
                  >
                    <div className="w-full flex items-center justify-between text-[10px] font-mono-hud text-slate-400">
                      <span>{team.callsign}</span>
                      <span>{team.zoneName}</span>
                    </div>
                    <div className="flex flex-col items-center">
                      <CrewmateGlyph color={team.color} size={42} className="mb-2" />
                      <h3 className="font-hud text-base font-bold text-white leading-tight">
                        {team.name}
                      </h3>
                    </div>
                    <span className="font-hud inline-flex items-center gap-1 rounded-sm border border-white/15 bg-white/[0.04] px-2.5 py-1 text-[10px] uppercase tracking-[0.2em] text-slate-400">
                      <Lock className="h-3 w-3" /> {authorized ? 'Click to Reveal' : 'Classified'}
                    </span>
                  </div>

                  {/* Back (Revealed Role) */}
                  <div
                    className={`absolute inset-0 backface-hidden rotate-y-180 rounded-md border-2 p-4 flex flex-col items-center justify-between text-center ${roleMeta.bgClass} bg-[#080D18]`}
                    style={{ boxShadow: `0 0 28px ${roleMeta.color}40` }}
                  >
                    <div className="w-full flex items-center justify-between text-[10px] font-mono-hud opacity-80">
                      <span>{team.callsign}</span>
                      <span>{team.zoneName}</span>
                    </div>
                    <div>
                      <p className="font-hud text-[10px] uppercase tracking-[0.26em] opacity-80 mb-1">
                        Classified Role
                      </p>
                      <p
                        className="font-display-italic text-4xl leading-none"
                        style={{ color: roleMeta.color }}
                      >
                        {roleMeta.label}
                      </p>
                      <p className="font-hud text-sm font-bold text-white mt-2">{team.name}</p>
                    </div>
                    <p className="text-[10px] text-slate-300 leading-snug">{roleMeta.tagline}</p>
                  </div>
                </motion.div>
              </div>
            );
          })}
        </div>
      </main>
    </div>
  );
}
