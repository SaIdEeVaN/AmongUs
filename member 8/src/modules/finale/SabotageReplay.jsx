import React, { useState, useMemo, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Play, Pause, RotateCcw, Lock, Unlock, ShieldAlert, ArrowLeft, Clock } from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { sanitizeSabotageForReplay } from '../../services/privacyGuard';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { StatusBadge } from '../../components/common/StatusBadge';
import { SoundToggle } from '../../components/common/SoundToggle';

export function SabotageReplay() {
  const { zones, sabotageEvents, finaleState, setFinaleAuthorization, addToast } = useEvent();
  const { playSfx } = useSound();

  const [selectedZone, setSelectedZone] = useState('all');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  const authorized = finaleState.replayAuthorsAuthorized;

  const filteredEvents = useMemo(() => {
    const base =
      selectedZone === 'all'
        ? sabotageEvents
        : sabotageEvents.filter((e) => e.zoneId === selectedZone);
    return base
      .slice()
      .sort((a, b) => a.elapsedMinutes - b.elapsedMinutes)
      .map((ev) => sanitizeSabotageForReplay(ev, authorized));
  }, [sabotageEvents, selectedZone, authorized]);

  useEffect(() => {
    setSelectedIndex(0);
    setIsPlaying(false);
  }, [selectedZone]);

  useEffect(() => {
    if (!isPlaying || filteredEvents.length === 0) return undefined;
    const id = setInterval(() => {
      setSelectedIndex((prev) => {
        if (prev >= filteredEvents.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        playSfx('navigate');
        return prev + 1;
      });
    }, 2200);
    return () => clearInterval(id);
  }, [isPlaying, filteredEvents.length, playSfx]);

  const activeEvent = filteredEvents[selectedIndex] || filteredEvents[0];

  const handleReplay = () => {
    setSelectedIndex(0);
    setIsPlaying(true);
    playSfx('click');
  };

  return (
    <div className="relative min-h-screen flex flex-col bg-[#060912]">
      <StarfieldBackground />

      <header className="relative z-20 border-b border-[#FF343E]/30 bg-[#080D18]/88 backdrop-blur-md px-5 py-4">
        <div className="mx-auto max-w-[1440px] flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-hud text-[11px] font-bold uppercase tracking-[0.26em] text-[#FF6B72]">
              Grand Finale • Forensic Incident Log
            </p>
            <h1 className="font-display-italic text-3xl sm:text-4xl text-white leading-none">
              Sabotage Replay
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge variant={authorized ? 'danger' : 'muted'}>
              {authorized ? 'Authors Disclosed' : 'Authors Redacted'}
            </StatusBadge>
            <NeonButton
              variant={authorized ? 'ghost' : 'solidDanger'}
              size="sm"
              onClick={() => {
                const next = !authorized;
                setFinaleAuthorization({ replayAuthorsAuthorized: next }, 'MC / Stage Host');
                addToast(
                  next
                    ? 'Authorized Finale Replay: Sabotage authors visible.'
                    : 'Sabotage authors redacted.',
                  next ? 'warning' : 'info'
                );
              }}
            >
              {authorized ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
              {authorized ? 'Redact Authors' : 'Authorize Author Replay'}
            </NeonButton>
            <SoundToggle compact />
            <Link to="/control" className="font-hud text-xs uppercase tracking-wider text-slate-300 hover:text-white inline-flex items-center gap-1 px-2">
              <ArrowLeft className="h-3.5 w-3.5" /> Exit
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1 mx-auto w-full max-w-[1440px] px-5 py-6">
        {/* Sub-navigation */}
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div className="flex flex-wrap items-center gap-2 text-xs font-hud uppercase tracking-wider">
            <span className="text-slate-500 mr-1">Finale Screens:</span>
            <Link to="/control/finale/reveal" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#F5C928]/60 hover:text-white">
              Reveal Wall
            </Link>
            <Link to="/control/finale/replay" className="rounded-sm border border-[#FF343E] bg-[#FF343E]/15 px-3 py-1 text-[#FF6B72]">
              Sabotage Replay
            </Link>
            <Link to="/control/finale/results" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#F5C928]/60 hover:text-white">
              Final Results
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedZone}
              onChange={(e) => setSelectedZone(e.target.value)}
              aria-label="Filter sabotage events by zone"
              className="rounded-sm border border-[#00D9F5]/35 bg-[#0B1120] px-3 py-1.5 text-xs font-hud text-white focus:border-[#00D9F5] focus:outline-none"
            >
              <option value="all">All Five Zones</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.name}
                </option>
              ))}
            </select>

            <NeonButton
              variant={isPlaying ? 'gold' : 'solidCyan'}
              size="sm"
              onClick={() => setIsPlaying((p) => !p)}
              disabled={filteredEvents.length === 0}
            >
              {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {isPlaying ? 'Pause' : 'Play'}
            </NeonButton>
            <NeonButton variant="ghost" size="sm" onClick={handleReplay}>
              <RotateCcw className="h-3.5 w-3.5" /> Replay
            </NeonButton>
          </div>
        </div>

        {/* Interactive Timeline Scrubber */}
        <HudPanel className="p-5 mb-6">
          <div className="flex items-center justify-between text-xs font-hud uppercase tracking-wider text-slate-400 mb-3">
            <span>Chronological Sabotage Timeline</span>
            <span className="font-mono-hud text-[#00D9F5]">
              Event {filteredEvents.length > 0 ? selectedIndex + 1 : 0} of {filteredEvents.length}
            </span>
          </div>

          <div className="relative flex items-center gap-3 overflow-x-auto py-2">
            <div className="absolute left-0 right-0 top-1/2 h-0.5 bg-white/10 -translate-y-1/2 pointer-events-none" />
            {filteredEvents.map((ev, idx) => {
              const active = idx === selectedIndex;
              return (
                <button
                  key={ev.id}
                  type="button"
                  onClick={() => {
                    setSelectedIndex(idx);
                    setIsPlaying(false);
                    playSfx('click');
                  }}
                  className={`relative z-10 shrink-0 rounded-sm border px-3.5 py-2 text-left transition-all cursor-pointer ${
                    active
                      ? 'border-[#FF343E] bg-[#2B0A0F] shadow-[0_0_20px_rgba(255,52,62,0.35)]'
                      : idx < selectedIndex
                        ? 'border-[#00D9F5]/45 bg-[#081523]'
                        : 'border-white/15 bg-[#0B1120] hover:border-[#00D9F5]/50'
                  }`}
                >
                  <p className="font-mono-hud text-[10px] text-[#00D9F5]">{ev.timestamp}</p>
                  <p className="font-hud text-xs font-bold text-white whitespace-nowrap">{ev.type}</p>
                  <p className="text-[10px] text-slate-400">{ev.zoneName}</p>
                </button>
              );
            })}
          </div>
        </HudPanel>

        {/* Active Event Details + Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <HudPanel variant="danger" className="p-6 lg:col-span-2">
            {!activeEvent ? (
              <p className="text-sm text-slate-400">No sabotage records for the selected zone.</p>
            ) : (
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-5 w-5 text-[#FF343E]" />
                    <span className="font-mono-hud text-xs font-bold text-[#FF6B72]">
                      {activeEvent.id} • Round {activeEvent.round} • {activeEvent.zoneName}
                    </span>
                  </div>
                  <StatusBadge variant={activeEvent.severity === 'CRITICAL' ? 'danger' : 'warning'}>
                    {activeEvent.severity}
                  </StatusBadge>
                </div>

                <h2 className="font-display-italic text-4xl text-white mb-2">
                  {activeEvent.type}
                </h2>
                <p className="font-mono-hud text-xs text-[#5CE8FA] inline-flex items-center gap-1.5 mb-5">
                  <Clock className="h-3.5 w-3.5" /> {activeEvent.timestamp} • Target Module:{' '}
                  {activeEvent.targetModule}
                </p>

                <div className="rounded-sm border border-white/10 bg-[#080D18]/85 p-4 mb-4">
                  <p className="text-base font-medium text-white mb-2">{activeEvent.summary}</p>
                  <p className="text-sm text-slate-300 leading-relaxed">{activeEvent.details}</p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-sm border border-[#FF343E]/35 bg-[#19080B] p-3.5">
                    <p className="font-hud text-[10px] uppercase tracking-widest text-[#FF858B] mb-1">
                      Attributed Author
                    </p>
                    <p className="font-hud text-lg font-bold text-white">
                      {activeEvent.authorTeamName}
                    </p>
                  </div>
                  <div className="rounded-sm border border-[#00D9F5]/30 bg-[#081320] p-3.5">
                    <p className="font-hud text-[10px] uppercase tracking-widest text-[#5CE8FA] mb-1">
                      Recorded Outcome
                    </p>
                    <p className="font-hud text-lg font-bold text-white">{activeEvent.outcome}</p>
                  </div>
                </div>
              </div>
            )}
          </HudPanel>

          <div className="space-y-3">
            {filteredEvents.map((ev, idx) => (
              <button
                key={ev.id}
                type="button"
                onClick={() => {
                  setSelectedIndex(idx);
                  setIsPlaying(false);
                  playSfx('click');
                }}
                className={`w-full text-left rounded-md border p-4 transition-all cursor-pointer ${
                  idx === selectedIndex
                    ? 'border-[#FF343E] bg-[#FF343E]/12'
                    : 'border-white/10 bg-[#0B1120]/85 hover:border-[#00D9F5]/45'
                }`}
              >
                <div className="flex items-center justify-between text-[11px] font-mono-hud mb-1">
                  <span className="text-[#00D9F5]">{ev.timestamp}</span>
                  <span className="text-slate-400">{ev.zoneName}</span>
                </div>
                <p className="font-hud text-sm font-bold text-white">{ev.type}</p>
                <p className="text-xs text-slate-400 truncate">{ev.targetModule}</p>
              </button>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
