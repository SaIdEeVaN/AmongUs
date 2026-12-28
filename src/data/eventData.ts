import { EventStat, PrizeTier, RoundSpec, RuleItem, ScheduleRow } from '@/types';

export const EVENT_HIGHLIGHTS: EventStat[] = [
  {
    label: 'Participants',
    value: '100–120',
    detail: '50–60 two-person teams',
    tone: 'cyan',
  },
  {
    label: 'Game Zones',
    value: '05',
    detail: '10–12 teams per isolated zone',
    tone: 'red',
  },
  {
    label: 'Coding Rounds',
    value: '05',
    detail: '22m coding · 3m clue · 5m vote',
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
    summary: 'Learn the shared application and resolve baseline syntax or functionality defects.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Vote',
  },
  {
    round: 2,
    title: 'Hidden Sabotage',
    summary: 'Investigate complex logic errors and distinguish ordinary bugs from deliberate sabotage.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Vote',
  },
  {
    round: 3,
    title: 'Suspicion Rising',
    summary: 'Validate fixes, compare zone observations, and connect evidence across earlier rounds.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Vote',
  },
  {
    round: 4,
    title: 'Critical Breakdown',
    summary: 'Debug interconnected modules under pressure while surviving Impostors stay hidden.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Vote',
  },
  {
    round: 5,
    title: 'Final Showdown',
    summary: 'Complete the final challenge, decode the last clue, cast final votes, and reveal all roles.',
    duration: '30 min',
    phaseBreakdown: '22m Debug + 3m Clue + 5m Vote',
  },
];

export const EVENT_SCHEDULE: ScheduleRow[] = [
  { activity: 'Welcome, briefing & secret role assignment', duration: '15 min', relativeTime: '00:00 – 00:15' },
  { activity: 'Round 1: System Boot + voting', duration: '30 min', relativeTime: '00:15 – 00:45' },
  { activity: 'Round 2: Hidden Sabotage + voting', duration: '30 min', relativeTime: '00:45 – 01:15' },
  { activity: 'Round 3: Suspicion Rising + voting', duration: '30 min', relativeTime: '01:15 – 01:45' },
  { activity: 'Tactical Intermission / Break', duration: '10 min', relativeTime: '01:45 – 01:55', isBreak: true },
  { activity: 'Round 4: Critical Breakdown + voting', duration: '30 min', relativeTime: '01:55 – 02:25' },
  { activity: 'Round 5: Final Showdown + voting', duration: '30 min', relativeTime: '02:25 – 02:55' },
  { activity: 'Final role reveal, scores & prize ceremony', duration: '15 min', relativeTime: '02:55 – 03:10' },
];

export const PRIZE_POOL: PrizeTier[] = [
  {
    place: '1st Place',
    amount: '₹5,000',
    condition: 'Top surviving Impostor team (or top Crewmate team if all Impostors are ejected)',
  },
  {
    place: '2nd Place',
    amount: '₹3,000',
    condition: 'Second surviving Impostor team or highest-scoring Crewmate squad',
  },
  {
    place: '3rd Place',
    amount: '₹2,000',
    condition: 'Top Crewmate squad when Impostors remain, or 3rd overall Crewmate team',
  },
];

export const EVENT_RULES: RuleItem[] = [
  {
    title: 'Two-Member Squads & Secret Roles',
    description:
      'Teams of two are assigned to one of five independent zones (8 Crewmate & 4 Impostor teams in a 12-team zone). Roles remain strictly confidential.',
    category: 'gameplay',
  },
  {
    title: 'Approved, Reversible Sabotage Only',
    description:
      'Impostors submit controlled modifications to their zone moderator. All sabotage must be reversible, logged, and confined to the zone snapshot.',
    category: 'sabotage',
  },
  {
    title: 'Strict Fair-Play Isolation',
    description:
      'Zero malware, destructive scripts, unauthorized access, or cross-team interference. Organizers restore a known-good snapshot between rounds.',
    category: 'sabotage',
  },
  {
    title: 'Evidence-Backed Clues',
    description:
      'At minute 22 of each round, moderators release a clue derived from code diffs and activity logs to narrow suspects without exposing identities.',
    category: 'gameplay',
  },
  {
    title: 'One-Third Zone Voting',
    description:
      'One vote per active team per round. The team with the most votes is ejected if it holds at least one third of the valid votes. A tie, or Skip in the lead, ejects nobody.',
    category: 'voting',
  },
  {
    title: 'Elimination & Spectate',
    description:
      'Eliminated teams have their true role verified by organizers and cannot cast further votes or submit sabotage requests.',
    category: 'voting',
  },
];

export const SAMPLE_ZONE_TEAMS = [
  { id: 'A01', name: 'CodeBros', status: 'Ready' as const },
  { id: 'A02', name: 'Debuggers', status: 'Ready' as const },
  { id: 'A03', name: 'NullPointers', status: 'Waiting' as const },
  { id: 'A04', name: 'ByteForce', status: 'Ready' as const },
];
