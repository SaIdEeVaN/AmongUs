// Strict privacy boundary for public-facing screens (Global Projector & pre-finale views).
// Ensures private role fields are stripped before leaving the data layer.

export function sanitizeTeamForProjector(team) {
  if (!team) return null;
  return {
    id: team.id,
    name: team.name,
    callsign: team.callsign,
    zoneId: team.zoneId,
    zoneName: team.zoneName,
    color: team.color,
    score: Number(team.score) || 0,
    previousRank: team.previousRank ?? null,
    tasksCompleted: Number(team.tasksCompleted) || 0,
    streak: Number(team.streak) || 0,
    status: team.isEjected ? 'Ejected' : team.status === 'Disqualified' ? 'Disqualified' : 'Active',
    isEjected: Boolean(team.isEjected),
    ejectedRound: team.ejectedRound ?? null,
    isDisqualified: Boolean(team.isDisqualified),
  };
}

export function getPublicLeaderboard(teams, zoneId = null) {
  const filtered = zoneId ? teams.filter((t) => t.zoneId === zoneId) : teams;
  const sanitized = filtered.map(sanitizeTeamForProjector);
  return sanitized
    .sort((a, b) => {
      if (a.isDisqualified !== b.isDisqualified) return a.isDisqualified ? 1 : -1;
      if (b.score !== a.score) return b.score - a.score;
      return b.tasksCompleted - a.tasksCompleted;
    })
    .map((team, idx) => ({ ...team, rank: idx + 1 }));
}

export function sanitizeSabotageForReplay(event, revealAuthorsAuthorized) {
  return {
    id: event.id,
    zoneId: event.zoneId,
    zoneName: event.zoneName,
    round: event.round,
    timestamp: event.timestamp,
    elapsedMinutes: event.elapsedMinutes,
    type: event.type,
    severity: event.severity,
    targetModule: event.targetModule,
    summary: event.summary,
    details: event.details,
    outcome: event.outcome,
    authorTeamId: revealAuthorsAuthorized ? event.authorTeamId : null,
    authorTeamName: revealAuthorsAuthorized ? event.authorTeamName : 'REDACTED — Awaiting Finale Authorization',
  };
}

export function sanitizeTextAgainstRoleLeak(text) {
  if (!text) return '';
  return String(text)
    .replace(/\b(impostor|detective|engineer|crewmate)\b/gi, '[REDACTED]');
}
