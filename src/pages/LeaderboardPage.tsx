import React, { useEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { Trophy, Sparkles, ArrowDown } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { ConfettiOverlay } from '@/components/game/ConfettiOverlay';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useLive } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

interface BoardRow {
  rank: number;
  id: string;
  name: string;
  zone: number;
  status: string;
  total: number;
  role?: 'crewmate' | 'impostor' | 'detective';
  fixes?: number;
  sabotage?: number;
  votes?: number;
}

interface BoardPayload {
  now: number;
  event: { round: number; total_rounds: number; status: string };
  revealed: boolean;
  rows: BoardRow[];
  zones: { zone: number; teams: number; alive: number }[];
  results?: {
    survival_share: number;
    impostors_active: number;
    impostors_total: number;
    prizes: { place: number; amount: number; slot: string; team?: string; kind?: string; tie?: boolean }[];
  } | null;
}

const KIND: Record<string, string> = { impostor: 'Impostor', crew: 'Crewmate' };

export const LeaderboardPage: React.FC = () => {
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();
  const { data: board, error, reload } = useLive<BoardPayload>('/api/board', { interval: 5000 });

  const [zone, setZone] = useState('all');
  const [query, setQuery] = useState('');
  const myRowRef = useRef<HTMLTableRowElement | null>(null);

  useEffect(() => {
    if (board?.revealed) playSfx('victory');
  }, [board?.revealed]);

  if (!board) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="victory" scene="podium" scrim="light" />
        <Navbar />
        <main className="relative z-10 grid flex-1 place-items-center p-6 text-center">
          <HudPanel tone="gold" className="max-w-md p-6">
            <p className="text-sm font-semibold text-[#94A3B8]">
              {error ? error.message : 'Loading Championship Leaderboard…'}
            </p>
            {error && (
              <TacticalButton variant="gold" size="sm" className="mt-4" onClick={reload}>
                Retry
              </TacticalButton>
            )}
          </HudPanel>
        </main>
      </div>
    );
  }

  const me = state?.team?.id || '';
  const mine = board.rows.find((r) => r.id === me);
  const needle = query.trim().toLowerCase();
  const filtered = board.rows.filter(
    (r) => (zone === 'all' || String(r.zone) === zone) && `${r.id} ${r.name}`.toLowerCase().includes(needle),
  );
  const alive = board.rows.filter((r) => r.status === 'active');

  const byId = Object.fromEntries(board.rows.map((r) => [r.id, r]));
  const podiumCards =
    board.revealed && board.results?.prizes
      ? board.results.prizes.map((p) => ({
          place: p.place,
          amount: p.amount,
          row: p.team ? byId[p.team] : undefined,
          note: p.team ? `${KIND[p.kind || 'crew'] || ''}${p.tie ? ' · judges decide' : ''}` : '',
        }))
      : board.rows.slice(0, 3).map((row, idx) => ({
          place: idx + 1,
          amount: undefined,
          row,
          note: '',
        }));

  const jumpToMyTeam = () => {
    flushSync(() => {
      setQuery('');
      setZone('all');
    });
    myRowRef.current?.focus({ preventScroll: true });
    myRowRef.current?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  };

  const leadersByZone = Object.fromEntries(board.zones.map((z) => [z.zone, board.rows.find((r) => r.zone === z.zone)]));

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="victory" scene="podium" scrim="light" />
      {board.revealed && <ConfettiOverlay />}
      <Navbar />
      {state && <LiveAlertsBanner state={state} rt={rt} />}

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#FACC15]">
              Screen 12 · {board.revealed ? 'Final Championship & ₹10,000 Prizes' : 'Live Standings (Roles Confidential)'}
            </span>
            <h1 className="font-display game-title-stroke text-4xl uppercase tracking-wider text-[#E2E8F0] sm:text-5xl">
              {board.revealed ? 'Victory Podium & Leaderboard' : 'Leaderboard'}
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {board.revealed && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FACC15]/60 bg-[#FACC15]/15 px-3.5 py-1 text-xs font-bold uppercase text-[#FACC15]">
                <Sparkles className="h-3.5 w-3.5" />
                Finale Revealed
              </span>
            )}
            {mine && (
              <TacticalButton variant="accent" size="sm" onClick={jumpToMyTeam}>
                Find {me} (#{mine.rank} · {mine.total} pts)
                <ArrowDown className="h-3.5 w-3.5" />
              </TacticalButton>
            )}
            <StatusBadge label={`Round ${board.event.round || 0} / ${board.event.total_rounds}`} tone="cyan" />
          </div>
        </div>

        {board.rows.length === 0 ? (
          <HudPanel tone="gold" className="p-8 text-center text-sm text-[#94A3B8]">
            Standings will populate once squads are assigned to zones.
          </HudPanel>
        ) : (
          <>
            {/* Podium */}
            <HudPanel tone="gold" className="p-6 sm:p-8">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-[#FACC15]/25 pb-4">
                <div className="flex items-center gap-2.5">
                  <Trophy className="h-6 w-6 text-[#FACC15]" />
                  <div>
                    <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                      {board.revealed ? 'Championship Prizes' : 'Current Point Leaders'}
                    </h2>
                    <p className="text-xs text-[#94A3B8]">
                      {board.revealed
                        ? 'Final prize allocation determined by Impostor survival share and overall rank.'
                        : 'Secret roles and prize breakdowns stay strictly hidden until the MC starts the finale.'}
                    </p>
                  </div>
                </div>
                <span className="font-display text-xl tracking-wider text-[#FACC15]">Total Pool: ₹10,000</span>
              </div>

              <div className="grid items-end gap-5 md:grid-cols-3">
                {[podiumCards[1], podiumCards[0], podiumCards[2]].map((slot, idx) => {
                  if (!slot) return null;
                  const isFirst = slot.place === 1;
                  return (
                    <div
                      key={slot.place}
                      className={`relative flex flex-col items-center rounded-2xl border-2 p-5 text-center ${
                        isFirst
                          ? 'order-1 border-[#FACC15] bg-[#FACC15]/15 md:order-2 md:-mt-4 md:py-7'
                          : idx === 0
                            ? 'order-2 border-[#94A3B8]/60 bg-[#0B0F1A]/85 md:order-1'
                            : 'order-3 border-amber-700/60 bg-[#0B0F1A]/85'
                      } ${slot.row?.id === me ? 'ring-2 ring-[#00E5FF]' : ''}`}
                    >
                      <span
                        className={`font-heading rounded-full border-2 border-[#070A12] px-3 py-0.5 text-xs font-extrabold uppercase ${
                          isFirst ? 'bg-[#FACC15] text-[#070A12]' : 'bg-[#151C2B] text-[#E2E8F0]'
                        }`}
                      >
                        {board.revealed ? `Prize #${slot.place}` : `Leader #${slot.place}`}
                        {slot.amount ? ` · ₹${slot.amount.toLocaleString('en-IN')}` : ''}
                      </span>

                      {slot.row && (
                        <>
                          <div className="my-3">
                            <CrewmateSprite
                              variant={teamSuitColor(slot.row.id)}
                              pose={isFirst ? 'winner' : 'walk'}
                              className={isFirst ? 'h-28 w-24' : 'h-20 w-18'}
                            />
                          </div>
                          <div className="font-mono text-xs font-bold text-[#00E5FF]">
                            {slot.row.id} · Zone {slot.row.zone}
                          </div>
                          <h3 className="font-heading mt-1 text-lg font-bold text-white">{slot.row.name}</h3>
                          <div className="font-mono mt-1 text-base font-extrabold text-[#FACC15]">
                            {slot.row.total} pts
                          </div>
                          {slot.note && <div className="mt-1 text-xs text-[#E2E8F0]">{slot.note}</div>}
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            </HudPanel>

            {/* Summary KPI Cards (Role counts revealed ONLY after Finale) */}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {(board.revealed
                ? [
                    ['Surviving Crew', alive.filter((r) => r.role !== 'impostor').length],
                    ['Surviving Impostors', alive.filter((r) => r.role === 'impostor').length],
                    ['Teams Ejected', board.rows.length - alive.length],
                    ['Total Teams', board.rows.length],
                  ]
                : [
                    ['Teams Alive', alive.length],
                    ['Teams Ejected', board.rows.length - alive.length],
                    ['Total Teams', board.rows.length],
                    ['Active Round', `${board.event.round || 0} / ${board.event.total_rounds}`],
                  ]
              ).map(([label, val]) => (
                <HudPanel key={String(label)} tone="default" className="p-4">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-[#94A3B8]">{label}</div>
                  <div className="font-display mt-1 text-3xl text-white">{val}</div>
                </HudPanel>
              ))}
            </div>

            {/* Filter & Search + Standings Table */}
            <HudPanel tone="cyan" className="space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                  Overall Rank ({filtered.length} of {board.rows.length})
                </h2>
                <input
                  type="search"
                  aria-label="Find team by name or code"
                  placeholder="Search team name or code…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3.5 py-2 text-xs font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] sm:w-64"
                />
              </div>

              <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by zone">
                {['all', ...board.zones.map((z) => String(z.zone))].map((z) => (
                  <TacticalButton
                    key={z}
                    variant={zone === z ? 'accent' : 'ghost'}
                    size="sm"
                    onClick={() => setZone(z)}
                  >
                    {z === 'all' ? 'All Zones' : `Zone ${z}`}
                  </TacticalButton>
                ))}
              </div>

              <div className="max-h-[30rem] overflow-auto rounded-xl border border-[#243047]">
                <table className="w-full border-collapse text-left text-xs sm:text-sm">
                  <thead className="sticky top-0 z-10 bg-[#08111F] text-[11px] uppercase tracking-wider text-[#94A3B8]">
                    <tr>
                      <th className="p-3">Rank</th>
                      <th className="p-3">Team</th>
                      <th className="hidden p-3 sm:table-cell">Zone</th>
                      {board.revealed && (
                        <>
                          <th className="hidden p-3 md:table-cell">Role</th>
                          <th className="hidden p-3 md:table-cell">Fixes</th>
                          <th className="hidden p-3 md:table-cell">Sabotage</th>
                          <th className="hidden p-3 md:table-cell">Votes</th>
                        </>
                      )}
                      <th className="p-3 text-right">Score</th>
                      <th className="hidden p-3 sm:table-cell">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((r) => {
                      const isMine = r.id === me;
                      const isActive = r.status === 'active';
                      return (
                        <tr
                          key={r.id}
                          ref={isMine ? myRowRef : null}
                          tabIndex={isMine ? -1 : undefined}
                          className={`border-t border-[#243047] ${isMine ? 'bg-[#00E5FF]/12' : 'bg-[#0B0F1A]/75'}`}
                        >
                          <td className="p-3 font-mono font-bold text-[#94A3B8]">#{r.rank}</td>
                          <td className="p-3">
                            <div className="flex items-center gap-2.5">
                              <CrewmateSprite
                                variant={teamSuitColor(r.id)}
                                pose={isActive ? 'idle' : 'ghost'}
                                className="hidden h-9 w-8 shrink-0 sm:inline-flex"
                              />
                              <div>
                                <span className="font-mono font-bold text-[#00E5FF]">{r.id}</span>{' '}
                                {isMine && <span className="text-[11px] font-bold text-emerald-400">(You)</span>}
                                <div className="font-bold text-[#E2E8F0]">{r.name}</div>
                              </div>
                            </div>
                          </td>
                          <td className="hidden p-3 text-[#94A3B8] sm:table-cell">Zone {r.zone}</td>
                          {board.revealed && (
                            <>
                              <td className="hidden p-3 md:table-cell">
                                <StatusBadge
                                  label={r.role || 'crewmate'}
                                  tone={r.role === 'impostor' ? 'danger' : 'cyan'}
                                />
                              </td>
                              <td className="hidden p-3 font-mono md:table-cell">{r.fixes ?? 0}</td>
                              <td className="hidden p-3 font-mono md:table-cell">{r.sabotage ?? 0}</td>
                              <td className="hidden p-3 font-mono md:table-cell">{r.votes ?? 0}</td>
                            </>
                          )}
                          <td className="p-3 text-right font-mono font-extrabold text-[#E2E8F0]">{r.total}</td>
                          <td className="hidden p-3 sm:table-cell">
                            <StatusBadge label={isActive ? 'Active' : 'Ejected'} tone={isActive ? 'ready' : 'danger'} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </HudPanel>

            {/* Zone Leaders */}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
              {board.zones.map((z) => {
                const leader = leadersByZone[z.zone];
                return (
                  <HudPanel key={z.zone} tone={z.zone === mine?.zone ? 'cyan' : 'default'} className="p-4">
                    <div className="flex items-center justify-between text-[11px] font-bold uppercase">
                      <span className="text-[#00E5FF]">Zone {z.zone}</span>
                      <span className="text-[#94A3B8]">
                        {z.alive}/{z.teams} alive
                      </span>
                    </div>
                    <div className="font-heading mt-1.5 truncate text-sm font-bold text-white">
                      {leader?.name || '—'}
                    </div>
                    <div className="font-mono text-xs text-[#94A3B8]">
                      #1 · {leader?.total ?? 0} pts
                    </div>
                  </HudPanel>
                );
              })}
            </div>
          </>
        )}
      </main>

      <Footer />
    </div>
  );
};
