/**
 * The vote rule, the same as server/amongus/rules/voting.py: the team with the most votes is ejected if
 * it holds at least one third of the valid votes. A tie for the lead ejects nobody. Skip is a valid vote,
 * but it cannot eject anyone, and a Skip count level with or above the leader means no ejection.
 *
 * Keep this file free of imports: `npm test` loads it with Node directly.
 */
export const SKIP = 'SKIP';
export const VOTE_FLOOR = { numerator: 1, denominator: 3 } as const;

export type TallyReason = 'ejected' | 'tie' | 'floor' | 'skip' | 'no_votes';

export interface VoteTally {
  ejected: string | null;
  reason: TallyReason;
  /** Every counted ballot, Skip included. */
  valid: number;
  skips: number;
  /** Votes per team, Skip not included. */
  counts: Record<string, number>;
  /** Votes held by the leading team. */
  top: number;
}

/** The fewest votes that reach the floor when `valid` ballots are cast. */
export function votesNeeded(valid: number): number {
  return Math.max(1, Math.ceil((valid * VOTE_FLOOR.numerator) / VOTE_FLOOR.denominator));
}

/** `targets` holds one entry per ballot: a team id, or SKIP. Pass only ballots from teams that may vote. */
export function tallyVotes(targets: readonly string[]): VoteTally {
  const counts: Record<string, number> = {};
  let skips = 0;
  for (const target of targets) {
    if (target === SKIP) skips += 1;
    else counts[target] = (counts[target] || 0) + 1;
  }

  const valid = targets.length;
  const top = Math.max(0, ...Object.values(counts));
  const result = { ejected: null, valid, skips, counts, top };
  if (valid === 0) return { ...result, reason: 'no_votes' };
  if (top === 0 || skips > top) return { ...result, reason: 'skip' };

  const leaders = Object.keys(counts).filter((team) => counts[team] === top);
  if (skips === top || leaders.length > 1) return { ...result, reason: 'tie' };
  if (top * VOTE_FLOOR.denominator < valid * VOTE_FLOOR.numerator) return { ...result, reason: 'floor' };
  return { ...result, ejected: leaders[0], reason: 'ejected' };
}

/** One plain sentence for the result screen and the organizer's toast. */
export function describeTally({ reason, top, valid }: VoteTally): string {
  switch (reason) {
    case 'ejected':
      return `Most votes in the zone: ${top} of ${valid} valid votes (at least ${votesNeeded(valid)} needed, one third).`;
    case 'tie':
      return 'The vote ended in a tie for the lead, so no team was ejected.';
    case 'skip':
      return 'Skip led the vote, so no team was ejected.';
    case 'floor':
      return `The leader held ${top} of ${valid} valid votes, under one third, so no team was ejected.`;
    case 'no_votes':
      return 'No votes were cast, so no team was ejected.';
  }
}
