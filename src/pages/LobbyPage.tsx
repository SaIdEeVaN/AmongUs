import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Radio, Users, CheckCircle2, Shield, BookOpen, ArrowRight } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { ZoneId } from '@/types';
import { formatTimer } from '@/utils/formatters';

const ZONES: ZoneId[] = ['A', 'B', 'C', 'D', 'E'];

export const LobbyPage: React.FC = () => {
  const navigate = useNavigate();
  const { teams, zones, currentTeam, effectiveRole, toggleTeamReady } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();
  const [selectedZone, setSelectedZone] = useState<ZoneId>(currentTeam.zone);
  const [lobbyCountdown, setLobbyCountdown] = useState(5 * 60);

  useEffect(() => {
    const id = window.setInterval(() => {
      setLobbyCountdown((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const zoneTeams = teams.filter((t) => t.zone === selectedZone);
  const readyCount = zoneTeams.filter((t) => t.ready).length;
  const activeZone = zones[selectedZone];

  const handleToggleReady = () => {
    toggleTeamReady(currentTeam.id);
    playSfx('taskComplete');
    pushToast(
      currentTeam.ready ? 'STANDING BY' : 'SQUAD READY!',
      `${currentTeam.id} status updated in Zone ${currentTeam.zone}`,
      currentTeam.ready ? 'cyan' : 'success',
    );
  };

  const handleLaunchRoleReveal = () => {
    navigate(effectiveRole === 'impostor' ? '/role-reveal/impostor' : '/role-reveal/crewmate');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="lobby" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {/* Header Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
              Screen 04 · Zone Allocation & Dropship Bay
            </span>
            <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
              Game Lobby
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="rounded-xl border-2 border-[#070A12] bg-[#151C2B]/95 px-4 py-2 text-xs ring-1 ring-inset ring-[#324261]">
              <span className="text-[#94A3B8]">Logged in as: </span>
              <strong className="font-heading text-[#00E5FF]">
                {currentTeam.id} · {currentTeam.name}
              </strong>
              <span className="ml-2 text-[#64748B]">(Zone {currentTeam.zone})</span>
            </div>
            <TacticalButton
              variant={currentTeam.ready ? 'accent' : 'primary'}
              size="sm"
              onClick={handleToggleReady}
            >
              <CheckCircle2 className="h-4 w-4" />
              {currentTeam.ready ? 'Status: Ready' : 'Mark Ready'}
            </TacticalButton>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left: Zone A-E Selector + Squad Card */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="default" className="p-4">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                <Radio className="h-4 w-4 text-[#FF3B3B]" />
                Select Game Zone
              </div>
              <div className="grid grid-cols-5 gap-2 lg:grid-cols-1">
                {ZONES.map((z) => {
                  const isActive = z === selectedZone;
                  const count = teams.filter((t) => t.zone === z).length;
                  return (
                    <button
                      key={z}
                      type="button"
                      onClick={() => {
                        playSfx('click');
                        setSelectedZone(z);
                      }}
                      className={`font-heading flex items-center justify-center rounded-xl border-2 px-1.5 py-2.5 lg:justify-between lg:px-3.5 text-xs font-bold uppercase tracking-wider transition ${
                        isActive
                          ? 'border-[#070A12] bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]'
                          : 'border-[#070A12] bg-[#0B0F1A]/85 text-[#94A3B8] ring-1 ring-inset ring-[#243047] hover:text-[#E2E8F0]'
                      }`}
                    >
                      <span>Zone {z}</span>
                      <span className="hidden text-[11px] font-semibold lg:inline">
                        {count} teams
                      </span>
                    </button>
                  );
                })}
              </div>
            </HudPanel>

            <HudPanel tone="cyan" className="p-4">
              <div className="flex items-center gap-3">
                <CrewmateSprite
                  variant={currentTeam.suitColor}
                  pose={currentTeam.ready ? 'walk' : 'idle'}
                  className="h-16 w-14 shrink-0"
                />
                <div className="min-w-0">
                  <span className="text-[10px] font-bold uppercase tracking-widest text-[#00E5FF]">
                    Your Squad
                  </span>
                  <h2 className="font-heading truncate text-base font-bold text-[#E2E8F0]">
                    {currentTeam.name}
                  </h2>
                  <p className="truncate text-xs text-[#94A3B8]">{currentTeam.college}</p>
                </div>
              </div>
              <div className="mt-3 space-y-1.5 border-t border-[#243047] pt-3 text-xs">
                {currentTeam.members.map((m) => (
                  <div key={m.name} className="flex items-center justify-between text-[#E2E8F0]">
                    <span>{m.name}</span>
                    <span className="font-mono text-[11px] text-[#00E5FF]">{m.handle}</span>
                  </div>
                ))}
              </div>
            </HudPanel>
          </div>

          {/* Center: Connected Teams + Animated Avatars */}
          <HudPanel tone="cyan" className="p-5 lg:col-span-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-[#243047] pb-4">
              <div>
                <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                  {activeZone.name}
                </h2>
                <p className="text-xs text-[#94A3B8]">
                  Moderator: {activeZone.moderator} · {readyCount} / {zoneTeams.length} Ready
                </p>
              </div>
              <StatusBadge
                label={`${zoneTeams.length} / ${Math.max(12, zoneTeams.length)} Teams`}
                tone="cyan"
              />
            </div>

            <div className="mb-4">
              <GameTaskBar
                label={`Zone ${selectedZone} Readiness`}
                completed={readyCount}
                total={zoneTeams.length}
                tone="green"
              />
            </div>

            <div className="grid max-h-[390px] gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2">
              {zoneTeams.map((team) => {
                const isMe = team.id === currentTeam.id;
                return (
                  <div
                    key={team.id}
                    className={`flex items-center justify-between rounded-xl border-2 px-3 py-2 transition ${
                      isMe
                        ? 'border-[#00E5FF] bg-[#00E5FF]/15'
                        : 'border-[#070A12] bg-[#0B0F1A]/85 ring-1 ring-inset ring-[#243047]'
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <CrewmateSprite
                        variant={team.suitColor}
                        pose={team.ready ? 'walk' : 'idle'}
                        className="h-11 w-9 shrink-0"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-[#00E5FF]">
                            {team.id}
                          </span>
                          <span className="font-heading truncate text-sm font-bold text-[#E2E8F0]">
                            {team.name}
                          </span>
                        </div>
                        <div className="truncate text-[11px] text-[#64748B]">
                          {team.members[0].name.split(' ')[0]} &{' '}
                          {team.members[1].name.split(' ')[0]}
                        </div>
                      </div>
                    </div>
                    <StatusBadge
                      label={team.ready ? 'Ready' : 'Waiting'}
                      tone={team.ready ? 'ready' : 'waiting'}
                    />
                  </div>
                );
              })}
            </div>
          </HudPanel>

          {/* Right: Countdown + Walking Character + Instructions */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="red" className="p-5 text-center">
              <div className="font-heading flex items-center justify-center gap-2 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                <motion.span
                  animate={{ opacity: [0.35, 1, 0.35] }}
                  transition={{ duration: 1.8, repeat: Infinity }}
                  className="h-2.5 w-2.5 rounded-full bg-[#FF3B3B]"
                />
                Event Starts In
              </div>

              <div className="font-mono mt-2 text-4xl font-extrabold tracking-wider text-[#FF3B3B]">
                {formatTimer(lobbyCountdown)}
              </div>
              <p className="mt-1 text-xs text-[#94A3B8]">
                Waiting for moderator to launch secret role distribution...
              </p>

              <div className="my-4 flex justify-center">
                <CrewmateSprite variant="red" pose="impostor-shh" className="h-32 w-28" />
              </div>

              <TacticalButton
                variant="primary"
                size="md"
                className="w-full"
                onClick={handleLaunchRoleReveal}
              >
                Receive Secret Role
                <ArrowRight className="h-4 w-4" />
              </TacticalButton>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="font-heading mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <BookOpen className="h-4 w-4" />
                Zone Briefing Rules
              </div>
              <ul className="space-y-1.5 text-xs leading-relaxed text-[#94A3B8]">
                <li className="flex items-start gap-2">
                  <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                  <span>Keep your assigned role private from neighboring desks.</span>
                </li>
                <li className="flex items-start gap-2">
                  <Users className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
                  <span>5 rounds · 22m coding · 3m clue · 5m vote (one third of valid votes ejects the leader).</span>
                </li>
              </ul>
            </HudPanel>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
};
