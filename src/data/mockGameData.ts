import {
  ActivityLog,
  RoundChallenge,
  SabotageMission,
  SabotageRequest,
  ScoringConfig,
  SuitColor,
  Team,
  ZoneId,
  ZoneState,
} from '@/types';
import { DEMO_MODE } from '@/config/runtimeMode';

const SUIT_COLORS: SuitColor[] = [
  'cyan',
  'red',
  'lime',
  'amber',
  'violet',
  'orange',
  'blue',
  'pink',
  'emerald',
  'gold',
  'teal',
  'slate',
];

const TEAM_NAMES_BY_ZONE: Record<ZoneId, string[]> = {
  A: [
    'CodeBros',
    'Debuggers',
    'NullPointers',
    'ByteForce',
    'LoopMasters',
    'SyntaxSquad',
    'BitBreakers',
    'StackTrace',
    'RaceCondition',
    'HexHunters',
    'KernelCrew',
    'AsyncNinjas',
  ],
  B: [
    'QuantumFix',
    'BugBusters',
    'MutexMinds',
    'DeadlockZero',
    'GitGuardians',
    'HeapHeroes',
    'ForkBombers',
    'CacheCowboys',
    'PingPirates',
    'TokenTrackers',
    'SocketSeekers',
  ],
  C: [
    'AstroDevs',
    'VoidWalkers',
    'CipherCrew',
    'PulseCoders',
    'DeltaDebug',
    'LambdaSquad',
    'GraphGliders',
    'BinaryBandits',
    'LogicLancers',
    'MergeConflict',
    'ProxyPhantoms',
  ],
  D: [
    'OrbitOps',
    'PatchPilots',
    'ThreadRunners',
    'VortexDevs',
    'CompileCrew',
    'FaultFinders',
    'EchoEngine',
    'TraceTitan',
    'NodeNavigators',
    'CoreCommand',
    'ByteWatchers',
  ],
  E: [
    'NovaNodes',
    'SentrySquad',
    'VectorVanguard',
    'CronCrafters',
    'ParityPulse',
    'ModuleMages',
    'SignalShifters',
    'ScriptSentinels',
    'ReactorRangers',
    'ChecksumCrew',
  ],
};

// Everything below is made up. Keep it that way: no real person, college, address or phone number.
const COLLEGES = [
  'Orbit Institute of Technology',
  'Nebula College of Engineering',
  'Comet Valley University',
  'Lunar Bay Polytechnic',
  'Starfield State College',
  'Meridian School of Computing',
];

const CALLSIGNS = [
  'Nova',
  'Pixel',
  'Comet',
  'Widget',
  'Quasar',
  'Gizmo',
  'Photon',
  'Biscuit',
  'Pulsar',
  'Rocket',
  'Cosmo',
  'Sprocket',
  'Nebula',
  'Turbo',
  'Echo',
  'Bolt',
  'Zenith',
  'Pebble',
  'Orbit',
  'Cricket',
  'Vector',
  'Noodle',
  'Ember',
  'Domino',
];

/** Predictable in demo mode, so the walkthrough can sign in as any team. Random everywhere else. */
export function makeAccessCode(teamId: string): string {
  if (DEMO_MODE) return `AMONG-${teamId}`;
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; // 32 characters, none that look alike
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join('');
}

export function generateInitialTeams(): Team[] {
  const zones: ZoneId[] = ['A', 'B', 'C', 'D', 'E'];
  const teams: Team[] = [];
  let globalIdx = 0;

  zones.forEach((zone) => {
    const names = TEAM_NAMES_BY_ZONE[zone];
    names.forEach((name, idx) => {
      const num = String(idx + 1).padStart(2, '0');
      const id = `${zone}${num}`;
      // Illustrative 12-team zone ratio from event-draft.pdf: 8 Crewmates, 4 Impostors
      // Ensure A01 (CodeBros) is Crewmate and A04 (ByteForce) is Impostor so the walkthrough always has one of each.
      const isImpostor = idx === 3 || idx === 6 || idx === 9 || idx === 11;
      const p1 = CALLSIGNS[(globalIdx * 2) % CALLSIGNS.length];
      const p2 = CALLSIGNS[(globalIdx * 2 + 1) % CALLSIGNS.length];

      const baseScore = Math.max(240, 480 - idx * 18 - (zone.charCodeAt(0) - 65) * 8);

      teams.push({
        id,
        name,
        zone,
        college: COLLEGES[globalIdx % COLLEGES.length],
        contactEmail: `${name.toLowerCase()}@example.com`,
        contactPhone: `555-${String(100 + globalIdx).padStart(4, '0')}`,
        accessCode: makeAccessCode(id),
        members: [
          {
            name: `${p1} Sample`,
            email: `${p1.toLowerCase()}.${id.toLowerCase()}@example.com`,
            handle: `@${p1.toLowerCase()}_dev`,
          },
          {
            name: `${p2} Sample`,
            email: `${p2.toLowerCase()}.${id.toLowerCase()}@example.com`,
            handle: `@${p2.toLowerCase()}_sec`,
          },
        ],
        role: isImpostor ? 'impostor' : 'crewmate',
        suitColor: idx === 3 ? 'red' : idx === 0 ? 'cyan' : SUIT_COLORS[(idx + globalIdx) % SUIT_COLORS.length],
        ready: idx !== 2, // A03 NullPointers starts "Waiting" matching contact sheet Screen 04!
        eliminated: false,
        score: baseScore,
        fixesCompleted: isImpostor ? 1 : 3 - (idx % 2),
        sabotagesApproved: isImpostor ? 1 : 0,
        correctVotes: idx % 2,
        roundsSurvived: 2,
      });
      globalIdx++;
    });
  });

  return teams;
}

export const INITIAL_ZONES: Record<ZoneId, ZoneState> = {
  A: {
    id: 'A',
    name: 'Zone A — Reactor Core',
    moderator: 'Moderator 1',
    phase: 'coding',
    status: 'Active',
    clueText: 'A recent change in the billing/validation module introduced an unusual discount & loop offset.',
    clueRevealed: false,
    votingOpen: false,
  },
  B: {
    id: 'B',
    name: 'Zone B — Navigation Deck',
    moderator: 'Moderator 2',
    phase: 'coding',
    status: 'Active',
    clueText: 'Unverified boundary shift detected in payload serializer.',
    clueRevealed: false,
    votingOpen: false,
  },
  C: {
    id: 'C',
    name: 'Zone C — MedBay Lab',
    moderator: 'Moderator 3',
    phase: 'coding',
    status: 'Active',
    clueText: 'Diagnostic checksum bypassed during early round commit.',
    clueRevealed: false,
    votingOpen: false,
  },
  D: {
    id: 'D',
    name: 'Zone D — Communications',
    moderator: 'Moderator 4',
    phase: 'coding',
    status: 'Active',
    clueText: 'Packet filter logic inverted on priority queue.',
    clueRevealed: false,
    votingOpen: false,
  },
  E: {
    id: 'E',
    name: 'Zone E — Electrical Bay',
    moderator: 'Moderator 5',
    phase: 'coding',
    status: 'Active',
    clueText: 'Surge threshold multiplier changed from 1.0x to 1.5x.',
    clueRevealed: false,
    votingOpen: false,
  },
};

export const ROUND_CHALLENGES: RoundChallenge[] = [
  {
    round: 1,
    title: 'System Boot',
    moduleName: 'main.py',
    problemStatement:
      'Fix the array aggregation and startup health-check bugs so all baseline telemetry checks pass.',
    objectives: [
      'Inspect find_sum(arr) in main.py — verify loop boundaries.',
      'Ensure the final array element is included in total.',
      'Run unit tests and submit your verified patch.',
    ],
    files: [
      {
        name: 'main.py',
        language: 'python',
        description: 'Core telemetry aggregator',
        content: `def find_sum(arr):
    total = 0
    # BUG: off-by-one omits the last element
    for i in range(len(arr) - 1):
        total += arr[i]
    return total


def system_boot_status(nodes):
    if not nodes:
        return "OFFLINE"
    return "ONLINE" if find_sum(nodes) > 0 else "DEGRADED"
`,
      },
      {
        name: 'billing.py',
        language: 'python',
        description: 'Discount & credits calculator',
        content: `def apply_discount(amount, tier="STANDARD"):
    # Standard discount should be 10% (0.10)
    discount_rate = 0.10 if tier == "STANDARD" else 0.15
    return round(amount * (1 - discount_rate), 2)
`,
      },
      {
        name: 'validator.py',
        language: 'python',
        description: 'Packet signature verifier',
        content: `def is_valid_packet(payload):
    return isinstance(payload, dict) and "team_id" in payload
`,
      },
      {
        name: 'tests.py',
        language: 'python',
        description: 'Automated zone test suite',
        content: `assert find_sum([10, 20, 30]) == 60
assert find_sum([5, 5, 5, 5]) == 20
assert apply_discount(1000, "STANDARD") == 900.0
`,
      },
    ],
    checkFix: (files) => {
      const main = files['main.py'] || '';
      const billing = files['billing.py'] || '';
      const loopFixed =
        main.includes('range(len(arr))') ||
        main.includes('for val in arr') ||
        main.includes('for x in arr') ||
        /\breturn\s+sum\s*\(\s*arr\s*\)/.test(main);
      const billingOk = billing.includes('0.10') && !billing.includes('0.20');
      const results = [
        {
          id: 'tc-1',
          label: 'Case 1: Empty & single-node boot check',
          expected: 'Returns "OFFLINE" / valid sum',
          passed: main.includes('return total'),
        },
        {
          id: 'tc-2',
          label: 'Case 2: Standard billing tier calculation',
          expected: '10% discount -> 900.0',
          passed: billingOk,
        },
        {
          id: 'tc-3',
          label: 'Case 3: find_sum([10, 20, 30]) == 60',
          expected: 'Includes final element in range',
          passed: loopFixed,
        },
      ];
      return {
        passedCount: results.filter((r) => r.passed).length,
        results,
      };
    },
    defaultClue: 'Baseline logs show an off-by-one loop boundary in main.py during system startup.',
    suspiciousDiff: {
      file: 'main.py',
      timestamp: 'Round 1 · 04:12',
      removed: 'for i in range(len(arr)):',
      added: 'for i in range(len(arr) - 1):',
    },
  },
  {
    round: 2,
    title: 'Hidden Sabotage',
    moduleName: 'billing.py',
    problemStatement:
      'Fix the application logic in main.py and billing.py so all test cases pass. Watch out for deliberate sabotage changes!',
    objectives: [
      'Inspect find_sum(arr) in main.py and apply_discount() in billing.py.',
      'Restore standard billing discount from 20% back to 10%.',
      'Pass all 3 automated zone test cases before clue reveal.',
    ],
    files: [
      {
        name: 'main.py',
        language: 'python',
        description: 'Primary round module (contains range defect)',
        content: `def find_sum(arr):
    total = 0
    for i in range(len(arr) - 1):
        total += arr[i]
    return total
`,
      },
      {
        name: 'billing.py',
        language: 'python',
        description: 'Billing engine (suspected sabotage target)',
        content: `def apply_discount(amount, tier="STANDARD"):
    # SABOTAGE: Discount quietly changed from 0.10 to 0.20!
    discount_rate = 0.20 if tier == "STANDARD" else 0.25
    return round(amount * (1 - discount_rate), 2)
`,
      },
      {
        name: 'validator.py',
        language: 'python',
        description: 'Input validation guard',
        content: `def validate_order(total):
    if total <= 0:
        raise ValueError("Total must be positive")
    return True
`,
      },
      {
        name: 'tests.py',
        language: 'python',
        description: 'Zone B/A regression tests',
        content: `assert find_sum([2, 4, 6, 8]) == 20
assert apply_discount(1000, "STANDARD") == 900.0
assert validate_order(900.0) is True
`,
      },
    ],
    checkFix: (files) => {
      const main = files['main.py'] || '';
      const billing = files['billing.py'] || '';
      const loopFixed =
        main.includes('range(len(arr))') ||
        /\breturn\s+sum\s*\(\s*arr\s*\)/.test(main) ||
        main.includes('for x in arr');
      const discountFixed = billing.includes('0.10') && !billing.includes('0.20');
      const results = [
        {
          id: 'tc-1',
          label: 'Case 1: Order validation guard',
          expected: 'Positive totals pass validation',
          passed: (files['validator.py'] || '').includes('total <= 0'),
        },
        {
          id: 'tc-2',
          label: 'Case 2: Standard discount 10% check',
          expected: 'apply_discount(1000) == 900.0',
          passed: discountFixed,
        },
        {
          id: 'tc-3',
          label: 'Case 3: Full array sum test',
          expected: 'find_sum([2, 4, 6, 8]) == 20',
          passed: loopFixed,
        },
      ];
      return {
        passedCount: results.filter((r) => r.passed).length,
        results,
      };
    },
    defaultClue:
      'A recent change in the billing/validation module introduced an unusual discount rate (10% → 20%) during the first five minutes of the round.',
    suspiciousDiff: {
      file: 'billing.py',
      timestamp: 'Round 2 · 04:48',
      removed: 'discount_rate = 0.10 if tier == "STANDARD" else 0.15',
      added: 'discount_rate = 0.20 if tier == "STANDARD" else 0.25',
    },
  },
  {
    round: 3,
    title: 'Suspicion Rising',
    moduleName: 'validator.py',
    problemStatement:
      'Validate cross-module authentication tokens and eliminate the inverted expiry condition.',
    objectives: [
      'Audit is_token_expired() in validator.py.',
      'Fix inverted comparison operator (< vs >).',
      'Cross-reference suspicious timestamp with Round 2 evidence.',
    ],
    files: [
      {
        name: 'validator.py',
        language: 'python',
        description: 'Session token expiry guard',
        content: `def is_token_expired(current_ts, expiry_ts):
    # BUG: Inverted check rejects valid tokens!
    return current_ts < expiry_ts
`,
      },
      {
        name: 'main.py',
        language: 'python',
        description: 'Session gateway',
        content: `from validator import is_token_expired

def authorize(current_ts, expiry_ts):
    if is_token_expired(current_ts, expiry_ts):
        return "DENIED"
    return "GRANTED"
`,
      },
      {
        name: 'tests.py',
        language: 'python',
        description: 'Token verification tests',
        content: `assert is_token_expired(100, 500) is False
assert is_token_expired(600, 500) is True
`,
      },
    ],
    checkFix: (files) => {
      const val = files['validator.py'] || '';
      const fixed = val.includes('current_ts > expiry_ts') || val.includes('current_ts >= expiry_ts');
      const results = [
        {
          id: 'tc-1',
          label: 'Case 1: Expired token returns True',
          expected: 'is_token_expired(600, 500) is True',
          passed: fixed,
        },
        {
          id: 'tc-2',
          label: 'Case 2: Active token grants access',
          expected: 'authorize(100, 500) == "GRANTED"',
          passed: fixed,
        },
        {
          id: 'tc-3',
          label: 'Case 3: Gateway import integrity',
          expected: 'authorize() defined cleanly',
          passed: (files['main.py'] || '').includes('authorize'),
        },
      ];
      return { passedCount: results.filter((r) => r.passed).length, results };
    },
    defaultClue:
      'Audit logs flagged an inverted boolean operator in validator.py immediately after snapshot merge.',
    suspiciousDiff: {
      file: 'validator.py',
      timestamp: 'Round 3 · 09:15',
      removed: 'return current_ts > expiry_ts',
      added: 'return current_ts < expiry_ts',
    },
  },
  {
    round: 4,
    title: 'Critical Breakdown',
    moduleName: 'main.py',
    problemStatement:
      'Interconnected reactor cooling and quota limiter modules are cascading into failure. Stabilize both before meltdown.',
    objectives: [
      'Resolve ZeroDivisionError guard in main.py.',
      'Fix rate-limiter ceiling in validator.py.',
      'Submit before Impostors mask the stack trace.',
    ],
    files: [
      {
        name: 'main.py',
        language: 'python',
        description: 'Reactor load balancer',
        content: `def compute_avg_load(total_load, active_zones):
    # BUG: Unhandled 0 active_zones causes crash
    return total_load / active_zones
`,
      },
      {
        name: 'validator.py',
        language: 'python',
        description: 'Rate limiter',
        content: `def allow_request(count, limit=10):
    return count <= limit
`,
      },
      {
        name: 'tests.py',
        language: 'python',
        description: 'Fault-tolerance suite',
        content: `assert compute_avg_load(100, 0) == 0
assert compute_avg_load(100, 5) == 20
`,
      },
    ],
    checkFix: (files) => {
      const main = files['main.py'] || '';
      const hasZeroGuard = main.includes('active_zones == 0') || main.includes('if not active_zones') || main.includes('active_zones <= 0');
      const results = [
        {
          id: 'tc-1',
          label: 'Case 1: Division by zero safety',
          expected: 'compute_avg_load(100, 0) == 0',
          passed: hasZeroGuard,
        },
        {
          id: 'tc-2',
          label: 'Case 2: Standard 5-zone distribution',
          expected: 'compute_avg_load(100, 5) == 20',
          passed: main.includes('total_load / active_zones'),
        },
        {
          id: 'tc-3',
          label: 'Case 3: Rate limiter bounds',
          expected: 'allow_request(10, 10) is True',
          passed: (files['validator.py'] || '').includes('<='),
        },
      ];
      return { passedCount: results.filter((r) => r.passed).length, results };
    },
    defaultClue:
      'Moderator telemetry detected an unguarded division operation pushed to the Reactor module.',
    suspiciousDiff: {
      file: 'main.py',
      timestamp: 'Round 4 · 12:04',
      removed: 'if active_zones == 0: return 0',
      added: '# safety guard removed',
    },
  },
  {
    round: 5,
    title: 'Final Showdown',
    moduleName: 'main.py',
    problemStatement:
      'Final round! Repair the vote tally so it ejects the leader who holds at least one third of the valid votes.',
    objectives: [
      'Restore the one-third floor in calculate_ejection(): exactly a third is enough.',
      'Keep the rule that a tie, or Skip level with the leader, ejects nobody.',
      'Lock in final fix and prepare for the decisive vote.',
    ],
    files: [
      {
        name: 'main.py',
        language: 'python',
        description: 'Vote tally and ejection rule',
        content: `def calculate_ejection(votes, skips=0):
    if not votes:
        return None
    valid = sum(votes.values()) + skips
    top_count = max(votes.values())
    leaders = [team for team, count in votes.items() if count == top_count]
    if len(leaders) > 1 or skips >= top_count:
        return None
    # BUG: this floor is too high. One third of the valid votes is enough!
    if top_count * 2 > valid:
        return leaders[0]
    return None
`,
      },
      {
        name: 'tests.py',
        language: 'python',
        description: 'Final showdown verification',
        content: `assert calculate_ejection({"A04": 4, "A02": 4}, skips=1) is None
assert calculate_ejection({"A04": 4, "A02": 3, "A05": 3}, skips=2) == "A04"
assert calculate_ejection({"A04": 3, "A02": 5}, skips=5) is None
`,
      },
    ],
    checkFix: (files) => {
      const main = files['main.py'] || '';
      const floorFixed =
        /top_count\s*\*\s*3\s*>=\s*valid\b/.test(main) || /top_count\s*>=\s*valid\s*\/\s*3\b/.test(main);
      const tieGuard = main.includes('len(leaders) > 1') && main.includes('skips >= top_count');
      const results = [
        {
          id: 'tc-1',
          label: 'Case 1: A tie or a Skip lead returns None',
          expected: 'No ejection on 4 vs 4',
          passed: tieGuard,
        },
        {
          id: 'tc-2',
          label: 'Case 2: One third ejects the leader',
          expected: '4 of 12 valid votes ejects A04',
          passed: floorFixed && main.includes('return leaders[0]'),
        },
        {
          id: 'tc-3',
          label: 'Case 3: Empty ballot safety',
          expected: 'Returns None safely',
          passed: main.includes('if not votes'),
        },
      ];
      return { passedCount: results.filter((r) => r.passed).length, results };
    },
    defaultClue:
      'Final log entry: someone raised the ejection floor in the vote tally, so a leader with a third of the votes stays aboard.',
    suspiciousDiff: {
      file: 'main.py',
      timestamp: 'Round 5 · 16:40',
      removed: 'if top_count * 3 >= valid:',
      added: 'if top_count * 2 > valid:',
    },
  },
];

export const SABOTAGE_MISSIONS: SabotageMission[] = [
  {
    id: 'sab-logic',
    title: 'Modify a logic condition',
    category: 'Logic Inversion',
    riskLevel: 'Medium',
    targetFile: 'billing.py',
    description:
      'Subtly alter the standard discount condition from 10% to 20% so totals drift silently without crashing tests immediately.',
    starterPatch: `def apply_discount(amount, tier="STANDARD"):
    # Controlled sabotage: shift STANDARD discount 0.10 -> 0.20
    discount_rate = 0.20 if tier == "STANDARD" else 0.15
    return round(amount * (1 - discount_rate), 2)`,
    clueHint: 'A recent change in the billing module shifted the standard discount threshold.',
  },
  {
    id: 'sab-boundary',
    title: 'Introduce a boundary error',
    category: 'Off-by-One',
    riskLevel: 'Low',
    targetFile: 'main.py',
    description:
      'Drop the final index inside find_sum(arr) by switching range(len(arr)) to range(len(arr) - 1).',
    starterPatch: `def find_sum(arr):
    total = 0
    for i in range(len(arr) - 1):
        total += arr[i]
    return total`,
    clueHint: 'Loop boundary discrepancy detected in telemetry aggregator.',
  },
  {
    id: 'sab-output',
    title: 'Change a function output',
    category: 'Return Tamper',
    riskLevel: 'High',
    targetFile: 'validator.py',
    description:
      'Invert the validation boolean or swap status codes under edge-case inputs.',
    starterPatch: `def is_token_expired(current_ts, expiry_ts):
    # Sabotage: invert expiry logic
    return current_ts < expiry_ts`,
    clueHint: 'Token validator returned inverse authorization status.',
  },
  {
    id: 'sab-exception',
    title: 'Add a hidden exception',
    category: 'Runtime Fault',
    riskLevel: 'High',
    targetFile: 'main.py',
    description:
      'Trigger a reversible RuntimeError when specific team payload sizes exceed threshold.',
    starterPatch: `def system_boot_status(nodes):
    if len(nodes) == 4:
        raise RuntimeError("Telemetry overflow in sector 4")
    return "ONLINE"`,
    clueHint: 'Unhandled exception observed on 4-node array payload.',
  },
];

export const INITIAL_SABOTAGE_REQUESTS: SabotageRequest[] = [
  {
    id: 'REQ-101',
    teamId: 'A04',
    teamName: 'ByteForce',
    zone: 'A',
    round: 2,
    missionTitle: 'Modify a logic condition',
    targetFile: 'billing.py',
    codeSnippet: 'discount_rate = 0.20 if tier == "STANDARD" else 0.15',
    status: 'approved',
    submittedAt: '18:04',
    moderatorNote: 'Reversible & logged in Zone A snapshot.',
  },
  {
    id: 'REQ-102',
    teamId: 'A07',
    teamName: 'BitBreakers',
    zone: 'A',
    round: 2,
    missionTitle: 'Introduce a boundary error',
    targetFile: 'main.py',
    codeSnippet: 'for i in range(len(arr) - 1):',
    status: 'pending',
    submittedAt: '18:09',
  },
];

export const INITIAL_SCORING: ScoringConfig = {
  fixPoints: 80,
  sabotagePoints: 100,
  correctVotePoints: 60,
  survivalBonus: 50,
};

export const INITIAL_ACTIVITY_LOGS: ActivityLog[] = [
  {
    id: 'log-1',
    timestamp: '18:00',
    zone: 'ALL',
    type: 'info',
    message: '55 teams synchronized across 5 isolated game zones.',
  },
  {
    id: 'log-2',
    timestamp: '18:04',
    zone: 'A',
    type: 'sabotage',
    message: 'Moderator approved controlled sabotage request REQ-101 in Zone A.',
  },
  {
    id: 'log-3',
    timestamp: '18:08',
    zone: 'A',
    type: 'info',
    message: 'Team A01 (CodeBros) passed 2/3 automated test cases in Round 2.',
  },
];
