import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  LayoutDashboard,
  Layers,
  Users,
  Clock,
  Search,
  Vote,
  Trophy,
  Play,
  Pause,
  RotateCcw,
  CheckCircle2,
  XCircle,
  Shuffle,
  Sparkles,
  Activity,
  SkipForward,
  LogOut,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { FIVE_ROUNDS } from '@/data/eventData';
import { GamePhase, ZoneId } from '@/types';
import { formatTimer } from '@/utils/formatters';

type AdminTab = 'dashboard' | 'zones' | 'teams' | 'clues' | 'voting' | 'leaderboard';

const SIDEBAR_ITEMS: { id: AdminTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'zones', label: 'Zones & Rounds', icon: Layers },
  { id: 'teams', label: 'Teams & Roles', icon: Users },
  { id: 'clues', label: 'Sabotage & Clues', icon: Search },
  { id: 'voting', label: 'Voting & Ejections', icon: Vote },
  { id: 'leaderboard', label: 'Scoring & Winners', icon: Trophy },
];

const ZONES: ZoneId[] = ['A', 'B', 'C', 'D', 'E'];

export const AdminDashboardPage: React.FC = () => {
  const {
    teams,
    zones,
    currentRound,
    timerSeconds,
    timerRunning,
    sabotageRequests,
    votes,
    scoring,
    activityLogs,
    winnerAnnounced,
    setRound,
    toggleTimerRunning,
    setTimerSeconds,
    setZonePhase,
    setZoneStatus,
    assignTeamRole,
    randomizeZoneRoles,
    toggleTeamEliminated,
    moveTeamZone,
    reviewSabotageRequest,
    updateZoneClue,
    simulateRemainingVotes,
    resolveZoneVoting,
    advanceToNextRound,
    updateScoring,
    toggleWinnerAnnouncement,
    resetDemo,
    logout,
  } = useGame();

  const { playSfx } = useSound();
  const { pushToast } = useToast();
  const [tab, setTab] = useState<AdminTab>('dashboard');
  const [selectedZone, setSelectedZone] = useState<ZoneId>('A');
  const [clueDraft, setClueDraft] = useState(zones['A'].clueText);
  const [customMinutes, setCustomMinutes] = useState('22');

  const activeZonesCount = ZONES.filter((z) => zones[z].status === 'Active').length;
  const roundMeta = FIVE_ROUNDS.find((r) => r.round === currentRound) || FIVE_ROUNDS[0];
  const zoneTeams = teams.filter((t) => t.zone === selectedZone);
  const sortedLeaderboard = [...teams].sort((a, b) => b.score - a.score).slice(0, 10);

  const handleZoneChange = (z: ZoneId) => {
    setSelectedZone(z);
    setClueDraft(zones[z].clueText);
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="medium" />
      <Navbar />

      <div className="relative z-10 mx-auto flex w-full max-w-[1440px] flex-1 flex-col gap-5 px-4 py-6 sm:px-6 lg:flex-row">
        {/* Sidebar matching Screen 13 */}
        <aside className="lg:w-64 lg:shrink-0">
          <HudPanel tone="default" className="p-4">
            <div className="mb-3 border-b border-[#243047] pb-3">
              <span className="font-heading text-[10px] font-bold uppercase tracking-[0.22em] text-[#00E5FF]">
                Screen 13 · Command Deck
              </span>
              <h2 className="font-display text-2xl uppercase tracking-wider text-[#E2E8F0]">
                Admin Control
              </h2>
            </div>

            <nav className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 lg:grid-cols-1">
              {SIDEBAR_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = tab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setTab(item.id)}
                    className={`flex cursor-pointer items-center gap-2.5 rounded-md border px-3 py-2.5 text-left text-xs font-semibold transition ${
                      active
                        ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#00E5FF]'
                        : 'border-transparent text-[#94A3B8] hover:bg-[#151C2B] hover:text-[#E2E8F0]'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>

            <div className="mt-5 space-y-2.5 border-t border-[#243047] pt-4">
              {DEMO_MODE ? (
                <TacticalButton
                  variant="primary"
                  size="sm"
                  className="w-full"
                  onClick={() => {
                    resetDemo();
                    pushToast('DEMO RESET', 'All 5 zones and 55 squads restored to default state.', 'cyan');
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Demo State
                </TacticalButton>
              ) : (
                <p className="text-xs leading-relaxed text-amber-300">
                  Sample data: changes here stay in this browser and reach no team.
                </p>
              )}
              <TacticalButton
                variant="ghost"
                size="sm"
                className="w-full"
                onClick={logout}
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </TacticalButton>
            </div>
          </HudPanel>
        </aside>

        {/* Main Command Deck Content */}
        <main className="flex-1 space-y-5">
          {/* Top Metrics Bar matching Screen 13 */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <HudPanel tone="cyan" className="p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
                Total Teams
              </div>
              <div className="font-heading mt-2 text-3xl font-black text-[#E2E8F0]">
                {teams.length}
              </div>
              <div className="mt-1 text-[11px] text-[#00E5FF]">
                {teams.filter((t) => !t.eliminated).length} active across 5 zones
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
                Active Zones
              </div>
              <div className="font-heading mt-2 text-3xl font-black text-[#E2E8F0]">
                {activeZonesCount} / 5
              </div>
              <div className="mt-1 text-[11px] text-[#94A3B8]">Isolated codebases & votes</div>
            </HudPanel>

            <HudPanel tone="red" className="p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
                Current Round
              </div>
              <div className="font-heading mt-2 text-2xl font-black text-[#E2E8F0]">
                Round {currentRound}
              </div>
              <div className="mt-1 text-[11px] text-[#FF6B6B]">{roundMeta.title}</div>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
                <span>Master Clock</span>
                <Clock className="h-4 w-4 text-[#00E5FF]" />
              </div>
              <div className="font-heading mt-2 text-3xl font-black text-[#00E5FF]">
                {formatTimer(timerSeconds)}
              </div>
              <div className="mt-1 flex items-center gap-2">
                <button
                  type="button"
                  onClick={toggleTimerRunning}
                  className="cursor-pointer text-[11px] font-semibold text-[#E2E8F0] underline hover:text-[#00E5FF]"
                >
                  {timerRunning ? 'Pause Timer' : 'Resume Timer'}
                </button>
              </div>
            </HudPanel>
          </div>

          {/* ==================== TAB: DASHBOARD OVERVIEW ==================== */}
          {tab === 'dashboard' && (
            <>
              {/* Quick Command Buttons matching Screen 13 */}
              <HudPanel tone="default" className="p-5">
                <h3 className="font-heading mb-4 text-sm font-bold uppercase tracking-wider text-[#E2E8F0]">
                  Quick Event Operations
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <TacticalButton variant="accent" size="md" onClick={toggleTimerRunning}>
                    {timerRunning ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                    {timerRunning ? 'Pause Round' : 'Start / Resume'}
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="md"
                    onClick={() => {
                      updateZoneClue(selectedZone, zones[selectedZone].clueText, true);
                      playSfx('clue');
                      pushToast('CLUE RELEASED', `Zone ${selectedZone} evidence revealed.`, 'cyan');
                    }}
                  >
                    <Search className="h-4 w-4 text-[#00E5FF]" />
                    Reveal Zone {selectedZone} Clue
                  </TacticalButton>
                  <TacticalButton
                    variant="primary"
                    size="md"
                    onClick={() => {
                      setZonePhase(selectedZone, 'voting');
                      playSfx('emergency');
                      pushToast('VOTING OPENED', `Zone ${selectedZone} emergency ballot active.`, 'danger');
                    }}
                  >
                    <Vote className="h-4 w-4" />
                    Open Zone {selectedZone} Vote
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="md"
                    onClick={() => {
                      const next = advanceToNextRound();
                      playSfx('taskComplete');
                      pushToast('ROUND ADVANCED', `Known-good snapshots restored for Round ${next}.`, 'success');
                    }}
                  >
                    <SkipForward className="h-4 w-4 text-emerald-400" />
                    Advance Next Round
                  </TacticalButton>
                </div>
              </HudPanel>

              {/* 5 Independent Zone Cards */}
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
                {ZONES.map((z) => {
                  const zState = zones[z];
                  const zList = teams.filter((t) => t.zone === z);
                  const aliveCrew = zList.filter(
                    (t) => !t.eliminated && t.role === 'crewmate',
                  ).length;
                  const aliveImp = zList.filter(
                    (t) => !t.eliminated && t.role === 'impostor',
                  ).length;
                  return (
                    <HudPanel
                      key={z}
                      tone={z === selectedZone ? 'cyan' : 'default'}
                      className="p-4"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-heading text-sm font-bold text-[#00E5FF]">
                          Zone {z}
                        </span>
                        <StatusBadge
                          label={zState.status}
                          tone={zState.status === 'Active' ? 'ready' : 'waiting'}
                        />
                      </div>
                      <p className="mt-1 truncate text-xs text-[#94A3B8]">{zState.moderator}</p>
                      <div className="mt-3 space-y-1 text-xs">
                        <div className="flex justify-between">
                          <span className="text-[#94A3B8]">Crewmates</span>
                          <span className="font-bold text-[#00E5FF]">{aliveCrew}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-[#94A3B8]">Impostors</span>
                          <span className="font-bold text-[#FF3B3B]">{aliveImp}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-[#94A3B8]">Phase</span>
                          <span className="uppercase text-[#E2E8F0]">{zState.phase}</span>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          handleZoneChange(z);
                          setTab('zones');
                        }}
                        className="mt-3 w-full cursor-pointer rounded border border-[#324261] bg-[#0B0F1A] py-1.5 text-[11px] font-semibold uppercase text-[#E2E8F0] hover:border-[#00E5FF]"
                      >
                        Manage Zone {z}
                      </button>
                    </HudPanel>
                  );
                })}
              </div>

              {/* Activity Logs */}
              <HudPanel tone="default" className="p-5">
                <div className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                  <Activity className="h-4 w-4" />
                  Live Event Activity Logs
                </div>
                <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1 font-mono text-xs">
                  {activityLogs.map((log) => (
                    <div
                      key={log.id}
                      className="flex items-start gap-3 rounded border border-[#243047]/70 bg-[#0B0F1A]/85 px-3 py-2"
                    >
                      <span className="text-[#00E5FF]">{log.timestamp}</span>
                      <span className="rounded bg-[#151C2B] px-1.5 py-0.5 text-[10px] text-[#FF6B6B]">
                        {log.zone}
                      </span>
                      <span className="text-[#E2E8F0]">{log.message}</span>
                    </div>
                  ))}
                </div>
              </HudPanel>
            </>
          )}

          {/* ==================== TAB: ZONES & ROUNDS ==================== */}
          {tab === 'zones' && (
            <div className="grid gap-5 lg:grid-cols-2">
              <HudPanel tone="cyan" className="p-5">
                <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                  Round & Timer Configuration
                </h3>
                <div className="mt-4 grid grid-cols-5 gap-2">
                  {[1, 2, 3, 4, 5].map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setRound(r)}
                      className={`font-heading cursor-pointer rounded-md border py-2.5 text-xs font-bold uppercase transition ${
                        currentRound === r
                          ? 'border-[#FF3B3B] bg-[#FF3B3B]/20 text-white'
                          : 'border-[#243047] bg-[#0B0F1A] text-[#94A3B8]'
                      }`}
                    >
                      R{r}
                    </button>
                  ))}
                </div>

                <div className="mt-5 flex flex-wrap items-end gap-3">
                  <div className="flex-1">
                    <label className="mb-1 block text-xs font-semibold uppercase text-[#94A3B8]">
                      Set Timer (Minutes)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={60}
                      value={customMinutes}
                      onChange={(e) => setCustomMinutes(e.target.value)}
                      className="w-full rounded-md border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-sm text-[#E2E8F0]"
                    />
                  </div>
                  <TacticalButton
                    variant="accent"
                    size="md"
                    onClick={() => setTimerSeconds(Math.max(1, Number(customMinutes) || 22) * 60)}
                  >
                    Apply Timer
                  </TacticalButton>
                  <TacticalButton variant="ghost" size="md" onClick={toggleTimerRunning}>
                    {timerRunning ? 'Pause' : 'Resume'}
                  </TacticalButton>
                </div>
              </HudPanel>

              <HudPanel tone="default" className="p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                    Zone Phase Controls
                  </h3>
                  <div className="flex gap-1">
                    {ZONES.map((z) => (
                      <button
                        key={z}
                        type="button"
                        onClick={() => handleZoneChange(z)}
                        className={`cursor-pointer rounded px-2.5 py-1 text-xs font-bold ${
                          selectedZone === z
                            ? 'bg-[#00E5FF] text-[#0B0F1A]'
                            : 'bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {z}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2">
                    {(['Active', 'Paused', 'Waiting'] as const).map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => setZoneStatus(selectedZone, st)}
                        className={`cursor-pointer rounded border px-3 py-1.5 text-xs font-semibold ${
                          zones[selectedZone].status === st
                            ? 'border-emerald-400 bg-emerald-500/15 text-emerald-300'
                            : 'border-[#243047] bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        Status: {st}
                      </button>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-2 pt-2">
                    {(
                      ['lobby', 'role-reveal', 'coding', 'clue', 'voting', 'elimination'] as GamePhase[]
                    ).map((ph) => (
                      <button
                        key={ph}
                        type="button"
                        onClick={() => setZonePhase(selectedZone, ph)}
                        className={`cursor-pointer rounded border px-3 py-1.5 text-xs font-semibold uppercase ${
                          zones[selectedZone].phase === ph
                            ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#00E5FF]'
                            : 'border-[#243047] bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {ph}
                      </button>
                    ))}
                  </div>
                </div>
              </HudPanel>
            </div>
          )}

          {/* ==================== TAB: TEAMS & SECRET ROLES ==================== */}
          {tab === 'teams' && (
            <HudPanel tone="default" className="p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                    Zone {selectedZone} Roster & Secret Roles
                  </h3>
                  <div className="flex gap-1">
                    {ZONES.map((z) => (
                      <button
                        key={z}
                        type="button"
                        onClick={() => handleZoneChange(z)}
                        className={`cursor-pointer rounded px-2.5 py-1 text-xs font-bold ${
                          selectedZone === z
                            ? 'bg-[#00E5FF] text-[#0B0F1A]'
                            : 'bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {z}
                      </button>
                    ))}
                  </div>
                </div>

                <TacticalButton
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    randomizeZoneRoles(selectedZone);
                    playSfx('taskComplete');
                    pushToast('ROLES ALLOCATED', `Zone ${selectedZone} secret roles randomized (8:4 ratio).`, 'cyan');
                  }}
                >
                  <Shuffle className="h-3.5 w-3.5" />
                  Auto-Assign 8:4 Secret Roles
                </TacticalButton>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#243047] bg-[#0B0F1A] uppercase text-[#94A3B8]">
                    <tr>
                      <th className="px-3 py-2.5">ID</th>
                      <th className="px-3 py-2.5">Team Name</th>
                      <th className="px-3 py-2.5">Zone</th>
                      <th className="px-3 py-2.5">Secret Role</th>
                      <th className="px-3 py-2.5">Score</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-3 py-2.5">Controls</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#243047]/60">
                    {zoneTeams.map((t) => (
                      <tr key={t.id}>
                        <td className="font-heading px-3 py-2.5 font-bold text-[#00E5FF]">{t.id}</td>
                        <td className="px-3 py-2.5 font-semibold text-[#E2E8F0]">{t.name}</td>
                        <td className="px-3 py-2.5">
                          <select
                            value={t.zone}
                            onChange={(e) => moveTeamZone(t.id, e.target.value as ZoneId)}
                            className="rounded border border-[#324261] bg-[#0B0F1A] px-2 py-1 text-xs text-[#E2E8F0]"
                          >
                            {ZONES.map((z) => (
                              <option key={z} value={z}>
                                Zone {z}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-3 py-2.5">
                          <StatusBadge
                            label={t.role}
                            tone={t.role === 'impostor' ? 'danger' : 'cyan'}
                          />
                        </td>
                        <td className="px-3 py-2.5 font-semibold text-[#E2E8F0]">{t.score}</td>
                        <td className="px-3 py-2.5">
                          <StatusBadge
                            label={t.eliminated ? 'Eliminated' : 'Active'}
                            tone={t.eliminated ? 'danger' : 'ready'}
                          />
                        </td>
                        <td className="px-3 py-2.5">
                          <div className="flex gap-1.5">
                            <button
                              type="button"
                              onClick={() =>
                                assignTeamRole(t.id, t.role === 'crewmate' ? 'impostor' : 'crewmate')
                              }
                              className="cursor-pointer rounded border border-[#324261] bg-[#0B0F1A] px-2 py-1 text-[11px] text-[#E2E8F0] hover:border-[#00E5FF]"
                            >
                              Swap Role
                            </button>
                            <button
                              type="button"
                              onClick={() => toggleTeamEliminated(t.id)}
                              className="cursor-pointer rounded border border-[#FF3B3B]/45 bg-[#FF3B3B]/10 px-2 py-1 text-[11px] text-[#FF6B6B]"
                            >
                              {t.eliminated ? 'Revive' : 'Eliminate'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </HudPanel>
          )}

          {/* ==================== TAB: SABOTAGE & CLUES ==================== */}
          {tab === 'clues' && (
            <div className="grid gap-5 lg:grid-cols-2">
              <HudPanel tone="red" className="p-5">
                <h3 className="font-heading mb-3 text-base font-bold uppercase text-[#E2E8F0]">
                  Sabotage Approval Queue ({sabotageRequests.length})
                </h3>
                <div className="space-y-3">
                  {sabotageRequests.map((req) => (
                    <div
                      key={req.id}
                      className="rounded-lg border border-[#243047] bg-[#0B0F1A]/90 p-3.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-heading text-xs font-bold text-[#FF3B3B]">
                          {req.id} · {req.teamId} ({req.teamName})
                        </span>
                        <StatusBadge
                          label={req.status}
                          tone={
                            req.status === 'approved'
                              ? 'ready'
                              : req.status === 'rejected'
                                ? 'danger'
                                : 'waiting'
                          }
                        />
                      </div>
                      <div className="mt-1 text-xs font-semibold text-[#E2E8F0]">
                        {req.missionTitle} · <span className="font-mono text-[#00E5FF]">{req.targetFile}</span>
                      </div>
                      <pre className="mt-2 overflow-x-auto rounded bg-[#151C2B] p-2 font-mono text-[11px] text-[#94A3B8]">
                        {req.codeSnippet}
                      </pre>
                      {req.status === 'pending' && (
                        <div className="mt-3 flex gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              reviewSabotageRequest(req.id, 'approved', 'Verified reversible');
                              playSfx('sabotage');
                              pushToast('SABOTAGE MERGED', `${req.id} approved in Zone ${req.zone}.`, 'danger');
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border-2 border-[#070A12] bg-emerald-500/20 px-3 py-1 text-xs font-bold text-emerald-300 ring-1 ring-inset ring-emerald-500/50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve & Merge
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              reviewSabotageRequest(req.id, 'rejected', 'Excessive risk');
                              playSfx('click');
                              pushToast('SABOTAGE REJECTED', `${req.id} declined.`, 'cyan');
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3 py-1 text-xs font-bold text-[#FF6B6B] ring-1 ring-inset ring-[#FF3B3B]/50"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </HudPanel>

              <HudPanel tone="cyan" className="p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                    Clue Management (Zone {selectedZone})
                  </h3>
                  <div className="flex gap-1">
                    {ZONES.map((z) => (
                      <button
                        key={z}
                        type="button"
                        onClick={() => handleZoneChange(z)}
                        className={`cursor-pointer rounded px-2 py-1 text-xs font-bold ${
                          selectedZone === z
                            ? 'bg-[#00E5FF] text-[#0B0F1A]'
                            : 'bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {z}
                      </button>
                    ))}
                  </div>
                </div>
                <textarea
                  rows={4}
                  value={clueDraft}
                  onChange={(e) => setClueDraft(e.target.value)}
                  className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] p-3 text-sm text-[#E2E8F0] outline-none focus:border-[#00E5FF]"
                />
                <div className="mt-4 flex flex-wrap gap-3">
                  <TacticalButton
                    variant="accent"
                    size="sm"
                    onClick={() => {
                      updateZoneClue(selectedZone, clueDraft, true);
                      playSfx('clue');
                      pushToast('CLUE BROADCASTED', `Zone ${selectedZone} evidence released.`, 'cyan');
                    }}
                  >
                    Broadcast Clue to Zone {selectedZone}
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      updateZoneClue(selectedZone, clueDraft, false);
                      pushToast('DRAFT SAVED', `Zone ${selectedZone} clue draft updated.`, 'cyan');
                    }}
                  >
                    Save Draft
                  </TacticalButton>
                </div>
              </HudPanel>
            </div>
          )}

          {/* ==================== TAB: VOTING & ELIMINATIONS ==================== */}
          {tab === 'voting' && (
            <HudPanel tone="red" className="p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                    Voting Control — Zone {selectedZone}
                  </h3>
                  <div className="flex gap-1">
                    {ZONES.map((z) => (
                      <button
                        key={z}
                        type="button"
                        onClick={() => handleZoneChange(z)}
                        className={`cursor-pointer rounded px-2.5 py-1 text-xs font-bold ${
                          selectedZone === z
                            ? 'bg-[#FF3B3B] text-white'
                            : 'bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {z}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  {DEMO_MODE && (
                    <TacticalButton
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        simulateRemainingVotes(selectedZone, false);
                        pushToast('BALLOTS SIMULATED', `Zone ${selectedZone} ballots cast.`, 'cyan');
                      }}
                    >
                      Simulate Zone Ballots
                    </TacticalButton>
                  )}
                  <TacticalButton
                    variant="primary"
                    size="sm"
                    onClick={() => {
                      const res = resolveZoneVoting(selectedZone);
                      playSfx('elimination');
                      pushToast(
                        res.eliminatedTeamId ? 'TEAM EJECTED' : 'NO ELIMINATION',
                        res.reason,
                        res.eliminatedTeamId ? 'danger' : 'cyan',
                      );
                    }}
                  >
                    Tally & Resolve Elimination
                  </TacticalButton>
                </div>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-3 lg:grid-cols-4">
                {zoneTeams.map((t) => {
                  const cast = (votes[selectedZone] || {})[t.id];
                  return (
                    <div
                      key={t.id}
                      className="flex items-center justify-between rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2.5 text-xs"
                    >
                      <div>
                        <span className="font-heading font-bold text-[#00E5FF]">{t.id}</span>{' '}
                        <span className="text-[#E2E8F0]">{t.name}</span>
                      </div>
                      <span className="font-mono text-[11px] text-[#94A3B8]">
                        {t.eliminated ? 'OUT' : cast ? `→ ${cast}` : 'Pending'}
                      </span>
                    </div>
                  );
                })}
              </div>
            </HudPanel>
          )}

          {/* ==================== TAB: SCORING & WINNERS ==================== */}
          {tab === 'leaderboard' && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <HudPanel tone="default" className="p-5 lg:col-span-5">
                <h3 className="font-heading text-base font-bold uppercase text-[#E2E8F0]">
                  Scoring Weights & Winners
                </h3>
                <div className="mt-4 space-y-3 text-xs">
                  {(
                    [
                      ['fixPoints', 'Crewmate Bug Fix Points'],
                      ['sabotagePoints', 'Approved Sabotage Points'],
                      ['correctVotePoints', 'Correct Impostor Vote Points'],
                      ['survivalBonus', 'Impostor Round Survival Bonus'],
                    ] as const
                  ).map(([key, label]) => (
                    <div key={key} className="flex items-center justify-between gap-3">
                      <span className="text-[#94A3B8]">{label}</span>
                      <input
                        type="number"
                        value={scoring[key]}
                        onChange={(e) =>
                          updateScoring({ ...scoring, [key]: Number(e.target.value) || 0 })
                        }
                        className="w-24 rounded border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-right text-sm font-bold text-[#00E5FF]"
                      />
                    </div>
                  ))}
                </div>

                <div className="mt-6 space-y-2.5 border-t border-[#243047] pt-4">
                  <TacticalButton
                    variant={winnerAnnounced ? 'accent' : 'primary'}
                    size="md"
                    className="w-full"
                    onClick={() => {
                      toggleWinnerAnnouncement();
                      playSfx('victory');
                      pushToast(
                        winnerAnnounced ? 'WINNERS UNPUBLISHED' : 'WINNERS PUBLISHED!',
                        'Championship podium status updated.',
                        'gold',
                      );
                    }}
                  >
                    <Sparkles className="h-4 w-4" />
                    {winnerAnnounced ? 'Winners Announced (Published)' : 'Announce Official Winners'}
                  </TacticalButton>
                  <Link to="/leaderboard" className="block">
                    <TacticalButton variant="ghost" size="md" className="w-full">
                      Open Full Winner Podium
                    </TacticalButton>
                  </Link>
                </div>
              </HudPanel>

              <HudPanel tone="cyan" className="p-5 lg:col-span-7">
                <h3 className="font-heading mb-3 text-base font-bold uppercase text-[#E2E8F0]">
                  Top 10 Overall Standings Preview
                </h3>
                <div className="space-y-2">
                  {sortedLeaderboard.map((t, idx) => (
                    <div
                      key={t.id}
                      className="flex items-center justify-between rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3.5 py-2 text-xs"
                    >
                      <div className="flex items-center gap-3">
                        <span className="font-heading font-bold text-[#FACC15]">#{idx + 1}</span>
                        <span className="font-heading font-bold text-[#00E5FF]">{t.id}</span>
                        <span className="font-semibold text-[#E2E8F0]">{t.name}</span>
                        <StatusBadge
                          label={t.role}
                          tone={t.role === 'impostor' ? 'danger' : 'cyan'}
                        />
                      </div>
                      <span className="font-heading font-bold text-[#E2E8F0]">{t.score} pts</span>
                    </div>
                  ))}
                </div>
              </HudPanel>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
