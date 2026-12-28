import React, { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { Trophy, Award, ShieldCheck, Bug, Layers, Sparkles } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { ConfettiOverlay } from '@/components/game/ConfettiOverlay';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { Team, ZoneId } from '@/types';

const ZONES: ('ALL' | ZoneId)[] = ['ALL', 'A', 'B', 'C', 'D', 'E'];

function computePrizeWinners(pool: Team[]) {
  const sorted = [...pool].sort((a, b) => b.score - a.score);
  const survivingImpostors = sorted.filter((t) => !t.eliminated && t.role === 'impostor');
  const crewmates = sorted.filter((t) => t.role === 'crewmate');

  if (survivingImpostors.length >= 2) {
    return {
      ruleLabel: '2+ Impostors Survived — 1st & 2nd to Top Impostors · 3rd to Top Crewmate',
      winners: [
        { place: '1st Prize', amount: '₹5,000', team: survivingImpostors[0] },
        { place: '2nd Prize', amount: '₹3,000', team: survivingImpostors[1] },
        { place: '3rd Prize', amount: '₹2,000', team: crewmates[0] || sorted[2] },
      ],
    };
  }
  if (survivingImpostors.length === 1) {
    return {
      ruleLabel: '1 Impostor Survived — 1st to Surviving Impostor · 2nd & 3rd to Top Crewmates',
      winners: [
        { place: '1st Prize', amount: '₹5,000', team: survivingImpostors[0] },
        { place: '2nd Prize', amount: '₹3,000', team: crewmates[0] || sorted[1] },
        { place: '3rd Prize', amount: '₹2,000', team: crewmates[1] || sorted[2] },
      ],
    };
  }
  return {
    ruleLabel: 'All Impostors Identified — 1st, 2nd & 3rd Prizes to Top Crewmate Teams',
    winners: [
      { place: '1st Prize', amount: '₹5,000', team: crewmates[0] || sorted[0] },
      { place: '2nd Prize', amount: '₹3,000', team: crewmates[1] || sorted[1] },
      { place: '3rd Prize', amount: '₹2,000', team: crewmates[2] || sorted[2] },
    ],
  };
}

export const LeaderboardPage: React.FC = () => {
  const { teams, winnerAnnounced, currentRound } = useGame();
  const { playSfx } = useSound();
  const [zoneFilter, setZoneFilter] = useState<'ALL' | ZoneId>('ALL');

  useEffect(() => {
    playSfx('victory');
  }, []);

  const filteredTeams = useMemo(() => {
    const base = zoneFilter === 'ALL' ? teams : teams.filter((t) => t.zone === zoneFilter);
    return [...base].sort((a, b) => b.score - a.score);
  }, [teams, zoneFilter]);

  const { ruleLabel, winners } = useMemo(() => computePrizeWinners(filteredTeams), [filteredTeams]);

  const activeCrew = filteredTeams.filter((t) => t.role === 'crewmate' && !t.eliminated).length;
  const activeImpostors = filteredTeams.filter(
    (t) => t.role === 'impostor' && !t.eliminated,
  ).length;
  const totalFixes = filteredTeams.reduce((sum, t) => sum + t.fixesCompleted, 0);
  const totalSabotages = filteredTeams.reduce((sum, t) => sum + t.sabotagesApproved, 0);

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="victory" scene="podium" scrim="light" />
      <ConfettiOverlay />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading mb-1 inline-block rounded-full bg-[#0B0F1A]/85 px-3 py-0.5 text-[11px] font-bold uppercase tracking-[0.24em] text-[#FACC15]">
              Screen 12 · Championship Standings & ₹10,000 Prize Allocation
            </span>
            <h1 className="font-display game-title-stroke text-4xl uppercase tracking-wider text-[#E2E8F0] sm:text-5xl">
              Victory Podium & Leaderboard
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {winnerAnnounced && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FACC15]/60 bg-[#FACC15]/15 px-3.5 py-1 text-xs font-bold uppercase text-[#FACC15]">
                <Sparkles className="h-3.5 w-3.5" />
                Official Final Results Published
              </span>
            )}
            <TacticalButton variant="gold" size="sm" onClick={() => playSfx('victory')}>
              <Trophy className="h-3.5 w-3.5" />
              Victory Fanfare
            </TacticalButton>
            <span className="rounded-lg bg-[#0B0F1A]/85">
              <StatusBadge label={`Round ${currentRound} / 5`} tone="cyan" />
            </span>
          </div>
        </div>

        {/* Golden Winner Podium */}
        <HudPanel tone="gold" className="mb-8 p-6 sm:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-[#FACC15]/25 pb-4">
            <div className="flex items-center gap-2.5">
              <Trophy className="h-6 w-6 text-[#FACC15]" />
              <div>
                <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                  Winner Podium ({zoneFilter === 'ALL' ? 'Overall Championship' : `Zone ${zoneFilter}`})
                </h2>
                <p className="text-xs font-semibold text-[#FACC15]">{ruleLabel}</p>
              </div>
            </div>
            <span className="font-display text-xl tracking-wider text-[#FACC15]">
              Total Pool: ₹10,000
            </span>
          </div>

          <div className="grid items-end gap-5 md:grid-cols-3">
            {[winners[1], winners[0], winners[2]].map((slot, idx) => {
              if (!slot || !slot.team) return null;
              const isFirst = slot.place.startsWith('1st');
              return (
                <motion.div
                  key={slot.place}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: idx * 0.12 }}
                  className={`relative flex flex-col items-center rounded-2xl border-2 p-5 text-center shadow-[0_6px_0_#070A12] ${
                    isFirst
                      ? 'order-1 border-[#FACC15] bg-[#FACC15]/15 shadow-[0_6px_0_#854D0E,0_0_32px_rgba(250,204,21,0.28)] md:order-2 md:-mt-4 md:py-7'
                      : idx === 0
                        ? 'order-2 border-[#94A3B8]/60 bg-[#0B0F1A]/85 md:order-1'
                        : 'order-3 border-amber-700/60 bg-[#0B0F1A]/85'
                  }`}
                >
                  <span
                    className={`font-heading rounded-full border-2 border-[#070A12] px-3 py-0.5 text-xs font-extrabold uppercase ${
                      isFirst ? 'bg-[#FACC15] text-[#070A12]' : 'bg-[#151C2B] text-[#E2E8F0]'
                    }`}
                  >
                    {slot.place} · {slot.amount}
                  </span>

                  <div className="my-3">
                    <CrewmateSprite
                      variant={slot.team.suitColor}
                      pose={isFirst ? 'winner' : 'walk'}
                      className={isFirst ? 'h-32 w-28' : 'h-24 w-20'}
                    />
                  </div>

                  <div className="font-mono text-xs font-bold text-[#00E5FF]">
                    {slot.team.id} · Zone {slot.team.zone}
                  </div>
                  <h3 className="font-heading text-lg font-extrabold text-[#E2E8F0]">
                    {slot.team.name}
                  </h3>
                  <div className="mt-1 flex items-center gap-2 text-xs text-[#94A3B8]">
                    <span className="font-bold text-[#FACC15]">{slot.team.score} pts</span>
                    <span>·</span>
                    <span
                      className={
                        slot.team.role === 'impostor' ? 'text-[#FF6B6B]' : 'text-[#00E5FF]'
                      }
                    >
                      {slot.team.role.toUpperCase()}
                    </span>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </HudPanel>

        <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <HudPanel tone="cyan" className="p-4">
            <div className="flex items-center justify-between text-xs text-[#94A3B8]">
              <span>Surviving Crewmates</span>
              <ShieldCheck className="h-4 w-4 text-[#00E5FF]" />
            </div>
            <div className="font-heading mt-2 text-2xl font-extrabold text-[#E2E8F0]">
              {activeCrew}
            </div>
          </HudPanel>
          <HudPanel tone="red" className="p-4">
            <div className="flex items-center justify-between text-xs text-[#94A3B8]">
              <span>Surviving Impostors</span>
              <Bug className="h-4 w-4 text-[#FF3B3B]" />
            </div>
            <div className="font-heading mt-2 text-2xl font-extrabold text-[#E2E8F0]">
              {activeImpostors}
            </div>
          </HudPanel>
          <HudPanel tone="default" className="p-4">
            <div className="flex items-center justify-between text-xs text-[#94A3B8]">
              <span>Verified Bug Fixes</span>
              <Award className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="font-heading mt-2 text-2xl font-extrabold text-[#E2E8F0]">
              {totalFixes}
            </div>
          </HudPanel>
          <HudPanel tone="default" className="p-4">
            <div className="flex items-center justify-between text-xs text-[#94A3B8]">
              <span>Approved Sabotages</span>
              <Layers className="h-4 w-4 text-[#FACC15]" />
            </div>
            <div className="font-heading mt-2 text-2xl font-extrabold text-[#E2E8F0]">
              {totalSabotages}
            </div>
          </HudPanel>
        </div>

        <div className="mb-6 grid gap-3 sm:grid-cols-5">
          {(['A', 'B', 'C', 'D', 'E'] as ZoneId[]).map((z) => {
            const zTeams = teams.filter((t) => t.zone === z).sort((a, b) => b.score - a.score);
            const leader = zTeams[0];
            return (
              <button
                key={z}
                type="button"
                onClick={() => {
                  playSfx('click');
                  setZoneFilter(z);
                }}
                className={`rounded-xl border-2 p-3.5 text-left shadow-[0_3px_0_#070A12] transition ${
                  zoneFilter === z
                    ? 'border-[#00E5FF] bg-[#00E5FF]/15'
                    : 'border-[#070A12] bg-[#151C2B]/85 ring-1 ring-inset ring-[#243047]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-heading text-xs font-bold text-[#00E5FF]">Zone {z}</span>
                  <span className="text-[11px] text-[#94A3B8]">
                    {zTeams.filter((t) => !t.eliminated).length}/{zTeams.length} alive
                  </span>
                </div>
                {leader && (
                  <div className="mt-2 truncate text-xs font-semibold text-[#E2E8F0]">
                    #1 {leader.name} ({leader.score})
                  </div>
                )}
              </button>
            );
          })}
        </div>

        <HudPanel tone="default" className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#243047] px-5 py-4">
            <h2 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
              Score Breakdown ({filteredTeams.length} Teams)
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {ZONES.map((z) => (
                <button
                  key={z}
                  type="button"
                  onClick={() => {
                    playSfx('click');
                    setZoneFilter(z);
                  }}
                  className={`font-heading rounded-lg px-3 py-1 text-xs font-bold uppercase transition ${
                    zoneFilter === z
                      ? 'bg-[#00E5FF] text-[#070A12]'
                      : 'border border-[#243047] bg-[#0B0F1A] text-[#94A3B8] hover:text-[#E2E8F0]'
                  }`}
                >
                  {z === 'ALL' ? 'All Zones' : `Zone ${z}`}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#243047] bg-[#0B0F1A]/90 text-[11px] uppercase tracking-wider text-[#94A3B8]">
                <tr>
                  <th className="px-4 py-3">Rank</th>
                  <th className="px-4 py-3">Team</th>
                  <th className="px-4 py-3">Zone</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Fixes</th>
                  <th className="px-4 py-3">Sabotage</th>
                  <th className="px-4 py-3">Votes</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#243047]/60">
                {filteredTeams.map((team, idx) => (
                  <tr key={team.id} className="hover:bg-[#151C2B]/60">
                    <td className="font-heading px-4 py-3 font-bold text-[#FACC15]">
                      #{idx + 1}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <CrewmateSprite variant={team.suitColor} className="h-9 w-7 shrink-0" />
                        <div>
                          <div className="font-bold text-[#E2E8F0]">
                            {team.id} · {team.name}
                          </div>
                          <div className="text-[11px] text-[#64748B]">{team.college}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-[#00E5FF]">Zone {team.zone}</td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        label={team.role}
                        tone={team.role === 'impostor' ? 'danger' : 'cyan'}
                      />
                    </td>
                    <td className="px-4 py-3 text-[#E2E8F0]">{team.fixesCompleted}</td>
                    <td className="px-4 py-3 text-[#E2E8F0]">{team.sabotagesApproved}</td>
                    <td className="px-4 py-3 text-[#E2E8F0]">{team.correctVotes}</td>
                    <td className="font-heading px-4 py-3 font-bold text-[#E2E8F0]">
                      {team.score}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        label={team.eliminated ? 'Eliminated' : 'Active'}
                        tone={team.eliminated ? 'danger' : 'ready'}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </HudPanel>
      </main>

      <Footer />
    </div>
  );
};
