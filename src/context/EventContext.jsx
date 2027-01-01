import React, { createContext, useContext, useState, useCallback, useMemo } from 'react';
import {
  ZONES,
  CHAOS_CARDS,
  INITIAL_TEAMS,
  INITIAL_CLUES,
  REROLL_CLUE_POOL,
  INITIAL_WILDCARDS,
  INITIAL_CONFLICTS,
  INITIAL_WHISPERS,
  INITIAL_BACK_CHANNEL,
  INITIAL_DISPUTES,
  INITIAL_VOTE_TALLIES,
  INITIAL_VOTE_RECORDS,
  INITIAL_ACTIVITY_LOG,
  SABOTAGE_EVENTS,
} from '../data/mockData';
import { useInterval } from '../hooks/useInterval';
import { getPublicLeaderboard } from '../services/privacyGuard';
import { formatClockTime } from '../utils/formatters';

const EventContext = createContext(null);

export function EventProvider({ children }) {
  // Round & master timer state
  const [roundState, setRoundState] = useState({
    number: 2,
    title: 'Reactor Cascade & Chaos Protocol',
    phase: 'ACTIVE CODING',
    status: 'paused', // 'running' | 'paused' | 'frozen'
    secondsLeft: 24 * 60 + 18,
    clueRevealTrimmed: false,
    chaosCardIndex: 0,
    chaosAnnounced: true,
    reactorAlert: {
      active: false,
      label: 'REACTOR MELTDOWN IMMINENT',
      message: 'All zones halt unauthorized commits and verify core containment status.',
      secondsLeft: 90,
    },
  });

  // Public display / finale authorization gates
  const [finaleState, setFinaleState] = useState({
    revealAuthorized: false,
    replayAuthorsAuthorized: false,
    resultsVerified: false,
    verifiedBy: null,
    verifiedAt: null,
  });

  // Operational data
  const [teams, setTeams] = useState(INITIAL_TEAMS);
  const [clues, setClues] = useState(INITIAL_CLUES);
  const [wildcards, setWildcards] = useState(INITIAL_WILDCARDS);
  const [conflicts, setConflicts] = useState(INITIAL_CONFLICTS);
  const [whispers, setWhispers] = useState(INITIAL_WHISPERS);
  const [backChannel] = useState(INITIAL_BACK_CHANNEL);
  const [disputes, setDisputes] = useState(INITIAL_DISPUTES);
  const [voteTallies, setVoteTallies] = useState(INITIAL_VOTE_TALLIES);
  const [voteRecords] = useState(INITIAL_VOTE_RECORDS);
  const [sabotageEvents] = useState(SABOTAGE_EVENTS);
  const [activityLog, setActivityLog] = useState(INITIAL_ACTIVITY_LOG);
  const [hintGrants, setHintGrants] = useState({});
  const [scoreAdjustments, setScoreAdjustments] = useState([]);
  const [zoneSplitMode, setZoneSplitMode] = useState('Balanced 4×5 Zones');
  const [rolesAssignedAt, setRolesAssignedAt] = useState('17:45:00 (Sample Seal)');
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, variant = 'info', title = '') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, variant, title }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const logActivity = useCallback((actor, action, details, zone = 'GLOBAL') => {
    const entry = {
      id: `ACT-${Date.now().toString().slice(-5)}`,
      timestamp: formatClockTime(),
      actor,
      zone,
      action,
      details,
    };
    setActivityLog((prev) => [entry, ...prev.slice(0, 49)]);
  }, []);

  // Master timer tick
  useInterval(
    () => {
      setRoundState((prev) => {
        const nextRoundSecs = prev.status === 'running' ? Math.max(0, prev.secondsLeft - 1) : prev.secondsLeft;
        const nextReactorSecs =
          prev.reactorAlert.active && prev.status !== 'frozen'
            ? Math.max(0, prev.reactorAlert.secondsLeft - 1)
            : prev.reactorAlert.secondsLeft;
        return {
          ...prev,
          secondsLeft: nextRoundSecs,
          reactorAlert: {
            ...prev.reactorAlert,
            secondsLeft: nextReactorSecs,
            active: prev.reactorAlert.active && nextReactorSecs > 0,
          },
        };
      });
    },
    roundState.status === 'running' || (roundState.reactorAlert.active && roundState.status !== 'frozen')
      ? 1000
      : null
  );

  // Admin Round Controls
  const startRound = useCallback(
    (actor = 'Head Game Master') => {
      setRoundState((prev) => ({ ...prev, status: 'running', phase: 'ACTIVE CODING' }));
      logActivity(actor, 'ROUND_START', `Round ${roundState.number} clock started.`);
      addToast(`Round ${roundState.number} started (local simulation).`, 'success', 'Round Active');
    },
    [roundState.number, logActivity, addToast]
  );

  const pauseRound = useCallback(
    (actor = 'Head Game Master') => {
      setRoundState((prev) => ({ ...prev, status: 'paused', phase: 'PAUSED' }));
      logActivity(actor, 'ROUND_PAUSE', `Round ${roundState.number} clock paused.`);
      addToast(`Round ${roundState.number} paused.`, 'warning', 'Clock Paused');
    },
    [roundState.number, logActivity, addToast]
  );

  const resumeRound = useCallback(
    (actor = 'Head Game Master') => {
      setRoundState((prev) => ({ ...prev, status: 'running', phase: 'ACTIVE CODING' }));
      logActivity(actor, 'ROUND_RESUME', `Round ${roundState.number} resumed.`);
      addToast(`Round ${roundState.number} resumed.`, 'success', 'Round Running');
    },
    [roundState.number, logActivity, addToast]
  );

  const panicFreeze = useCallback(
    (actor = 'Head Game Master') => {
      setRoundState((prev) => ({
        ...prev,
        status: 'frozen',
        phase: 'PANIC FREEZE',
        reactorAlert: {
          ...prev.reactorAlert,
          active: true,
          label: 'SYSTEM PANIC FREEZE',
          message: 'All round timers halted pending moderator & judge check.',
          secondsLeft: 60,
        },
      }));
      logActivity(actor, 'PANIC_FREEZE', 'Emergency panic-freeze triggered across all zones.');
      addToast('Panic-freeze engaged. All simulated clocks halted.', 'danger', 'Critical Freeze');
    },
    [logActivity, addToast]
  );

  const toggleReactorAlert = useCallback(
    (activate, actor = 'Head Game Master') => {
      setRoundState((prev) => ({
        ...prev,
        reactorAlert: {
          ...prev.reactorAlert,
          active: activate,
          label: 'REACTOR MELTDOWN ALERT',
          message: 'Containment anomaly detected — stabilize modules before countdown expires.',
          secondsLeft: activate ? 90 : 0,
        },
      }));
      logActivity(
        actor,
        activate ? 'REACTOR_ALERT_ON' : 'REACTOR_ALERT_OFF',
        activate ? 'Reactor meltdown alert broadcast to projector.' : 'Reactor alert cleared.'
      );
      addToast(
        activate ? 'Reactor alert active on Global Projector.' : 'Reactor alert cleared.',
        activate ? 'danger' : 'success'
      );
    },
    [logActivity, addToast]
  );

  const trimClueReveal = useCallback(
    (actor = 'Head Game Master') => {
      setRoundState((prev) => ({ ...prev, clueRevealTrimmed: !prev.clueRevealTrimmed }));
      logActivity(actor, 'CLUE_TRIM', 'Toggled trimmed clue reveal mode.');
      addToast('Clue reveal window updated (local simulation).', 'info', 'Clue Reveal');
    },
    [logActivity, addToast]
  );

  const announceChaosCard = useCallback(
    (cardIndex, actor = 'MC / Stage Host') => {
      const idx = typeof cardIndex === 'number' ? cardIndex % CHAOS_CARDS.length : (roundState.chaosCardIndex + 1) % CHAOS_CARDS.length;
      const card = CHAOS_CARDS[idx];
      setRoundState((prev) => ({ ...prev, chaosCardIndex: idx, chaosAnnounced: true }));
      logActivity(actor, 'CHAOS_CARD', `Announced ${card.code}: ${card.title}.`);
      addToast(`Chaos Card "${card.title}" broadcast to projector.`, 'warning', 'Chaos Card Live');
    },
    [roundState.chaosCardIndex, logActivity, addToast]
  );

  const setRoundNumber = useCallback(
    (num, actor = 'Head Game Master') => {
      const titles = {
        1: 'Orbital Diagnostics & First Breach',
        2: 'Reactor Cascade & Chaos Protocol',
        3: 'Finale Lock-In & Judge Verification',
      };
      setRoundState((prev) => ({
        ...prev,
        number: num,
        title: titles[num] || prev.title,
        secondsLeft: num === 3 ? 30 * 60 : num === 2 ? 40 * 60 : 35 * 60,
        status: 'paused',
        phase: 'STANDBY',
      }));
      logActivity(actor, 'ROUND_SWITCH', `Switched control deck to Round ${num}.`);
      addToast(`Switched to Round ${num}.`, 'info');
    },
    [logActivity, addToast]
  );

  // Moderator Operations
  const approveClue = useCallback(
    (clueId, zoneName, actor) => {
      setClues((prev) => prev.map((c) => (c.id === clueId ? { ...c, status: 'approved' } : c)));
      logActivity(actor, 'CLUE_APPROVED', `Approved 20:00 draft clue ${clueId}.`, zoneName);
      addToast(`Clue ${clueId} approved for zone display.`, 'success');
    },
    [logActivity, addToast]
  );

  const rerollClue = useCallback(
    (clueId, zoneName, actor) => {
      setClues((prev) =>
        prev.map((c) => {
          if (c.id !== clueId) return c;
          const nextCount = c.rerollCount + 1;
          const nextText = REROLL_CLUE_POOL[nextCount % REROLL_CLUE_POOL.length];
          return {
            ...c,
            content: nextText,
            rerollCount: nextCount,
            status: 'pending',
          };
        })
      );
      logActivity(actor, 'CLUE_REROLLED', `Rerolled draft clue ${clueId} for fresh source draw.`, zoneName);
      addToast(`Clue ${clueId} rerolled with a new sample draft.`, 'info');
    },
    [logActivity, addToast]
  );

  const reviewWildcard = useCallback(
    (wildcardId, decision, zoneName, actor) => {
      setWildcards((prev) => prev.map((w) => (w.id === wildcardId ? { ...w, status: decision } : w)));
      logActivity(actor, `WILDCARD_${decision.toUpperCase()}`, `Wildcard ${wildcardId} marked ${decision}.`, zoneName);
      addToast(
        `Wildcard ${wildcardId} ${decision === 'approved' ? 'approved' : 'rejected'}.`,
        decision === 'approved' ? 'success' : 'warning'
      );
    },
    [logActivity, addToast]
  );

  const markConflictApplied = useCallback(
    (conflictId, zoneName, actor) => {
      setConflicts((prev) =>
        prev.map((cf) => (cf.id === conflictId ? { ...cf, manualStatus: 'applied', patchStatus: 'MANUAL OK' } : cf))
      );
      logActivity(actor, 'CONFLICT_RESOLVED', `Conflict ${conflictId} marked applied manually.`, zoneName);
      addToast(`Laptop patch ${conflictId} marked applied manually.`, 'success');
    },
    [logActivity, addToast]
  );

  const reviewWhisper = useCallback(
    (whisperId, decision, zoneName, actor) => {
      setWhispers((prev) => prev.map((wh) => (wh.id === whisperId ? { ...wh, status: decision } : wh)));
      logActivity(actor, `WHISPER_${decision.toUpperCase()}`, `Ghost whisper ${whisperId} marked ${decision}.`, zoneName);
      addToast(
        `Whisper ${whisperId} ${decision === 'approved' ? 'approved' : 'dropped'}.`,
        decision === 'approved' ? 'success' : 'warning'
      );
    },
    [logActivity, addToast]
  );

  const confirmZoneEjection = useCallback(
    (zoneId, targetTeamId, zoneName, actor) => {
      const targetTeam = teams.find((t) => t.id === targetTeamId);
      setVoteTallies((prev) => ({
        ...prev,
        [zoneId]: {
          ...prev[zoneId],
          ejectionConfirmed: true,
          ejectedTeamId: targetTeamId,
        },
      }));
      if (targetTeamId && targetTeamId !== 'SKIP') {
        setTeams((prev) =>
          prev.map((t) =>
            t.id === targetTeamId
              ? { ...t, isEjected: true, status: 'Ejected', ejectedRound: roundState.number }
              : t
          )
        );
      }
      logActivity(
        actor,
        'EJECTION_CONFIRMED',
        targetTeam ? `Confirmed ejection for ${targetTeam.name}.` : 'Confirmed no ejection (Skip).',
        zoneName
      );
      addToast(
        targetTeam ? `${targetTeam.name} ejection confirmed (simulated).` : 'Vote concluded with no ejection.',
        targetTeam ? 'danger' : 'info',
        'Ejection Confirmed'
      );
    },
    [teams, roundState.number, logActivity, addToast]
  );

  const grantFreeHint = useCallback(
    (teamId, zoneName, actor) => {
      const team = teams.find((t) => t.id === teamId);
      if (!team) return false;
      setHintGrants((prev) => ({
        ...prev,
        [teamId]: { grantedAt: formatClockTime(), actor },
      }));
      logActivity(actor, 'HINT_GRANTED', `Minute-10 free hint granted to ${team.name}.`, zoneName);
      addToast(`Minute-10 free hint granted to ${team.name}.`, 'success');
      return true;
    },
    [teams, logActivity, addToast]
  );

  const submitDispute = useCallback(
    ({ zoneId, teamId, category, description, actor }) => {
      const zone = ZONES.find((z) => z.id === zoneId) || ZONES[0];
      const team = teams.find((t) => t.id === teamId);
      if (!team) return null;
      const newDispute = {
        id: `DSP-${String(disputes.length + 1).padStart(2, '0')}`,
        zoneId: zone.id,
        zoneName: zone.name,
        teamId: team.id,
        teamName: team.name,
        filedBy: actor,
        filedAt: formatClockTime(),
        category,
        description: description.trim(),
        status: 'open',
        sanction: 'None',
        rulingNote: '',
      };
      setDisputes((prev) => [newDispute, ...prev]);
      logActivity(actor, 'DISPUTE_FILED', `Filed ${newDispute.id} for ${team.name}.`, zone.name);
      addToast(`Dispute ${newDispute.id} logged to queue.`, 'warning', 'Dispute Filed');
      return newDispute;
    },
    [teams, disputes.length, logActivity, addToast]
  );

  // Admin Operations
  const adjustTeamScore = useCallback(
    ({ teamId, delta, reason, type = 'Manual Adjustment', actor = 'Chief Judge' }) => {
      const team = teams.find((t) => t.id === teamId);
      if (!team || !reason.trim()) return false;
      const numericDelta = Number(delta);
      setTeams((prev) => {
        const prevRanked = getPublicLeaderboard(prev);
        const rankMap = Object.fromEntries(prevRanked.map((t) => [t.id, t.rank]));
        return prev.map((t) =>
          t.id === teamId
            ? { ...t, previousRank: rankMap[t.id] ?? t.previousRank, score: Math.max(0, t.score + numericDelta) }
            : t
        );
      });
      setScoreAdjustments((prev) => [
        {
          id: `ADJ-${Date.now().toString().slice(-4)}`,
          teamId,
          teamName: team.name,
          delta: numericDelta,
          type,
          reason: reason.trim(),
          actor,
          timestamp: formatClockTime(),
        },
        ...prev,
      ]);
      logActivity(
        actor,
        'SCORE_ADJUST',
        `${team.name} (${numericDelta >= 0 ? '+' : ''}${numericDelta}) [${type}] — ${reason.trim()}`,
        team.zoneName
      );
      addToast(
        `${team.name} adjusted by ${numericDelta >= 0 ? '+' : ''}${numericDelta} pts.`,
        numericDelta >= 0 ? 'success' : 'warning',
        type
      );
      return true;
    },
    [teams, logActivity, addToast]
  );

  const ruleDispute = useCallback(
    ({ disputeId, actionType, note, actor = 'Chief Judge' }) => {
      const dispute = disputes.find((d) => d.id === disputeId);
      if (!dispute) return;
      let sanctionLabel = dispute.sanction;
      let nextStatus = 'resolved';
      if (actionType === 'warning') {
        sanctionLabel = 'Warning Issued';
      } else if (actionType === 'penalty_20') {
        sanctionLabel = '-20 Pt Penalty';
        adjustTeamScore({
          teamId: dispute.teamId,
          delta: -20,
          type: 'Dispute Penalty',
          reason: `Dispute ${dispute.id} ruling: ${note || 'Rule violation penalty'}`,
          actor,
        });
      } else if (actionType === 'disqualify') {
        sanctionLabel = 'Disqualified';
        setTeams((prev) =>
          prev.map((t) =>
            t.id === dispute.teamId ? { ...t, isDisqualified: true, status: 'Disqualified' } : t
          )
        );
      } else if (actionType === 'dismiss') {
        sanctionLabel = 'Dismissed';
      }
      setDisputes((prev) =>
        prev.map((d) =>
          d.id === disputeId ? { ...d, status: nextStatus, sanction: sanctionLabel, rulingNote: note || sanctionLabel } : d
        )
      );
      logActivity(actor, 'DISPUTE_RULING', `${disputeId} → ${sanctionLabel}. ${note || ''}`, dispute.zoneName);
      addToast(
        `Dispute ${disputeId}: ${sanctionLabel}.`,
        actionType === 'disqualify' ? 'danger' : actionType === 'penalty_20' ? 'warning' : 'success'
      );
    },
    [disputes, adjustTeamScore, logActivity, addToast]
  );

  const assignTeamZone = useCallback(
    (teamId, newZoneId, actor = 'Head Game Master') => {
      const zone = ZONES.find((z) => z.id === newZoneId);
      if (!zone) return;
      setTeams((prev) =>
        prev.map((t) => (t.id === teamId ? { ...t, zoneId: zone.id, zoneName: zone.name } : t))
      );
      logActivity(actor, 'ZONE_ASSIGN', `Reassigned ${teamId} to ${zone.name}.`, zone.name);
      addToast(`Team reassigned to ${zone.name}.`, 'info');
    },
    [logActivity, addToast]
  );

  const runRoleAssignment = useCallback(
    (actor = 'Head Game Master') => {
      const roleOrder = ['CREWMATE', 'IMPOSTOR'];
      setTeams((prev) => {
        const next = [...prev];
        // Keep balanced 1 Impostor per zone while shuffling assignment deterministically-ish
        ZONES.forEach((zone) => {
          const indices = next
            .map((t, i) => (t.zoneId === zone.id ? i : -1))
            .filter((i) => i >= 0);
          const shuffledRoles = [...roleOrder].sort(() => Math.random() - 0.5);
          indices.forEach((teamIdx, k) => {
            next[teamIdx] = { ...next[teamIdx], role: shuffledRoles[k % shuffledRoles.length] };
          });
        });
        return next;
      });
      setRolesAssignedAt(`${formatClockTime()} (Simulated)`);
      logActivity(actor, 'ROLES_SHUFFLED', 'Executed sealed role assignment across all 5 zones.');
      addToast('Sealed roles reassigned (local simulation).', 'success', 'Roles Updated');
    },
    [logActivity, addToast]
  );

  const setFinaleAuthorization = useCallback(
    (patch, actor = 'Head Game Master') => {
      setFinaleState((prev) => ({
        ...prev,
        ...patch,
        ...(patch.resultsVerified
          ? { verifiedBy: actor, verifiedAt: formatClockTime() }
          : patch.resultsVerified === false
            ? { verifiedBy: null, verifiedAt: null }
            : {}),
      }));
      logActivity(
        actor,
        'FINALE_GATE_UPDATE',
        `Updated finale state: ${JSON.stringify(patch)}`
      );
    },
    [logActivity]
  );

  const activeChaosCard = CHAOS_CARDS[roundState.chaosCardIndex] || CHAOS_CARDS[0];

  // Sanitized public leaderboard (strictly stripped of any role info)
  const publicLeaderboard = useMemo(() => getPublicLeaderboard(teams), [teams]);

  const zoneLeaderboards = useMemo(() => {
    const map = {};
    ZONES.forEach((z) => {
      map[z.id] = getPublicLeaderboard(teams, z.id);
    });
    return map;
  }, [teams]);

  return (
    <EventContext.Provider
      value={{
        zones: ZONES,
        chaosCards: CHAOS_CARDS,
        activeChaosCard,
        roundState,
        finaleState,
        teams,
        publicLeaderboard,
        zoneLeaderboards,
        clues,
        wildcards,
        conflicts,
        whispers,
        backChannel,
        disputes,
        voteTallies,
        voteRecords,
        sabotageEvents,
        activityLog,
        hintGrants,
        scoreAdjustments,
        zoneSplitMode,
        setZoneSplitMode,
        rolesAssignedAt,
        toasts,
        addToast,
        dismissToast,
        logActivity,
        startRound,
        pauseRound,
        resumeRound,
        panicFreeze,
        toggleReactorAlert,
        trimClueReveal,
        announceChaosCard,
        setRoundNumber,
        approveClue,
        rerollClue,
        reviewWildcard,
        markConflictApplied,
        reviewWhisper,
        confirmZoneEjection,
        grantFreeHint,
        submitDispute,
        adjustTeamScore,
        ruleDispute,
        assignTeamZone,
        runRoleAssignment,
        setFinaleAuthorization,
      }}
    >
      {children}
    </EventContext.Provider>
  );
}

export function useEvent() {
  const ctx = useContext(EventContext);
  if (!ctx) throw new Error('useEvent must be used inside EventProvider');
  return ctx;
}
