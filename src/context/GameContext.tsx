import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import {
  ActivityLog,
  EliminationResult,
  GamePhase,
  RoleType,
  SabotageMission,
  SabotageRequest,
  SabotageStatus,
  ScoringConfig,
  Team,
  ZoneId,
  ZoneState,
} from '@/types';
import {
  generateInitialTeams,
  INITIAL_ACTIVITY_LOGS,
  INITIAL_SABOTAGE_REQUESTS,
  INITIAL_SCORING,
  INITIAL_ZONES,
  ROUND_CHALLENGES,
} from '@/data/mockGameData';

const STORAGE_KEY = 'among_us_platform_demo_v1';

interface RegisterPayload {
  teamName: string;
  p1Name: string;
  p1Email: string;
  p2Name: string;
  p2Email: string;
  college: string;
  contactPhone: string;
  preferredZone?: ZoneId;
}

interface PersistedState {
  teams: Team[];
  zones: Record<ZoneId, ZoneState>;
  currentTeamId: string;
  isAdmin: boolean;
  demoRoleOverride: RoleType | 'spectator' | null;
  currentRound: number;
  timerSeconds: number;
  timerRunning: boolean;
  codeFilesByRound: Record<number, Record<string, string>>;
  sabotageRequests: SabotageRequest[];
  votes: Record<ZoneId, Record<string, string>>;
  lastElimination: EliminationResult;
  scoring: ScoringConfig;
  activityLogs: ActivityLog[];
  winnerAnnounced: boolean;
  submittedFixes: Record<number, boolean>;
}

function buildInitialCodeFiles(): Record<number, Record<string, string>> {
  const map: Record<number, Record<string, string>> = {};
  ROUND_CHALLENGES.forEach((ch) => {
    map[ch.round] = {};
    ch.files.forEach((f) => {
      map[ch.round][f.name] = f.content;
    });
  });
  return map;
}

const DEFAULT_ELIMINATION: EliminationResult = {
  round: 2,
  zone: 'A',
  eliminatedTeamId: 'A04',
  eliminatedTeamName: 'ByteForce',
  revealedRole: 'impostor',
  reason: 'Strict majority reached (7 / 12 active zone votes).',
  totalActiveVoters: 12,
  totalVotesCast: 12,
  tally: { A04: 7, A02: 3, A05: 1, SKIP: 1 },
};

function createDefaultState(): PersistedState {
  return {
    teams: generateInitialTeams(),
    zones: INITIAL_ZONES,
    currentTeamId: 'A01',
    isAdmin: false,
    demoRoleOverride: null,
    currentRound: 2,
    timerSeconds: 21 * 60 + 32, // 21:32 matching contact sheet Screen 07
    timerRunning: true,
    codeFilesByRound: buildInitialCodeFiles(),
    sabotageRequests: INITIAL_SABOTAGE_REQUESTS,
    votes: { A: {}, B: {}, C: {}, D: {}, E: {} },
    lastElimination: DEFAULT_ELIMINATION,
    scoring: INITIAL_SCORING,
    activityLogs: INITIAL_ACTIVITY_LOGS,
    winnerAnnounced: false,
    submittedFixes: {},
  };
}

function loadState(): PersistedState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return createDefaultState();
    const parsed = JSON.parse(raw) as Partial<PersistedState>;
    const fallback = createDefaultState();
    return {
      ...fallback,
      ...parsed,
      codeFilesByRound: { ...fallback.codeFilesByRound, ...(parsed.codeFilesByRound || {}) },
      zones: { ...fallback.zones, ...(parsed.zones || {}) },
      votes: { ...fallback.votes, ...(parsed.votes || {}) },
    };
  } catch {
    return createDefaultState();
  }
}

interface GameContextValue extends PersistedState {
  currentTeam: Team;
  effectiveRole: RoleType;
  isSpectator: boolean;
  registerTeam: (payload: RegisterPayload) => Team;
  loginParticipant: (teamId: string, accessCode: string) => { ok: boolean; error?: string };
  loginAdmin: (passcode: string) => { ok: boolean; error?: string };
  logout: () => void;
  setDemoPersona: (persona: 'crewmate' | 'impostor' | 'spectator' | 'admin') => void;
  selectCurrentTeam: (teamId: string) => void;
  toggleTeamReady: (teamId: string) => void;
  updateCodeFile: (round: number, fileName: string, content: string) => void;
  resetRoundCode: (round: number) => void;
  submitCodeFix: (round: number, passedCount: number, totalCount: number) => void;
  submitSabotageRequest: (mission: SabotageMission, codeSnippet: string) => SabotageRequest;
  reviewSabotageRequest: (reqId: string, status: SabotageStatus, note?: string) => void;
  castZoneVote: (zone: ZoneId, voterTeamId: string, targetTeamId: string) => void;
  simulateRemainingVotes: (zone: ZoneId, forceTie?: boolean) => void;
  resolveZoneVoting: (zone: ZoneId) => EliminationResult;
  advanceToNextRound: () => number;
  setZonePhase: (zone: ZoneId, phase: GamePhase) => void;
  setZoneStatus: (zone: ZoneId, status: 'Active' | 'Paused' | 'Waiting') => void;
  setRound: (round: number) => void;
  toggleTimerRunning: () => void;
  setTimerSeconds: (seconds: number) => void;
  assignTeamRole: (teamId: string, role: RoleType) => void;
  randomizeZoneRoles: (zone: ZoneId) => void;
  toggleTeamEliminated: (teamId: string) => void;
  moveTeamZone: (teamId: string, zone: ZoneId) => void;
  updateZoneClue: (zone: ZoneId, clueText: string, revealed: boolean) => void;
  updateScoring: (next: ScoringConfig) => void;
  toggleWinnerAnnouncement: (val?: boolean) => void;
  addLog: (zone: ZoneId | 'ALL', type: ActivityLog['type'], message: string) => void;
  resetDemo: () => void;
}

const GameContext = createContext<GameContextValue | null>(null);

export const GameProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState<PersistedState>(loadState);

  // Persist to localStorage
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // ignore storage quota issues in demo mode
    }
  }, [state]);

  // Live countdown ticker
  useEffect(() => {
    if (!state.timerRunning) return;
    const interval = window.setInterval(() => {
      setState((prev) => {
        if (!prev.timerRunning || prev.timerSeconds <= 0) return prev;
        return { ...prev, timerSeconds: prev.timerSeconds - 1 };
      });
    }, 1000);
    return () => window.clearInterval(interval);
  }, [state.timerRunning]);

  const currentTeam = useMemo(() => {
    return state.teams.find((t) => t.id === state.currentTeamId) || state.teams[0];
  }, [state.teams, state.currentTeamId]);

  const effectiveRole: RoleType =
    state.demoRoleOverride === 'crewmate' || state.demoRoleOverride === 'impostor'
      ? state.demoRoleOverride
      : currentTeam.role;

  const isSpectator =
    state.demoRoleOverride === 'spectator' || Boolean(currentTeam.eliminated);

  const nowTime = () => {
    const d = new Date();
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
  };

  const makeLog = (
    zone: ZoneId | 'ALL',
    type: ActivityLog['type'],
    message: string,
  ): ActivityLog => ({
    id: `log-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    timestamp: nowTime(),
    zone,
    type,
    message,
  });

  const addLog = (zone: ZoneId | 'ALL', type: ActivityLog['type'], message: string) => {
    setState((prev) => ({
      ...prev,
      activityLogs: [makeLog(zone, type, message), ...prev.activityLogs].slice(0, 60),
    }));
  };

  const registerTeam = (payload: RegisterPayload): Team => {
    const targetZone: ZoneId = payload.preferredZone || 'A';
    const zoneTeams = state.teams.filter((t) => t.zone === targetZone);
    const nextNum = String(zoneTeams.length + 1).padStart(2, '0');
    const newId = `${targetZone}${nextNum}`;
    const newTeam: Team = {
      id: newId,
      name: payload.teamName.trim(),
      zone: targetZone,
      college: payload.college.trim(),
      contactEmail: payload.p1Email.trim(),
      contactPhone: payload.contactPhone.trim(),
      accessCode: `AMONG-${newId}`,
      members: [
        {
          name: payload.p1Name.trim(),
          email: payload.p1Email.trim(),
          handle: `@${payload.p1Name.trim().toLowerCase().replace(/\s+/g, '_')}`,
        },
        {
          name: payload.p2Name.trim(),
          email: payload.p2Email.trim(),
          handle: `@${payload.p2Name.trim().toLowerCase().replace(/\s+/g, '_')}`,
        },
      ],
      role: 'crewmate',
      suitColor: 'cyan',
      ready: true,
      eliminated: false,
      score: 0,
      fixesCompleted: 0,
      sabotagesApproved: 0,
      correctVotes: 0,
      roundsSurvived: 0,
    };

    setState((prev) => ({
      ...prev,
      teams: [newTeam, ...prev.teams],
      currentTeamId: newTeam.id,
      isAdmin: false,
      demoRoleOverride: null,
      activityLogs: [
        makeLog(targetZone, 'info', `Team ${newTeam.id} (${newTeam.name}) registered in Zone ${targetZone}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));

    return newTeam;
  };

  const loginParticipant = (teamId: string, accessCode: string) => {
    const normalizedId = teamId.trim().toUpperCase();
    const normalizedCode = accessCode.trim().toUpperCase();
    const found = state.teams.find((t) => t.id.toUpperCase() === normalizedId);
    if (!found) {
      return { ok: false, error: `Team ID "${normalizedId}" not found. Try A01 or A04.` };
    }
    if (normalizedCode !== found.accessCode.toUpperCase() && normalizedCode !== 'DEMO') {
      return {
        ok: false,
        error: `Invalid access code. Expected "${found.accessCode}" (or "DEMO").`,
      };
    }
    setState((prev) => ({
      ...prev,
      currentTeamId: found.id,
      isAdmin: false,
      demoRoleOverride: null,
      activityLogs: [
        makeLog(found.zone, 'info', `Team ${found.id} (${found.name}) authenticated into Zone ${found.zone}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
    return { ok: true };
  };

  const loginAdmin = (passcode: string) => {
    const code = passcode.trim().toUpperCase();
    if (code !== 'ADMIN-2026' && code !== 'ADMIN' && code !== 'DEMO') {
      return { ok: false, error: 'Invalid organizer passcode. Use "ADMIN-2026" for demo access.' };
    }
    setState((prev) => ({
      ...prev,
      isAdmin: true,
      demoRoleOverride: null,
      activityLogs: [
        makeLog('ALL', 'admin', 'Organizer signed in to Mission Command Dashboard.'),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
    return { ok: true };
  };

  const logout = () => {
    setState((prev) => ({ ...prev, isAdmin: false, demoRoleOverride: null }));
  };

  const setDemoPersona = (persona: 'crewmate' | 'impostor' | 'spectator' | 'admin') => {
    setState((prev) => {
      if (persona === 'admin') {
        return { ...prev, isAdmin: true, demoRoleOverride: null };
      }
      if (persona === 'crewmate') {
        return {
          ...prev,
          isAdmin: false,
          currentTeamId: 'A01',
          demoRoleOverride: 'crewmate',
          teams: prev.teams.map((t) => (t.id === 'A01' ? { ...t, eliminated: false } : t)),
        };
      }
      if (persona === 'impostor') {
        return {
          ...prev,
          isAdmin: false,
          currentTeamId: 'A04',
          demoRoleOverride: 'impostor',
          teams: prev.teams.map((t) => (t.id === 'A04' ? { ...t, eliminated: false } : t)),
        };
      }
      return {
        ...prev,
        isAdmin: false,
        demoRoleOverride: 'spectator',
      };
    });
  };

  const selectCurrentTeam = (teamId: string) => {
    setState((prev) => ({ ...prev, currentTeamId: teamId, demoRoleOverride: null }));
  };

  const toggleTeamReady = (teamId: string) => {
    setState((prev) => ({
      ...prev,
      teams: prev.teams.map((t) => (t.id === teamId ? { ...t, ready: !t.ready } : t)),
    }));
  };

  const updateCodeFile = (round: number, fileName: string, content: string) => {
    setState((prev) => ({
      ...prev,
      codeFilesByRound: {
        ...prev.codeFilesByRound,
        [round]: {
          ...(prev.codeFilesByRound[round] || {}),
          [fileName]: content,
        },
      },
    }));
  };

  const resetRoundCode = (round: number) => {
    const ch = ROUND_CHALLENGES.find((c) => c.round === round);
    if (!ch) return;
    const resetMap: Record<string, string> = {};
    ch.files.forEach((f) => {
      resetMap[f.name] = f.content;
    });
    setState((prev) => ({
      ...prev,
      codeFilesByRound: { ...prev.codeFilesByRound, [round]: resetMap },
    }));
  };

  const submitCodeFix = (round: number, passedCount: number, totalCount: number) => {
    setState((prev) => {
      const earned = passedCount === totalCount ? prev.scoring.fixPoints : Math.round((passedCount / totalCount) * 40);
      const alreadySubmitted = Boolean(prev.submittedFixes[round]);
      const delta = alreadySubmitted ? 0 : earned;
      return {
        ...prev,
        submittedFixes: { ...prev.submittedFixes, [round]: true },
        teams: prev.teams.map((t) =>
          t.id === prev.currentTeamId
            ? {
                ...t,
                score: t.score + delta,
                fixesCompleted: alreadySubmitted ? t.fixesCompleted : t.fixesCompleted + 1,
              }
            : t,
        ),
        activityLogs: [
          makeLog(
            currentTeam.zone,
            'info',
            `Team ${currentTeam.id} (${currentTeam.name}) submitted Round ${round} patch (${passedCount}/${totalCount} tests passed${delta > 0 ? `, +${delta} pts` : ''}).`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });
  };

  const submitSabotageRequest = (mission: SabotageMission, codeSnippet: string): SabotageRequest => {
    const req: SabotageRequest = {
      id: `REQ-${Math.floor(100 + Math.random() * 900)}`,
      teamId: currentTeam.id,
      teamName: currentTeam.name,
      zone: currentTeam.zone,
      round: state.currentRound,
      missionTitle: mission.title,
      targetFile: mission.targetFile,
      codeSnippet,
      status: 'pending',
      submittedAt: nowTime(),
    };
    setState((prev) => ({
      ...prev,
      sabotageRequests: [req, ...prev.sabotageRequests],
      activityLogs: [
        makeLog(
          currentTeam.zone,
          'sabotage',
          `Controlled sabotage ${req.id} (${mission.title}) queued for moderator review in Zone ${currentTeam.zone}.`,
        ),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
    return req;
  };

  const reviewSabotageRequest = (reqId: string, status: SabotageStatus, note?: string) => {
    setState((prev) => {
      const target = prev.sabotageRequests.find((r) => r.id === reqId);
      if (!target) return prev;

      const updatedRequests = prev.sabotageRequests.map((r) =>
        r.id === reqId ? { ...r, status, moderatorNote: note || r.moderatorNote } : r,
      );

      let updatedTeams = prev.teams;
      let updatedZones = prev.zones;

      if (status === 'approved' && target.status !== 'approved') {
        updatedTeams = prev.teams.map((t) =>
          t.id === target.teamId
            ? {
                ...t,
                score: t.score + prev.scoring.sabotagePoints,
                sabotagesApproved: t.sabotagesApproved + 1,
              }
            : t,
        );
        const zone = prev.zones[target.zone];
        updatedZones = {
          ...prev.zones,
          [target.zone]: {
            ...zone,
            clueText: `Verified telemetry anomaly in ${target.targetFile} (${target.missionTitle}) injected during active coding window.`,
          },
        };
      }

      return {
        ...prev,
        sabotageRequests: updatedRequests,
        teams: updatedTeams,
        zones: updatedZones,
        activityLogs: [
          makeLog(
            target.zone,
            'sabotage',
            `Moderator ${status.toUpperCase()} sabotage ${target.id} (${target.missionTitle}) in Zone ${target.zone}.`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });
  };

  const castZoneVote = (zone: ZoneId, voterTeamId: string, targetTeamId: string) => {
    setState((prev) => ({
      ...prev,
      votes: {
        ...prev.votes,
        [zone]: {
          ...(prev.votes[zone] || {}),
          [voterTeamId]: targetTeamId,
        },
      },
      activityLogs: [
        makeLog(zone, 'vote', `Team ${voterTeamId} locked vote in Zone ${zone}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const simulateRemainingVotes = (zone: ZoneId, forceTie = false) => {
    setState((prev) => {
      const activeTeams = prev.teams.filter((t) => t.zone === zone && !t.eliminated);
      const existing = { ...(prev.votes[zone] || {}) };
      const impostors = activeTeams.filter((t) => t.role === 'impostor');
      const crewmates = activeTeams.filter((t) => t.role === 'crewmate');
      const primarySuspect = impostors[0]?.id || activeTeams[1]?.id || 'SKIP';
      const altSuspect = crewmates.find((c) => c.id !== primarySuspect)?.id || activeTeams[0]?.id || 'SKIP';

      if (forceTie) {
        let countA = Object.values(existing).filter((v) => v === primarySuspect).length;
        let countB = Object.values(existing).filter((v) => v === altSuspect).length;
        const remaining = activeTeams.filter((t) => !existing[t.id]);
        remaining.forEach((team, idx) => {
          // Leave 1 ballot as SKIP when total active teams is odd so A == B holds exactly
          if (idx === remaining.length - 1 && countA === countB) {
            existing[team.id] = 'SKIP';
          } else if (countA <= countB) {
            existing[team.id] = primarySuspect;
            countA++;
          } else {
            existing[team.id] = altSuspect;
            countB++;
          }
        });
      } else {
        const needed = Math.floor(activeTeams.length / 2) + 1;
        let primaryCount = Object.values(existing).filter((v) => v === primarySuspect).length;
        activeTeams.forEach((team) => {
          if (existing[team.id]) return;
          if (primaryCount < needed) {
            existing[team.id] = primarySuspect;
            primaryCount++;
          } else {
            existing[team.id] = team.role === 'impostor' ? altSuspect : 'SKIP';
          }
        });
      }

      return {
        ...prev,
        votes: { ...prev.votes, [zone]: existing },
        activityLogs: [
          makeLog(
            zone,
            'vote',
            `Simulated remaining ${activeTeams.length} team ballots in Zone ${zone}${forceTie ? ' (tie scenario)' : ''}.`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });
  };

  const resolveZoneVoting = (zone: ZoneId): EliminationResult => {
    const activeTeams = state.teams.filter((t) => t.zone === zone && !t.eliminated);
    const zoneVotes = state.votes[zone] || {};
    const tally: Record<string, number> = {};

    Object.entries(zoneVotes).forEach(([voterId, targetId]) => {
      const voterActive = activeTeams.some((t) => t.id === voterId);
      if (!voterActive) return;
      tally[targetId] = (tally[targetId] || 0) + 1;
    });

    const totalVotesCast = Object.values(tally).reduce((acc, n) => acc + n, 0);
    const threshold = totalVotesCast / 2; // strictly > 50% of valid votes

    const teamEntries = Object.entries(tally).filter(([id]) => id !== 'SKIP');
    teamEntries.sort((a, b) => b[1] - a[1]);

    const topEntry = teamEntries[0];
    const secondEntry = teamEntries[1];
    const isTie = Boolean(topEntry && secondEntry && topEntry[1] === secondEntry[1]);
    const hasMajority = Boolean(topEntry && topEntry[1] > threshold && !isTie && totalVotesCast > 0);

    let eliminatedTeam: Team | undefined;
    if (hasMajority && topEntry) {
      eliminatedTeam = activeTeams.find((t) => t.id === topEntry[0]);
    }

    const computedResult: EliminationResult = eliminatedTeam
      ? {
          round: state.currentRound,
          zone,
          eliminatedTeamId: eliminatedTeam.id,
          eliminatedTeamName: eliminatedTeam.name,
          revealedRole: eliminatedTeam.role,
          reason: `Strict majority reached (${topEntry[1]} / ${totalVotesCast} valid votes > 50%).`,
          totalActiveVoters: activeTeams.length,
          totalVotesCast,
          tally,
        }
      : {
          round: state.currentRound,
          zone,
          eliminatedTeamId: null,
          eliminatedTeamName: null,
          revealedRole: null,
          reason: isTie
            ? 'Vote resulted in a tie — per protocol, no team was eliminated.'
            : 'No team received more than 50% of valid votes — no elimination.',
          totalActiveVoters: activeTeams.length,
          totalVotesCast,
          tally,
        };

    setState((prev) => {
      const updatedTeams = prev.teams.map((t) => {
        if (eliminatedTeam && t.id === eliminatedTeam.id) {
          return { ...t, eliminated: true, eliminatedRound: prev.currentRound };
        }
        if (
          eliminatedTeam &&
          eliminatedTeam.role === 'impostor' &&
          t.zone === zone &&
          !t.eliminated &&
          zoneVotes[t.id] === eliminatedTeam.id
        ) {
          return {
            ...t,
            score: t.score + prev.scoring.correctVotePoints,
            correctVotes: t.correctVotes + 1,
          };
        }
        return t;
      });

      return {
        ...prev,
        teams: updatedTeams,
        lastElimination: computedResult,
        zones: {
          ...prev.zones,
          [zone]: { ...prev.zones[zone], votingOpen: false, phase: 'elimination' },
        },
        activityLogs: [
          makeLog(
            zone,
            'elimination',
            eliminatedTeam
              ? `Zone ${zone} ejected ${eliminatedTeam.id} (${eliminatedTeam.name}) — Role: ${eliminatedTeam.role.toUpperCase()}.`
              : `Zone ${zone} vote concluded with NO ELIMINATION.`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });

    return computedResult;
  };

  const advanceToNextRound = (): number => {
    const nextRound = state.currentRound < 5 ? state.currentRound + 1 : 5;
    setState((prev) => {
      const targetRound = prev.currentRound < 5 ? prev.currentRound + 1 : 5;
      const isFinished = prev.currentRound >= 5;
      const updatedZones = { ...prev.zones };
      (Object.keys(updatedZones) as ZoneId[]).forEach((z) => {
        updatedZones[z] = {
          ...updatedZones[z],
          phase: isFinished ? 'leaderboard' : 'coding',
          clueRevealed: false,
          votingOpen: false,
        };
      });

      const updatedTeams = prev.teams.map((t) =>
        !t.eliminated
          ? {
              ...t,
              roundsSurvived: t.roundsSurvived + 1,
              score: t.score + (t.role === 'impostor' ? prev.scoring.survivalBonus : 20),
            }
          : t,
      );

      return {
        ...prev,
        currentRound: targetRound,
        timerSeconds: isFinished ? 0 : 22 * 60,
        timerRunning: !isFinished,
        zones: updatedZones,
        teams: updatedTeams,
        votes: { A: {}, B: {}, C: {}, D: {}, E: {} },
        winnerAnnounced: isFinished ? true : prev.winnerAnnounced,
        activityLogs: [
          makeLog(
            'ALL',
            'admin',
            isFinished
              ? 'Round 5 completed! Final standings and prize allocation calculated.'
              : `Known-good snapshots restored. Round ${targetRound} started across all 5 zones.`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });
    return nextRound;
  };

  const setZonePhase = (zone: ZoneId, phase: GamePhase) => {
    setState((prev) => ({
      ...prev,
      zones: {
        ...prev.zones,
        [zone]: {
          ...prev.zones[zone],
          phase,
          clueRevealed: phase === 'clue' ? true : prev.zones[zone].clueRevealed,
          votingOpen: phase === 'voting',
        },
      },
      activityLogs: [
        makeLog(zone, 'admin', `Zone ${zone} phase transitioned to ${phase.toUpperCase()}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const setZoneStatus = (zone: ZoneId, status: 'Active' | 'Paused' | 'Waiting') => {
    setState((prev) => ({
      ...prev,
      zones: { ...prev.zones, [zone]: { ...prev.zones[zone], status } },
    }));
  };

  const setRound = (round: number) => {
    const clamped = Math.max(1, Math.min(5, round));
    setState((prev) => ({
      ...prev,
      currentRound: clamped,
      timerSeconds: 22 * 60,
      activityLogs: [
        makeLog('ALL', 'admin', `Admin switched active event to Round ${clamped}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const toggleTimerRunning = () => {
    setState((prev) => ({ ...prev, timerRunning: !prev.timerRunning }));
  };

  const setTimerSeconds = (seconds: number) => {
    setState((prev) => ({ ...prev, timerSeconds: Math.max(0, seconds) }));
  };

  const assignTeamRole = (teamId: string, role: RoleType) => {
    setState((prev) => ({
      ...prev,
      teams: prev.teams.map((t) => (t.id === teamId ? { ...t, role } : t)),
      activityLogs: [
        makeLog('ALL', 'admin', `Team ${teamId} role set to ${role.toUpperCase()}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const randomizeZoneRoles = (zone: ZoneId) => {
    setState((prev) => {
      const zoneTeamIds = prev.teams.filter((t) => t.zone === zone).map((t) => t.id);
      const shuffled = [...zoneTeamIds].sort(() => Math.random() - 0.5);
      const impostorCount = Math.min(4, Math.max(1, Math.round(zoneTeamIds.length / 3)));
      const impostorSet = new Set(shuffled.slice(0, impostorCount));

      return {
        ...prev,
        teams: prev.teams.map((t) =>
          t.zone === zone ? { ...t, role: impostorSet.has(t.id) ? 'impostor' : 'crewmate' } : t,
        ),
        activityLogs: [
          makeLog(
            zone,
            'admin',
            `Secret roles re-allocated in Zone ${zone} (${zoneTeamIds.length - impostorCount} Crewmates, ${impostorCount} Impostors).`,
          ),
          ...prev.activityLogs,
        ].slice(0, 60),
      };
    });
  };

  const toggleTeamEliminated = (teamId: string) => {
    setState((prev) => ({
      ...prev,
      teams: prev.teams.map((t) =>
        t.id === teamId
          ? { ...t, eliminated: !t.eliminated, eliminatedRound: !t.eliminated ? prev.currentRound : undefined }
          : t,
      ),
    }));
  };

  const moveTeamZone = (teamId: string, zone: ZoneId) => {
    setState((prev) => ({
      ...prev,
      teams: prev.teams.map((t) => (t.id === teamId ? { ...t, zone } : t)),
      activityLogs: [
        makeLog(zone, 'admin', `Team ${teamId} reassigned to Zone ${zone}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const updateZoneClue = (zone: ZoneId, clueText: string, revealed: boolean) => {
    setState((prev) => ({
      ...prev,
      zones: {
        ...prev.zones,
        [zone]: { ...prev.zones[zone], clueText, clueRevealed: revealed },
      },
      activityLogs: [
        makeLog(zone, 'clue', `Clue ${revealed ? 'broadcasted' : 'updated'} for Zone ${zone}.`),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const updateScoring = (next: ScoringConfig) => {
    setState((prev) => ({
      ...prev,
      scoring: next,
      activityLogs: [
        makeLog('ALL', 'admin', 'Event scoring rubric updated by organizer.'),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const toggleWinnerAnnouncement = (val?: boolean) => {
    setState((prev) => ({
      ...prev,
      winnerAnnounced: typeof val === 'boolean' ? val : !prev.winnerAnnounced,
      activityLogs: [
        makeLog('ALL', 'admin', 'Final winner announcement state toggled.'),
        ...prev.activityLogs,
      ].slice(0, 60),
    }));
  };

  const resetDemo = () => {
    const fresh = createDefaultState();
    localStorage.removeItem(STORAGE_KEY);
    setState(fresh);
  };

  return (
    <GameContext.Provider
      value={{
        ...state,
        currentTeam,
        effectiveRole,
        isSpectator,
        registerTeam,
        loginParticipant,
        loginAdmin,
        logout,
        setDemoPersona,
        selectCurrentTeam,
        toggleTeamReady,
        updateCodeFile,
        resetRoundCode,
        submitCodeFix,
        submitSabotageRequest,
        reviewSabotageRequest,
        castZoneVote,
        simulateRemainingVotes,
        resolveZoneVoting,
        advanceToNextRound,
        setZonePhase,
        setZoneStatus,
        setRound,
        toggleTimerRunning,
        setTimerSeconds,
        assignTeamRole,
        randomizeZoneRoles,
        toggleTeamEliminated,
        moveTeamZone,
        updateZoneClue,
        updateScoring,
        toggleWinnerAnnouncement,
        addLog,
        resetDemo,
      }}
    >
      {children}
    </GameContext.Provider>
  );
};

export function useGame(): GameContextValue {
  const ctx = useContext(GameContext);
  if (!ctx) throw new Error('useGame must be used inside GameProvider');
  return ctx;
}
