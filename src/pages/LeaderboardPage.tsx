import React, { useEffect, useState } from 'react';
import { Trophy, Lock, WifiOff } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { ConfettiOverlay } from '@/components/game/ConfettiOverlay';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useLive } from '@/services/liveClient';
import { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => SUIT_CYCLE[(Number(id.replace(/\D+/g, '')) || 0) % SUIT_CYCLE.length];

interface LiveBoardRow {
  id: string;
  name: string;
  zone: number;
  status: string;
  rank?: number;
  role?: string;
  fixes?: number;
  sabotage?: number;
  votes?: number;
  total?: number;
}

interface LiveBoardResponse {
  revealed: boolean;
  round?: number;
  event?: { round?: number; status?: string };
  rows: LiveBoardRow[];
  results?: {
    prizes?: { place: number; amount: number; team: string | null; kind: string; tie?: boolean }[];
  } | null;
}

export const LeaderboardPage: React.FC = () => {
  const { isLiveTeam, teamState } = useLiveGame();
  const { playSfx } = useSound();
  const [liveZone, setLiveZone] = useState<string>('ALL');

  const liveBoard = useLive<LiveBoardResponse>('/api/board', {
    kind: 'public',
    interval: 5000,
    enabled: true,
  });

  useEffect(() => {
    if (liveBoard.data?.revealed) playSfx('victory');
  }, [liveBoard.data?.revealed, playSfx]);

  const board = liveBoard.data;
  const revealed = Boolean(board?.revealed);
  const zoneSet = board ? Array.from(new Set(board.rows.map((r) => r.zone))).sort((a, b) => a - b) : [];
  const rows = board
    ? liveZone === 'ALL'
      ? board.rows
      : board.rows.filter((r) => String(r.zone) === liveZone)
    : [];
  const byId = board ? Object.fromEntries(board.rows.map((r) => [r.id, r])) : {};
  const prizeRows = revealed ? board?.results?.prizes || [] : [];

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="victory" scene="podium" scrim="light" />
      {revealed && <ConfettiOverlay />}
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <LiveAlertsBanner />

        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#FACC15]">
              {revealed ? 'Official Final Standings & ₹10,000 Prizes' : 'Live Zone Roster (Roles Sealed Until Finale)'}
            </span>
            <h1 className="font-display game-title-stroke text-4xl uppercase tracking-wider text-[#E2E8F0] sm:text-5xl">
              {revealed ? 'Victory Podium & Leaderboard' : 'Live Ship Standings'}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!revealed && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#22D3EE]/55 bg-[#082132]/85 px-3 py-1 text-xs font-bold text-[#67E8F9]">
                <Lock className="h-3.5 w-3.5" />
                Roles & Scores Sealed Until Finale
              </span>
            )}
            <StatusBadge label={`Round ${board?.event?.round ?? board?.round ?? 0}`} tone="cyan" />
          </div>
        </div>

        {revealed && prizeRows.length > 0 && (
          <HudPanel tone="gold" className="mb-6 p-6">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-[#FACC15]/25 pb-3">
              <h2 className="font-heading flex items-center gap-2 text-lg font-bold uppercase text-white">
                <Trophy className="h-5 w-5 text-[#FACC15]" />
                Championship Prizes
              </h2>
              <span className="font-mono text-sm font-bold text-[#FACC15]">₹10,000 Prize Pool</span>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              {prizeRows.map((p) => {
                const row = p.team ? byId[p.team] : undefined;
                return (
                  <div
                    key={p.place}
                    className={`rounded-2xl border-2 bg-[#0B0F1A]/90 p-5 text-center ${
                      p.place === 1 ? 'border-[#FACC15] shadow-[0_0_24px_rgba(250,204,21,0.3)]' : 'border-[#324261]'
                    }`}
                  >
                    <span className="font-heading rounded bg-[#FACC15] px-2.5 py-0.5 text-xs font-extrabold uppercase text-[#2b1d00]">
                      {p.place === 1 ? '1st' : p.place === 2 ? '2nd' : '3rd'} · ₹{p.amount.toLocaleString('en-IN')}
                    </span>
                    <div className="mt-3 flex justify-center">
                      <CrewmateSprite variant={suitForId(row?.id || 'T01')} pose="idle" className="h-16 w-14" />
                    </div>
                    <h3 className="font-heading mt-2 text-xl font-bold text-white">{row?.name || 'Unclaimed'}</h3>
                    {row && (
                      <p className="mt-1 text-xs text-[#CBD5E1]">
                        <span className="font-mono text-[#22D3EE]">{row.id}</span> · Zone {row.zone} · <strong>{row.total} pts</strong>
                        <span className="block capitalize text-[#FACC15]">{p.kind}{p.tie ? ' · judges decide' : ''}</span>
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          </HudPanel>
        )}

        {isLiveTeam && teamState?.scores && (
          <HudPanel tone="cyan" className="mb-6 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-widest text-[#22D3EE]">
                  Your Own Score Summary · {teamState.team.id}
                </span>
                <h2 className="font-heading text-xl font-bold text-white">
                  {teamState.scores.total} pts
                  {teamState.scores.rank ? ` · Zone Rank #${teamState.scores.rank}` : ''}
                </h2>
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                {Object.entries(teamState.scores.by_round).map(([roundKey, cats]) => (
                  <span key={roundKey} className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1 font-mono text-[#CBD5E1]">
                    R{roundKey}: {Object.entries(cats).map(([k, v]) => `${k} ${v}`).join(' · ')}
                  </span>
                ))}
              </div>
            </div>
          </HudPanel>
        )}

        {liveBoard.error && !board ? (
          <HudPanel tone="default" className="p-10 text-center">
            <WifiOff className="mx-auto h-9 w-9 text-amber-300" />
            <h2 className="font-heading mt-3 text-lg font-bold uppercase text-white">
              Live Standings Unavailable
            </h2>
            <p className="mt-1 text-xs text-[#94A3B8]">
              Could not reach the event backend (/api/board). Sample data is disabled in live mode.
            </p>
          </HudPanel>
        ) : (
          <>
            {zoneSet.length > 0 && (
              <div className="mb-4 flex flex-wrap gap-2">
                {['ALL', ...zoneSet.map(String)].map((z) => (
                  <button
                    key={z}
                    type="button"
                    onClick={() => setLiveZone(z)}
                    className={`font-heading rounded-lg border px-3 py-1.5 text-xs font-bold uppercase transition ${
                      liveZone === z
                        ? 'border-[#00E5FF] bg-[#00E5FF]/20 text-[#00E5FF]'
                        : 'border-[#243047] bg-[#0B0F1A]/85 text-[#94A3B8] hover:text-white'
                    }`}
                  >
                    {z === 'ALL' ? 'All Zones' : `Zone ${z}`}
                  </button>
                ))}
              </div>
            )}

            <HudPanel tone="default" className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[600px] border-collapse text-left text-sm">
                  <thead className="bg-[#08111F] text-[11px] uppercase tracking-wider text-[#94A3B8]">
                    <tr>
                      {revealed && <th className="p-3">Rank</th>}
                      <th className="p-3">Team</th>
                      <th className="p-3">Zone</th>
                      {revealed && (
                        <>
                          <th className="p-3">Role</th>
                          <th className="p-3">Fixes</th>
                          <th className="p-3">Sabotage</th>
                          <th className="p-3">Votes</th>
                          <th className="p-3 text-right">Total</th>
                        </>
                      )}
                      <th className="p-3">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {!board ? (
                      <tr>
                        <td colSpan={revealed ? 9 : 3} className="p-8 text-center text-xs text-[#94A3B8]">
                          Loading live standings...
                        </td>
                      </tr>
                    ) : rows.length === 0 ? (
                      <tr>
                        <td colSpan={revealed ? 9 : 3} className="p-8 text-center text-xs text-[#94A3B8]">
                          No real teams registered or placed in zones yet.
                        </td>
                      </tr>
                    ) : (
                      rows.map((r) => (
                        <tr key={r.id} className="border-t border-[#243047]/80">
                          {revealed && <td className="p-3 font-mono font-bold text-[#94A3B8]">#{r.rank ?? '—'}</td>}
                          <td className="p-3">
                            <div className="flex items-center gap-2.5">
                              <CrewmateSprite variant={suitForId(r.id)} pose={r.status === 'active' ? 'idle' : 'floating'} className="h-8 w-7" />
                              <span className="font-mono text-xs font-bold text-[#22D3EE]">{r.id}</span>
                              <span className="font-bold text-white">{r.name}</span>
                            </div>
                          </td>
                          <td className="p-3 text-xs text-[#CBD5E1]">Zone {r.zone}</td>
                          {revealed && (
                            <>
                              <td className="p-3">
                                <StatusBadge
                                  label={r.role || '—'}
                                  tone={r.role === 'impostor' ? 'danger' : 'cyan'}
                                />
                              </td>
                              <td className="p-3 font-mono text-xs text-[#CBD5E1]">{r.fixes ?? 0}</td>
                              <td className="p-3 font-mono text-xs text-[#CBD5E1]">{r.sabotage ?? 0}</td>
                              <td className="p-3 font-mono text-xs text-[#CBD5E1]">{r.votes ?? 0}</td>
                              <td className="p-3 text-right font-mono font-bold text-white">{r.total ?? 0}</td>
                            </>
                          )}
                          <td className="p-3">
                            <StatusBadge
                              label={r.status}
                              tone={r.status === 'active' ? 'ready' : 'danger'}
                            />
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </HudPanel>
          </>
        )}
      </main>
      <Footer />
    </div>
  );
};
