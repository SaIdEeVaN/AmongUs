import { EventStat, PrizeTier, RoundSpec, RuleItem, ScheduleRow } from '@/types';

export const EVENT_HIGHLIGHTS: EventStat[] = [
  {
    label: 'Participants',
    value: '100–120',
    detail: '50–70 two-person teams',
    tone: 'cyan',
  },
  {
    label: 'Game Zones',
    value: '05',
    detail: 'Independent server-balanced zones',
    tone: 'red',
  },
  {
    label: 'Coding Rounds',
    value: '05',
    detail: '22m coding · 3m clue · 5m discussion/vote',
    tone: 'cyan',
  },
  {
    label: 'Total Duration',
    value: '3h 10m',
    detail: 'Briefing to final reveal',
    tone: 'red',
  },
];

export const FIVE_ROUNDS: RoundSpec[] = [
  {
    round: 1,
    title: 'System Boot',
    summary: 'Learn Orbit Mart and resolve baseline syntax and domain defects.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Discussion & Vote',
  },
  {
    round: 2,
    title: 'Hidden Sabotage',
    summary: 'Investigate logic errors and distinguish organic bugs from reversible Impostor patches.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Discussion & Vote',
  },
  {
    round: 3,
    title: 'Suspicion Rising',
    summary: 'Validate fixes, compare zone drops, and correlate diff windows across rounds.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Discussion & Vote',
  },
  {
    round: 4,
    title: 'Critical Breakdown',
    summary: 'Debug interconnected modules under pressure with trimmed clue telemetry.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Discussion & Vote',
  },
  {
    round: 5,
    title: 'Final Showdown',
    summary: 'Survive Last Stand sabotage, submit final fixes, cast final votes, and unlock the reveal wall.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Discussion & Vote',
  },
];

export const EVENT_SCHEDULE: ScheduleRow[] = [
  { activity: '00:00 — Release unlocks & drops begin', duration: '00:00 – 04:00', relativeTime: 'Drop 1 @ 04:00' },
  { activity: '04:00 / 09:00 / 14:00 — Queued sabotage drop windows', duration: 'Every 5m', relativeTime: '04:00 · 09:00 · 14:00' },
  { activity: '20:00 — Clue draft generated for zone moderator', duration: '2 min', relativeTime: '20:00 – 22:00' },
  { activity: '22:00 — Hard stop, auto-upload & verified clue reveal', duration: '3 min', relativeTime: '22:00 – 25:00' },
  { activity: '25:00 — Zone huddle & discussion phase', duration: '2m 30s', relativeTime: '25:00 – 27:30', isBreak: true },
  { activity: '27:30 — Evidence ballot open (locks 29:00)', duration: '1m 30s', relativeTime: '27:30 – 29:00' },
  { activity: '29:00 — Tally resolution & airlock result', duration: '1 min', relativeTime: '29:00 – 30:00' },
];

export const PRIZE_POOL: PrizeTier[] = [
  {
    place: '1st Place',
    amount: '₹5,000',
    condition: 'Assigned dynamically by post-round-5 Impostor survival share (Top Impostor or Top Crewmate)',
  },
  {
    place: '2nd Place',
    amount: '₹3,000',
    condition: 'Second surviving Impostor or top Crewmate depending on final survival threshold',
  },
  {
    place: '3rd Place',
    amount: '₹2,000',
    condition: 'Top Crewmate squad or 3rd overall finisher per official prize distribution bands',
  },
];

export const EVENT_RULES: RuleItem[] = [
  {
    title: 'Two-Member Squads & Secret Roles',
    description:
      'Teams of two enroll by skill tier and are assigned to balanced zones. Hold-to-decrypt role reveal hides automatically after idle timeout.',
    category: 'gameplay',
  },
  {
    title: 'Approved, Reversible Sabotage Only',
    description:
      'Impostors queue menu or vetted wildcard patches dropping at 04:00, 09:00, and 14:00. All patches are server-logged and reversible.',
    category: 'sabotage',
  },
  {
    title: 'Sandboxed Automated Scoring',
    description:
      'Hidden pytest / compiled test suites run strictly server-side inside isolated Docker containers. Visible runs are hints only.',
    category: 'sabotage',
  },
  {
    title: 'Evidence-Backed Clues & Whispers',
    description:
      'Moderators approve clues pointing to modules or drop windows — never team IDs. Screened Ghost Whispers and Smear Tips appear beside them.',
    category: 'gameplay',
  },
  {
    title: 'Plurality Zone Voting (>= 1/3 Floor)',
    description:
      'One vote per active team per round. Ejection requires both the highest vote count and at least one-third of all valid votes; ties eject nobody.',
    category: 'voting',
  },
  {
    title: 'Ghost Fixes & Final Reveal',
    description:
      'Ejected teams cannot vote or sabotage, earn 50% fix points, and may send one 10-word whisper per round. All roles stay hidden until finale.',
    category: 'voting',
  },
];
