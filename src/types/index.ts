export type ScreenId =
  | 'landing'
  | 'register'
  | 'login'
  | 'lobby'
  | 'role-crewmate'
  | 'role-impostor'
  | 'gameplay'
  | 'sabotage'
  | 'clue-reveal'
  | 'voting'
  | 'elimination'
  | 'leaderboard'
  | 'admin';

export type ZoneId = 'A' | 'B' | 'C' | 'D' | 'E';

export type RoleType = 'crewmate' | 'impostor';

export type SuitColor =
  | 'red'
  | 'cyan'
  | 'lime'
  | 'amber'
  | 'violet'
  | 'orange'
  | 'blue'
  | 'pink'
  | 'emerald'
  | 'gold'
  | 'teal'
  | 'slate';

export type GamePhase =
  | 'lobby'
  | 'role-reveal'
  | 'coding'
  | 'clue'
  | 'voting'
  | 'elimination'
  | 'leaderboard';

export type SabotageStatus = 'pending' | 'approved' | 'rejected';

export interface RouteMeta {
  id: ScreenId;
  code: string;
  title: string;
  path: string;
  description: string;
}

export interface EventStat {
  label: string;
  value: string;
  detail: string;
  tone: 'red' | 'cyan';
}

export interface RoundSpec {
  round: number;
  title: string;
  summary: string;
  duration: string;
  phaseBreakdown: string;
}

export interface ScheduleRow {
  activity: string;
  duration: string;
  relativeTime: string;
  isBreak?: boolean;
}

export interface PrizeTier {
  place: string;
  amount: string;
  condition: string;
}

export interface RuleItem {
  title: string;
  description: string;
  category: 'gameplay' | 'sabotage' | 'voting';
}

export interface ParticipantMember {
  name: string;
  email: string;
  handle: string;
}

export interface Team {
  id: string;
  name: string;
  zone: ZoneId;
  college: string;
  contactEmail: string;
  contactPhone: string;
  accessCode: string;
  members: [ParticipantMember, ParticipantMember];
  role: RoleType;
  suitColor: SuitColor;
  ready: boolean;
  eliminated: boolean;
  eliminatedRound?: number;
  score: number;
  fixesCompleted: number;
  sabotagesApproved: number;
  correctVotes: number;
  roundsSurvived: number;
}

export interface CodeFile {
  name: string;
  language: string;
  content: string;
  description: string;
}

export interface TestCase {
  id: string;
  label: string;
  expected: string;
  passed: boolean;
}

export interface RoundChallenge {
  round: number;
  title: string;
  moduleName: string;
  problemStatement: string;
  objectives: string[];
  files: CodeFile[];
  checkFix: (files: Record<string, string>) => {
    passedCount: number;
    results: TestCase[];
  };
  defaultClue: string;
  suspiciousDiff: {
    file: string;
    timestamp: string;
    removed: string;
    added: string;
  };
}

export interface SabotageMission {
  id: string;
  title: string;
  category: string;
  riskLevel: 'Low' | 'Medium' | 'High';
  targetFile: string;
  description: string;
  starterPatch: string;
  clueHint: string;
}

export interface SabotageRequest {
  id: string;
  teamId: string;
  teamName: string;
  zone: ZoneId;
  round: number;
  missionTitle: string;
  targetFile: string;
  codeSnippet: string;
  status: SabotageStatus;
  submittedAt: string;
  moderatorNote?: string;
}

export interface VoteRecord {
  voterTeamId: string;
  targetTeamId: string | 'SKIP';
}

export interface EliminationResult {
  round: number;
  zone: ZoneId;
  eliminatedTeamId: string | null;
  eliminatedTeamName: string | null;
  revealedRole: RoleType | null;
  reason: string;
  totalActiveVoters: number;
  totalVotesCast: number;
  tally: Record<string, number>;
}

export interface ActivityLog {
  id: string;
  timestamp: string;
  zone: ZoneId | 'ALL';
  type: 'info' | 'sabotage' | 'clue' | 'vote' | 'elimination' | 'admin';
  message: string;
}

export interface ScoringConfig {
  fixPoints: number;
  sabotagePoints: number;
  correctVotePoints: number;
  survivalBonus: number;
}

export interface ZoneState {
  id: ZoneId;
  name: string;
  moderator: string;
  phase: GamePhase;
  status: 'Active' | 'Paused' | 'Waiting';
  clueText: string;
  clueRevealed: boolean;
  votingOpen: boolean;
}
