import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Radio, Users, CheckCircle2, Shield, BookOpen, ArrowRight, Flag } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { mmss, useLive } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

interface LobbyPayload {
  now: number;
  you: string;
  zone: number | null;
  zone_name: string | null;
  moderator: string | null;
  roster: {
    id: string;
    name: string;
    members: string[];
    ready: boolean;
    out: boolean;
    you: boolean;
  }[];
  zones: { zone: number; name: string; teams: number; ready: number }[];
  registered: number;
  status: string;
  round: number;
  reveal_open: boolean;
  start_at: number | null;
  squad: { name: string; members: string[]; college: string };
}

export const LobbyPage: React.FC = () => {
  const navigate = useNavigate();
  const { state, now } = useLiveGame();
  const { data: lobby, error, reload } = useLive<LobbyPayload>('/api/lobby');

  if (!state || !lobby) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="default" scene="lobby" scrim="light" />
        <Navbar />
        <main className="relative z-10 grid flex-1 place-items-center px-4 py-12 text-center">
          <HudPanel tone="cyan" className="max-w-md p-6">
            <p className="font-heading text-sm font-bold uppercase text-[#E2E8F0]">
              {error ? error.message : 'Opening zone lobby…'}
            </p>
            {error && (
              <TacticalButton variant="accent" size="sm" className="mt-4" onClick={reload}>
                Reconnect
              </TacticalButton>
            )}
          </HudPanel>
        </main>
      </div>
    );
  }

  const me = state.team;
  const readyCount = lobby.roster.filter((r) => r.ready).length;
  const totalCount = lobby.roster.length;
  const running = lobby.status === 'running';
  const startLeft = lobby.start_at ? Math.max(0, lobby.start_at - now) : null;

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="lobby" scrim="light" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={0} />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {/* Header Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
              Screen 04 · Zone Allocation & Dropship Bay
            </span>
            <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
              Game Lobby
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="rounded-xl border-2 border-[#070A12] bg-[#151C2B]/95 px-4 py-2 text-xs ring-1 ring-inset ring-[#324261]">
              <span className="text-[#94A3B8]">Team: </span>
              <strong className="font-heading text-[#00E5FF]">
                {me.id} · {me.name}
              </strong>
              {me.zone != null && <span className="ml-2 text-[#94A3B8]">(Zone {me.zone})</span>}
            </div>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Countdown + Your Squad + Zone Overview */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="red" className="p-5 text-center">
              <div className="flex items-center justify-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.22em] text-[#FF3B3B]">
                <Radio className="h-3.5 w-3.5" />
                {running ? 'Round Active' : startLeft != null ? 'Event Starts In' : 'Stand By'}
              </div>

              <div className="font-heading mt-2 text-4xl font-extrabold text-[#FF3B3B]">
                {running
                  ? `ROUND ${lobby.round}`
                  : startLeft != null
                    ? mmss(startLeft)
                    : lobby.reveal_open
                      ? 'ROLES OPEN'
                      : 'HOLD'}
              </div>

              <p className="mt-1.5 text-xs text-[#94A3B8]">
                {running
                  ? 'Open Mission Console to start coding or connect with ship CLI.'
                  : lobby.reveal_open
                    ? 'Decrypt your secret role in private.'
                    : 'Waiting for the MC to open role reveal or start Round 1.'}
              </p>

              <div className="mt-4 flex flex-col gap-2">
                {running ? (
                  <Link to="/gameplay">
                    <TacticalButton variant="primary" size="md" className="w-full">
                      Go to the Mission
                      <ArrowRight className="h-4 w-4" />
                    </TacticalButton>
                  </Link>
                ) : (
                  <TacticalButton
                    variant="primary"
                    size="md"
                    disabled={!lobby.reveal_open}
                    className="w-full"
                    onClick={() => navigate('/role')}
                  >
                    Receive Secret Role
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                )}
              </div>
            </HudPanel>

            <HudPanel tone="cyan" className="p-4">
              <div className="flex items-center gap-3">
                <CrewmateSprite
                  variant={teamSuitColor(me.id)}
                  pose="idle"
                  className="h-16 w-14 shrink-0"
                />
                <div className="min-w-0">
                  <span className="text-[10px] font-bold uppercase tracking-widest text-[#00E5FF]">
                    Your Squad
                  </span>
                  <h2 className="font-heading truncate text-base font-bold text-[#E2E8F0]">
                    {lobby.squad.name}
                  </h2>
                  <p className="truncate text-xs text-[#94A3B8]">{lobby.squad.college || 'Verified Entry'}</p>
                </div>
              </div>
              <ul className="mt-3 space-y-1.5 border-t border-[#243047] pt-3 text-xs">
                {lobby.squad.members.map((member, i) => (
                  <li key={i} className="flex items-center justify-between text-[#E2E8F0]">
                    <span>{member}</span>
                    <span className="font-mono text-[11px] text-[#00E5FF]">{me.id}</span>
                  </li>
                ))}
              </ul>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Flag className="h-4 w-4 text-[#FF3B3B]" />
                All Zones
              </div>
              <ul className="space-y-2 text-xs">
                {lobby.zones.map((z) => {
                  const mine = z.zone === lobby.zone;
                  return (
                    <li
                      key={z.zone}
                      className={`flex items-center justify-between rounded-lg border px-3 py-2 ${
                        mine
                          ? 'border-[#00E5FF]/60 bg-[#00E5FF]/10 text-[#00E5FF]'
                          : 'border-[#243047] bg-[#0B0F1A]/80 text-[#E2E8F0]'
                      }`}
                    >
                      <span className="font-bold">
                        Zone {z.zone} · <span className="font-normal text-[#94A3B8]">{z.name}</span>
                      </span>
                      <span className="font-mono">{z.teams} teams</span>
                    </li>
                  );
                })}
                {lobby.zones.length === 0 && (
                  <li className="rounded-lg border border-[#243047] bg-[#0B0F1A]/80 p-3 text-[#94A3B8]">
                    Zones are assigned before Round 1. {lobby.registered} teams currently registered.
                  </li>
                )}
              </ul>
            </HudPanel>
          </div>

          {/* Center: Connected Zone Roster (Role-Neutral) */}
          <HudPanel tone="cyan" className="p-5 lg:col-span-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-[#243047] pb-4">
              <div>
                <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                  {lobby.zone ? `Zone ${lobby.zone} — ${lobby.zone_name}` : 'Awaiting Zone Assignment'}
                </h2>
                <p className="text-xs text-[#94A3B8]">
                  {lobby.zone ? (
                    <>
                      Moderator:{' '}
                      <span className="font-semibold text-[#E2E8F0]">
                        {lobby.moderator || 'Assigned on event day'}
                      </span>{' '}
                      · Skill-balanced roster
                    </>
                  ) : (
                    'Organizers group all registered teams across zones once check-in locks.'
                  )}
                </p>
              </div>
              {lobby.zone && <StatusBadge label={`${totalCount} Teams Connected`} tone="cyan" />}
            </div>

            {lobby.zone && (
              <div className="mb-5">
                <GameTaskBar label="Zone Readiness (Doctor / Browser Verified)" completed={readyCount} total={Math.max(1, totalCount)} tone="green" />
              </div>
            )}

            <ul className="grid gap-3 sm:grid-cols-2">
              {lobby.roster.map((team) => (
                <li
                  key={team.id}
                  className={`flex items-center justify-between gap-3 rounded-xl border-2 px-3.5 py-3 transition ${
                    team.you
                      ? 'border-[#00E5FF] bg-[#00E5FF]/12 shadow-[0_0_18px_rgba(0,229,255,0.2)]'
                      : 'border-[#070A12] bg-[#0B0F1A]/85 ring-1 ring-inset ring-[#243047]'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <CrewmateSprite
                      variant={teamSuitColor(team.id)}
                      pose={team.out ? 'ghost' : team.ready ? 'walk' : 'idle'}
                      selected={team.you}
                      className="h-12 w-10 shrink-0"
                    />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono text-xs font-bold text-[#00E5FF]">
                          {team.id}
                        </span>
                        {team.you && (
                          <span className="rounded bg-[#00E5FF]/20 px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#00E5FF]">
                            You
                          </span>
                        )}
                      </div>
                      <div className="font-heading truncate text-sm font-bold text-[#E2E8F0]">
                        {team.name}
                      </div>
                      <div className="truncate text-[11px] text-[#94A3B8]">
                        {team.members.join(' & ') || 'Squad members'}
                      </div>
                    </div>
                  </div>

                  <StatusBadge
                    label={team.out ? 'Out' : team.ready ? 'Ready' : 'Waiting'}
                    tone={team.out ? 'danger' : team.ready ? 'ready' : 'waiting'}
                  />
                </li>
              ))}
            </ul>
            {lobby.roster.length === 0 && (
              <div className="rounded-xl border border-[#243047] bg-[#0B0F1A]/80 p-6 text-center text-xs text-[#94A3B8]">
                Roster will populate automatically as soon as your team is placed into a zone.
              </div>
            )}
          </HudPanel>

          {/* Right: Zone Briefing */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="default" className="p-5">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <BookOpen className="h-4 w-4" />
                Zone Briefing
              </div>
              <ul className="space-y-3 text-xs leading-relaxed text-[#94A3B8]">
                <li className="flex gap-2">
                  <Shield className="mt-0.5 h-4 w-4 shrink-0 text-[#00E5FF]" />
                  <span>Keep your role secret from neighboring desks. Hold-to-decrypt auto-hides quickly.</span>
                </li>
                <li className="flex gap-2">
                  <Users className="mt-0.5 h-4 w-4 shrink-0 text-[#FF3B3B]" />
                  <span>Each 30-minute round: 22m coding, 3m clue reveal, 2.5m discussion, 1.5m ballot, 1m tally.</span>
                </li>
                <li className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#00E5FF]" />
                  <span>Ejection requires the top vote count and at least 1/3 of all valid votes; ties eject nobody.</span>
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
