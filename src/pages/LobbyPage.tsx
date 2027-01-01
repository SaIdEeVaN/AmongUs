import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Radio, Users, Shield, BookOpen, ArrowRight, LogOut, Loader2, Maximize2 } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { armEventFullscreen } from '@/components/game/EventSecurityGuard';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { useLiveGame } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { liveSignOut, useLive } from '@/services/liveClient';
import { SuitColor } from '@/types';
import { formatTimer } from '@/utils/formatters';

interface LiveLobbyResponse {
  now: number;
  you: string;
  zone: number | null;
  zone_name: string | null;
  moderator: string | null;
  roster: { id: string; name: string; members: string[]; ready: boolean; out: boolean; you: boolean }[];
  zones: { zone: number; name: string; teams: number; ready: number }[];
  registered: number;
  status: string;
  round: number;
  reveal_open: boolean;
  start_at: number | null;
  squad: { name: string; members: string[]; college: string };
}

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => {
  const n = Number(id.replace(/\D+/g, '')) || 0;
  return SUIT_CYCLE[n % SUIT_CYCLE.length];
};

export const LobbyPage: React.FC = () => {
  const navigate = useNavigate();
  const { now } = useLiveGame();
  const { pushToast } = useToast();

  const liveLobby = useLive<LiveLobbyResponse>('/api/lobby', {
    kind: 'team',
    interval: 4000,
    enabled: true,
  });

    const data = liveLobby.data;
    const countdownSec =
      data?.start_at != null ? Math.max(0, Math.floor(data.start_at - now)) : null;
    const readyCount = data ? data.roster.filter((r) => r.ready).length : 0;

    const handleSignOut = async () => {
      const { confirmed } = await liveSignOut('team');
      pushToast(
        'SIGNED OUT',
        confirmed ? 'Session revoked on server.' : 'Signed out locally (server unreachable).',
        confirmed ? 'cyan' : 'gold',
      );
      navigate('/login');
    };

    const handleJoinEvent = (target: '/role' | '/gameplay') => {
      void armEventFullscreen();
      navigate(target);
    };

    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="default" scene="lobby" scrim="light" />
        <Navbar />

        <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
          <LiveAlertsBanner />

          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Live Zone Allocation & Dropship Bay
              </span>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                Game Lobby
              </h1>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {data && (
                <div className="rounded-xl border-2 border-[#070A12] bg-[#151C2B]/95 px-4 py-2 text-xs ring-1 ring-inset ring-[#324261]">
                  <span className="text-[#94A3B8]">Signed in as: </span>
                  <strong className="font-heading text-[#00E5FF]">
                    {data.you} · {data.squad.name}
                  </strong>
                  <span className="ml-2 text-[#64748B]">
                    {data.zone ? `(Zone ${data.zone})` : '(Zone pending)'}
                  </span>
                </div>
              )}
              <TacticalButton variant="ghost" size="sm" onClick={handleSignOut}>
                <LogOut className="h-4 w-4" />
                Sign Out
              </TacticalButton>
            </div>
          </div>

          {!data ? (
            <HudPanel tone="cyan" className="p-8 text-center">
              {liveLobby.error ? (
                <div className="space-y-3">
                  <p className="text-sm font-semibold text-[#FF8A8A]">
                    Could not load live lobby: {liveLobby.error.message}
                  </p>
                  <TacticalButton variant="accent" size="sm" onClick={liveLobby.reload}>
                    Retry
                  </TacticalButton>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-2 text-[#94A3B8]">
                  <Loader2 className="h-7 w-7 animate-spin text-[#00E5FF]" />
                  <p className="text-sm font-semibold">Synchronizing with zone server...</p>
                </div>
              )}
            </HudPanel>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-3">
                <HudPanel tone="default" className="p-4">
                  <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                    <Radio className="h-4 w-4 text-[#FF3B3B]" />
                    Active Zones ({data.registered} teams)
                  </div>
                  <div className="space-y-2">
                    {data.zones.length === 0 ? (
                      <p className="text-xs text-[#94A3B8]">
                        Zones will be published once organizers seal teams and assign roles.
                      </p>
                    ) : (
                      data.zones.map((z) => (
                        <div
                          key={z.zone}
                          className={`font-heading flex items-center justify-between rounded-xl border-2 px-3 py-2 text-xs font-bold uppercase ${
                            z.zone === data.zone
                              ? 'border-[#070A12] bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]'
                              : 'border-[#070A12] bg-[#0B0F1A]/85 text-[#94A3B8] ring-1 ring-inset ring-[#243047]'
                          }`}
                        >
                          <span>Zone {z.zone}</span>
                          <span className="text-[11px] font-semibold">
                            {z.ready}/{z.teams} ready
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </HudPanel>

                <HudPanel tone="cyan" className="p-4">
                  <div className="flex items-center gap-3">
                    <CrewmateSprite variant={suitForId(data.you)} pose="idle" className="h-16 w-14 shrink-0" />
                    <div className="min-w-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-[#00E5FF]">
                        Your Squad · {data.you}
                      </span>
                      <h2 className="font-heading truncate text-base font-bold text-[#E2E8F0]">
                        {data.squad.name}
                      </h2>
                      <p className="truncate text-xs text-[#94A3B8]">
                        {data.squad.college || 'College registered'}
                      </p>
                    </div>
                  </div>
                  <div className="mt-3 space-y-1.5 border-t border-[#243047] pt-3 text-xs">
                    {data.squad.members.map((m) => (
                      <div key={m} className="text-[#E2E8F0]">
                        {m}
                      </div>
                    ))}
                  </div>
                </HudPanel>
              </div>

              <HudPanel tone="cyan" className="p-5 lg:col-span-6">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-[#243047] pb-4">
                  <div>
                    <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                      {data.zone ? `Zone ${data.zone}${data.zone_name ? ` — ${data.zone_name}` : ''}` : 'Awaiting Zone Assignment'}
                    </h2>
                    <p className="text-xs text-[#94A3B8]">
                      Moderator: {data.moderator || 'Unassigned'} · {readyCount} / {data.roster.length} Ready
                    </p>
                  </div>
                  <StatusBadge label={`${data.roster.length} Teams in Zone`} tone="cyan" />
                </div>

                {data.roster.length > 0 && (
                  <div className="mb-4">
                    <GameTaskBar
                      label={`Zone ${data.zone} Readiness`}
                      completed={readyCount}
                      total={data.roster.length}
                      tone="green"
                    />
                  </div>
                )}

                <div className="grid max-h-[390px] gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2">
                  {data.roster.length === 0 ? (
                    <p className="col-span-full py-10 text-center text-sm text-[#94A3B8]">
                      Waiting for organizers to place teams into zones.
                    </p>
                  ) : (
                    data.roster.map((team) => (
                      <div
                        key={team.id}
                        className={`flex items-center justify-between rounded-xl border-2 px-3 py-2 transition ${
                          team.you
                            ? 'border-[#00E5FF] bg-[#00E5FF]/15'
                            : 'border-[#070A12] bg-[#0B0F1A]/85 ring-1 ring-inset ring-[#243047]'
                        }`}
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <CrewmateSprite
                            variant={suitForId(team.id)}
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
                              {team.members.join(' & ')}
                            </div>
                          </div>
                        </div>
                        <StatusBadge
                          label={team.out ? 'Out' : team.ready ? 'Ready' : 'Waiting'}
                          tone={team.out ? 'danger' : team.ready ? 'ready' : 'waiting'}
                        />
                      </div>
                    ))
                  )}
                </div>
              </HudPanel>

              <div className="space-y-4 lg:col-span-3">
                <HudPanel tone="red" className="p-5 text-center">
                  <div className="font-heading flex items-center justify-center gap-2 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                    <motion.span
                      animate={{ opacity: [0.35, 1, 0.35] }}
                      transition={{ duration: 1.8, repeat: Infinity }}
                      className="h-2.5 w-2.5 rounded-full bg-[#FF3B3B]"
                    />
                    {data.status === 'running' ? `Round ${data.round} Live` : 'Event Status'}
                  </div>

                  <div className="font-mono mt-2 text-3xl font-extrabold uppercase tracking-wider text-[#FF3B3B]">
                    {data.status === 'running'
                      ? 'IN PROGRESS'
                      : countdownSec !== null
                        ? formatTimer(countdownSec)
                        : data.status}
                  </div>
                  <p className="mt-1 text-xs text-[#94A3B8]">
                    {data.reveal_open
                      ? 'Role reveal is open! Hold to decrypt your secret role privately.'
                      : 'Waiting for organizer to open secret role reveal...'}
                  </p>

                  <div className="my-4 flex justify-center">
                    <CrewmateSprite variant="red" pose="impostor-shh" className="h-32 w-28" />
                  </div>

                  <div className="space-y-2">
                    <TacticalButton
                      variant="primary"
                      size="md"
                      className="w-full"
                      onClick={() => handleJoinEvent(data.status === 'running' ? '/gameplay' : '/role')}
                    >
                      <Maximize2 className="h-4 w-4" />
                      Join Event
                      <ArrowRight className="h-4 w-4" />
                    </TacticalButton>
                    <Link to="/role" className="block">
                      <TacticalButton
                        variant="ghost"
                        size="sm"
                        className="w-full"
                        onClick={() => void armEventFullscreen()}
                      >
                        {data.reveal_open ? 'Hold to Reveal Role' : 'Role Reveal Gate'}
                      </TacticalButton>
                    </Link>
                    {data.status === 'running' && (
                      <Link to="/gameplay" className="block">
                        <TacticalButton
                          variant="accent"
                          size="sm"
                          className="w-full"
                          onClick={() => void armEventFullscreen()}
                        >
                          Open Mission Workspace
                        </TacticalButton>
                      </Link>
                    )}
                    <p className="pt-1 text-[10px] leading-snug text-[#94A3B8]">
                      Joining activates fullscreen monitoring (exits &amp; tab switches are logged for review).
                    </p>
                  </div>
                </HudPanel>

                <HudPanel tone="default" className="p-4">
                  <div className="font-heading mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                    <BookOpen className="h-4 w-4" />
                    Zone Briefing Rules
                  </div>
                  <ul className="space-y-1.5 text-xs leading-relaxed text-[#94A3B8]">
                    <li className="flex items-start gap-2">
                      <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                      <span>Roles are decrypted only in memory — never saved to browser storage.</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <Users className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
                      <span>5 rounds · 22m coding · 3m clue · 5m vote (1/3 valid votes ejects leader).</span>
                    </li>
                  </ul>
                </HudPanel>
              </div>
            </div>
          )}
        </main>

        <Footer />
      </div>
  );
};
