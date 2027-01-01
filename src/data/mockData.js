export const EVENT_META = {
  title: 'AMONG US - CODE. CONFUSE. DETECT',
  subtitle: 'Live Competitive Coding & Social Deduction Championship',
  venue: 'Main Reactor Arena',
  eventDate: 'December 28, 2026',
  edition: 'Season IV — Orbital Finals',
};

export const ZONES = [
  { id: 'alpha', code: 'ZONE-A', name: 'Alpha Deck', deck: 'Reactor Core', moderatorName: 'Capt. Elena Voss', color: '#00D9F5' },
  { id: 'beta', code: 'ZONE-B', name: 'Beta Bay', deck: 'Navigation Bridge', moderatorName: 'Lt. Rohan Kulkarni', color: '#38BDF8' },
  { id: 'gamma', code: 'ZONE-C', name: 'Gamma Lab', deck: 'Medbay Wing', moderatorName: 'Spec. Maya Chen', color: '#F5C928' },
  { id: 'delta', code: 'ZONE-D', name: 'Delta Engine', deck: 'Electrical Grid', moderatorName: 'Cmdr. Tariq Hassan', color: '#FB7185' },
  { id: 'epsilon', code: 'ZONE-E', name: 'Epsilon Comms', deck: 'Comms Array', moderatorName: 'Ens. Clara Lindqvist', color: '#34D399' },
];

export const CHAOS_CARDS = [
  {
    id: 'chaos-1',
    code: 'CC-04',
    title: 'O₂ Filter Desync',
    severity: 'HIGH',
    durationLabel: '08:00 Active Window',
    description:
      'All public console diagnostics drop line numbers for the next eight minutes. Teams must cross-check module diffs using unit tests only.',
  },
  {
    id: 'chaos-2',
    code: 'CC-07',
    title: 'Blackout Relay',
    severity: 'CRITICAL',
    durationLabel: '05:00 Active Window',
    description:
      'Back-channel timestamps blur to 60-second buckets. Zone moderators freeze automatic clue broadcasts until manual approval completes.',
  },
  {
    id: 'chaos-3',
    code: 'CC-09',
    title: 'Mirror Commit',
    severity: 'MEDIUM',
    durationLabel: '10:00 Active Window',
    description:
      'Wildcard diffs are reviewed in reverse alphabetical order. Bonus points stay locked until the judges clear the round verification queue.',
  },
  {
    id: 'chaos-4',
    code: 'CC-12',
    title: 'Airlock Audit',
    severity: 'HIGH',
    durationLabel: '06:00 Active Window',
    description:
      'Every team gets one rapid floor-check clarification. Emergency meeting timers remain locked at 20 seconds per team.',
  },
];

export const INITIAL_TEAMS = [
  // Zone Alpha
  { id: 'T01', name: 'NullPointer Nova', callsign: 'NPN-01', zoneId: 'alpha', zoneName: 'Alpha Deck', color: '#00D9F5', score: 485, previousRank: 1, tasksCompleted: 9, streak: 4, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Aarav N.', 'Diya R.', 'Kabir S.'] },
  { id: 'T02', name: 'RedShift Phantoms', callsign: 'RSP-02', zoneId: 'alpha', zoneName: 'Alpha Deck', color: '#FF343E', score: 440, previousRank: 3, tasksCompleted: 8, streak: 2, role: 'IMPOSTOR', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Meera P.', 'Vikram J.', 'Dev T.'] },
  { id: 'T03', name: 'Quantum Segfault', callsign: 'QSF-03', zoneId: 'alpha', zoneName: 'Alpha Deck', color: '#F5C928', score: 390, previousRank: 5, tasksCompleted: 7, streak: 1, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Nisha V.', 'Arjun M.', 'Kiran L.'] },
  { id: 'T04', name: 'Stacktrace Raiders', callsign: 'STR-04', zoneId: 'alpha', zoneName: 'Alpha Deck', color: '#10B981', score: 310, previousRank: 11, tasksCompleted: 6, streak: 0, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Riya B.', 'Samir K.', 'Tina D.'] },

  // Zone Beta
  { id: 'T05', name: 'Orbital Mutex', callsign: 'OMX-05', zoneId: 'beta', zoneName: 'Beta Bay', color: '#38BDF8', score: 465, previousRank: 2, tasksCompleted: 9, streak: 3, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Pranav G.', 'Zoya A.', 'Harsh C.'] },
  { id: 'T06', name: 'Airlock Syndicate', callsign: 'ALS-06', zoneId: 'beta', zoneName: 'Beta Bay', color: '#FB7185', score: 405, previousRank: 4, tasksCompleted: 8, streak: 2, role: 'IMPOSTOR', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Sanya M.', 'Ritesh O.', 'Neha K.'] },
  { id: 'T07', name: 'Async Crew', callsign: 'ASC-07', zoneId: 'beta', zoneName: 'Beta Bay', color: '#A78BFA', score: 360, previousRank: 8, tasksCompleted: 7, streak: 1, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Aditya P.', 'Kavya N.', 'Ishan R.'] },
  { id: 'T08', name: 'Deadlock Drift', callsign: 'DLD-08', zoneId: 'beta', zoneName: 'Beta Bay', color: '#F97316', score: 265, previousRank: 14, tasksCompleted: 5, streak: 0, role: 'CREWMATE', status: 'Ejected', isEjected: true, isDisqualified: false, ejectedRound: 1, members: ['Varun S.', 'Pooja H.', 'Omkar B.'] },

  // Zone Gamma
  { id: 'T09', name: 'Medbay Patchers', callsign: 'MBP-09', zoneId: 'gamma', zoneName: 'Gamma Lab', color: '#34D399', score: 430, previousRank: 6, tasksCompleted: 8, streak: 3, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Tanvi L.', 'Rohan D.', 'Siddharth M.'] },
  { id: 'T10', name: 'Ghost Protocol', callsign: 'GPR-10', zoneId: 'gamma', zoneName: 'Gamma Lab', color: '#F43F5E', score: 385, previousRank: 7, tasksCompleted: 7, streak: 2, role: 'IMPOSTOR', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Ananya K.', 'Kunal P.', 'Esha G.'] },
  { id: 'T11', name: 'Bitflip Brigade', callsign: 'BFB-11', zoneId: 'gamma', zoneName: 'Gamma Lab', color: '#FBBF24', score: 335, previousRank: 10, tasksCompleted: 6, streak: 1, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Nikhil V.', 'Shreya S.', 'Yash R.'] },
  { id: 'T12', name: 'Heap Overflow', callsign: 'HOF-12', zoneId: 'gamma', zoneName: 'Gamma Lab', color: '#60A5FA', score: 295, previousRank: 13, tasksCompleted: 6, streak: 0, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Isha T.', 'Manav J.', 'Rehan K.'] },

  // Zone Delta
  { id: 'T13', name: 'Voltage Vectors', callsign: 'VVX-13', zoneId: 'delta', zoneName: 'Delta Engine', color: '#FACC15', score: 455, previousRank: 5, tasksCompleted: 9, streak: 4, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Kriti M.', 'Deepak A.', 'Aryan N.'] },
  { id: 'T14', name: 'Shadow Diff', callsign: 'SHD-14', zoneId: 'delta', zoneName: 'Delta Engine', color: '#EF4444', score: 370, previousRank: 9, tasksCompleted: 7, streak: 1, role: 'IMPOSTOR', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Simran B.', 'Tarun R.', 'Gaurav S.'] },
  { id: 'T15', name: 'Fuse Breakers', callsign: 'FBR-15', zoneId: 'delta', zoneName: 'Delta Engine', color: '#22D3EE', score: 325, previousRank: 12, tasksCompleted: 6, streak: 1, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Mitali D.', 'Sagar V.', 'Raghav P.'] },
  { id: 'T16', name: 'Kernel Panic', callsign: 'KPN-16', zoneId: 'delta', zoneName: 'Delta Engine', color: '#C084FC', score: 240, previousRank: 16, tasksCompleted: 4, streak: 0, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Bhavna K.', 'Neeraj G.', 'Lakshay M.'] },

  // Zone Epsilon
  { id: 'T17', name: 'Signal Seekers', callsign: 'SSK-17', zoneId: 'epsilon', zoneName: 'Epsilon Comms', color: '#2DD4BF', score: 420, previousRank: 7, tasksCompleted: 8, streak: 2, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Ritu S.', 'Abhay K.', 'Soham J.'] },
  { id: 'T18', name: 'Packet Saboteurs', callsign: 'PSB-18', zoneId: 'epsilon', zoneName: 'Epsilon Comms', color: '#FF343E', score: 350, previousRank: 10, tasksCompleted: 7, streak: 1, role: 'IMPOSTOR', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Alisha R.', 'Vivek D.', 'Karan T.'] },
  { id: 'T19', name: 'Subspace Linters', callsign: 'SSL-19', zoneId: 'epsilon', zoneName: 'Epsilon Comms', color: '#38BDF8', score: 305, previousRank: 15, tasksCompleted: 6, streak: 0, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Pallavi M.', 'Akash N.', 'Rishi P.'] },
  { id: 'T20', name: 'Echo Checksum', callsign: 'ECK-20', zoneId: 'epsilon', zoneName: 'Epsilon Comms', color: '#A3E635', score: 280, previousRank: 17, tasksCompleted: 5, streak: 0, role: 'CREWMATE', status: 'Active', isEjected: false, isDisqualified: false, ejectedRound: null, members: ['Sneha B.', 'Harshit S.', 'Jaya V.'] },
];

export const REROLL_CLUE_POOL = [
  'Checksum drift recorded on the auth-gateway cache between 17:40 and 18:20 inside a secondary branch.',
  'An anomalous retry-loop surfaced immediately after the 19:00 checkpoint merge window.',
  'Two consecutive test runs returned inverted boolean flags in the queue-dispatcher module.',
  'Sensor relay shows an unverified patch touched error-handling logic during the quiet phase.',
  'Telemetry indicates a silent timeout increase within the scheduler wrapper shortly before buzzer lock.',
];

export const INITIAL_CLUES = [
  { id: 'CL-A1', zoneId: 'alpha', draftTime: '20:00', sourceEvent: 'EVT-412 • Late retry spike in reactor-valve.js', content: 'At 18:42, a silent NaN guard was bypassed inside reactor-valve.js minutes before the zone snapshot.', status: 'pending', rerollCount: 0 },
  { id: 'CL-A2', zoneId: 'alpha', draftTime: '20:00', sourceEvent: 'EVT-419 • Checksum mismatch on deck-sync', content: 'Patch window #2 contained a flipped comparison operator in deck-sync calibration.', status: 'approved', rerollCount: 0 },
  { id: 'CL-B1', zoneId: 'beta', draftTime: '20:00', sourceEvent: 'EVT-504 • Drift in nav-router.py', content: 'Waypoint cache dropped the last validated coordinate immediately after commit window #3.', status: 'pending', rerollCount: 0 },
  { id: 'CL-C1', zoneId: 'gamma', draftTime: '20:00', sourceEvent: 'EVT-608 • Medbay queue inversion', content: 'Priority comparator reversed emergency triage order during the 19:15 test sweep.', status: 'pending', rerollCount: 0 },
  { id: 'CL-D1', zoneId: 'delta', draftTime: '20:00', sourceEvent: 'EVT-712 • Voltage limiter bypass', content: 'Breaker fallback dropped its threshold ceiling inside electrical-grid.js before round pause.', status: 'pending', rerollCount: 0 },
  { id: 'CL-E1', zoneId: 'epsilon', draftTime: '20:00', sourceEvent: 'EVT-803 • Comms header truncation', content: 'Telemetry packet parser trimmed 4 trailing bytes from every outbound sync frame.', status: 'pending', rerollCount: 0 },
];

export const INITIAL_WILDCARDS = [
  {
    id: 'WC-101',
    zoneId: 'alpha',
    teamId: 'T01',
    teamName: 'NullPointer Nova',
    title: 'Hotfix: Guard negative pressure index',
    submittedAt: '19:48:12',
    vetResult: 'PASS — Automated checks green (12/12)',
    status: 'pending',
    diff: `--- a/reactor/pressure.js
+++ b/reactor/pressure.js
@@ -14,5 +14,8 @@ export function stabilizeCore(level) {
-  if (level === 0) return 1;
-  return Math.round(100 / level);
+  if (typeof level !== 'number' || level <= 0) {
+    return 0;
+  }
+  return Math.min(100, Math.round(100 / level));
 }`,
  },
  {
    id: 'WC-102',
    zoneId: 'alpha',
    teamId: 'T02',
    teamName: 'RedShift Phantoms',
    title: 'Refactor: Compress telemetry buffer',
    submittedAt: '19:51:04',
    vetResult: 'WARN — 1 edge-case test timed out',
    status: 'pending',
    diff: `--- a/reactor/buffer.js
+++ b/reactor/buffer.js
@@ -28,6 +28,6 @@ export function flushBuffer(frames) {
-  return frames.filter(Boolean).slice(-64);
+  if (frames.length > 64) frames.length = 32;
+  return frames.filter((f) => f && f.ok);
 }`,
  },
  {
    id: 'WC-103',
    zoneId: 'beta',
    teamId: 'T05',
    teamName: 'Orbital Mutex',
    title: 'Fix: Lock race on heading update',
    submittedAt: '19:46:55',
    vetResult: 'PASS — All navigation specs green',
    status: 'pending',
    diff: `--- a/nav/heading.js
+++ b/nav/heading.js
@@ -9,3 +9,4 @@ export function setHeading(deg) {
+  const normalized = ((deg % 360) + 360) % 360;
-  state.heading = deg;
+  state.heading = normalized;
 }`,
  },
  {
    id: 'WC-104',
    zoneId: 'gamma',
    teamId: 'T09',
    teamName: 'Medbay Patchers',
    title: 'Fix: Restore FIFO tie-break order',
    submittedAt: '19:50:21',
    vetResult: 'PASS — 14/14 assertions passed',
    status: 'pending',
    diff: `--- a/medbay/triage.js
+++ b/medbay/triage.js
@@ -22,3 +22,4 @@ export function sortPatients(list) {
-  return [...list].sort((a, b) => b.severity - a.severity);
+  return [...list].sort((a, b) => b.severity - a.severity || a.ts - b.ts);
 }`,
  },
  {
    id: 'WC-105',
    zoneId: 'delta',
    teamId: 'T13',
    teamName: 'Voltage Vectors',
    title: 'Patch: Clamp breaker surge loop',
    submittedAt: '19:49:10',
    vetResult: 'PASS — Zero regression warnings',
    status: 'pending',
    diff: `--- a/grid/breaker.js
+++ b/grid/breaker.js
@@ -41,4 +41,4 @@ export function tripGuard(amps) {
-  return amps > MAX_LOAD ? resetLater() : true;
+  return amps <= MAX_LOAD;
 }`,
  },
  {
    id: 'WC-106',
    zoneId: 'epsilon',
    teamId: 'T17',
    teamName: 'Signal Seekers',
    title: 'Fix: Preserve CRC footer bytes',
    submittedAt: '19:52:40',
    vetResult: 'WARN — Memory allocation +4%',
    status: 'pending',
    diff: `--- a/comms/frame.js
+++ b/comms/frame.js
@@ -11,3 +11,3 @@ export function slicePayload(buf) {
-  return buf.subarray(0, buf.length - 4);
+  return buf.subarray(0, buf.length);
 }`,
  },
];

export const INITIAL_CONFLICTS = [
  { id: 'CF-21', zoneId: 'alpha', laptopId: 'DECK-A-LAP-03', teamName: 'Quantum Segfault', patchStatus: 'FAILED', error: 'Hunk #2 FAILED at line 47 — local uncommitted edit in reactor-valve.js', manualStatus: 'pending' },
  { id: 'CF-22', zoneId: 'alpha', laptopId: 'DECK-A-LAP-02', teamName: 'RedShift Phantoms', patchStatus: 'PARTIAL', error: 'Checksum mismatch after applying delta patch v2.4', manualStatus: 'pending' },
  { id: 'CF-23', zoneId: 'beta', laptopId: 'DECK-B-LAP-07', teamName: 'Async Crew', patchStatus: 'FAILED', error: 'Merge conflict marker found in nav-router.js', manualStatus: 'pending' },
  { id: 'CF-24', zoneId: 'gamma', laptopId: 'DECK-C-LAP-11', teamName: 'Bitflip Brigade', patchStatus: 'FAILED', error: 'Permission denied locking triage.js during patch apply', manualStatus: 'pending' },
  { id: 'CF-25', zoneId: 'delta', laptopId: 'DECK-D-LAP-15', teamName: 'Fuse Breakers', patchStatus: 'PARTIAL', error: 'Patch offset shifted by +9 lines in breaker.js', manualStatus: 'pending' },
  { id: 'CF-26', zoneId: 'epsilon', laptopId: 'DECK-E-LAP-19', teamName: 'Subspace Linters', patchStatus: 'FAILED', error: 'Binary asset hash out of sync with staging bundle', manualStatus: 'pending' },
];

export const INITIAL_WHISPERS = [
  { id: 'WH-301', zoneId: 'alpha', fromTeam: 'Ejected Observer #1', submittedAt: '19:44:02', content: 'Watch the commit timestamp right before the valve timeout alert.', status: 'pending' },
  { id: 'WH-302', zoneId: 'alpha', fromTeam: 'Ejected Observer #2', submittedAt: '19:47:19', content: 'Double-check whether the retry cap actually changed in round 1.', status: 'approved' },
  { id: 'WH-303', zoneId: 'beta', fromTeam: 'Deadlock Drift', submittedAt: '19:45:50', content: 'The heading clamp looks clean; check who edited the fallback constant.', status: 'pending' },
  { id: 'WH-304', zoneId: 'gamma', fromTeam: 'Ejected Observer #4', submittedAt: '19:48:33', content: 'Compare triage sort keys before and after the 19:15 freeze.', status: 'pending' },
  { id: 'WH-305', zoneId: 'delta', fromTeam: 'Ejected Observer #5', submittedAt: '19:49:12', content: 'Ignore red herring logs on channel 2; breaker threshold is the real clue.', status: 'pending' },
  { id: 'WH-306', zoneId: 'epsilon', fromTeam: 'Ejected Observer #6', submittedAt: '19:50:44', content: 'Inspect the packet length field during the last comms blackout.', status: 'dropped' },
];

export const INITIAL_BACK_CHANNEL = [
  { id: 'BC-01', zoneId: 'alpha', sender: 'NPN-01 (Relay)', timestamp: '19:32:10', channel: 'ALLY-LINK', text: 'Pressure test passed locally. Waiting on deck-sync verification before voting.' },
  { id: 'BC-02', zoneId: 'alpha', sender: 'STR-04 (Relay)', timestamp: '19:35:44', channel: 'ALLY-LINK', text: 'Confirmed line 14 guard was modified during window #2.' },
  { id: 'BC-03', zoneId: 'alpha', sender: 'QSF-03 (Relay)', timestamp: '19:41:08', channel: 'ALLY-LINK', text: 'Holding our clue note until the 20:00 moderator broadcast.' },
  { id: 'BC-04', zoneId: 'beta', sender: 'OMX-05 (Relay)', timestamp: '19:34:22', channel: 'ALLY-LINK', text: 'Nav router wraps smoothly on 360° edge case now.' },
  { id: 'BC-05', zoneId: 'beta', sender: 'ASC-07 (Relay)', timestamp: '19:40:15', channel: 'ALLY-LINK', text: 'Laptop 07 hit a merge conflict during patch apply. Requesting floor check.' },
  { id: 'BC-06', zoneId: 'gamma', sender: 'MBP-09 (Relay)', timestamp: '19:36:00', channel: 'ALLY-LINK', text: 'Tie-break comparator fix passes all 14 checks.' },
  { id: 'BC-07', zoneId: 'delta', sender: 'VVX-13 (Relay)', timestamp: '19:38:47', channel: 'ALLY-LINK', text: 'Breaker surge clamp verified. Ready for huddle.' },
  { id: 'BC-08', zoneId: 'epsilon', sender: 'SSK-17 (Relay)', timestamp: '19:42:11', channel: 'ALLY-LINK', text: 'CRC footer truncation reproduced in staging. Patch queued.' },
];

export const INITIAL_DISPUTES = [
  {
    id: 'DSP-01',
    zoneId: 'alpha',
    zoneName: 'Alpha Deck',
    teamId: 'T03',
    teamName: 'Quantum Segfault',
    filedBy: 'Alpha Moderator',
    filedAt: '19:40:12',
    category: 'Patch Environment',
    description: 'Patch hunks failed to apply cleanly due to read-only file lock during round transition.',
    status: 'open',
    sanction: 'None',
    rulingNote: '',
  },
  {
    id: 'DSP-02',
    zoneId: 'beta',
    zoneName: 'Beta Bay',
    teamId: 'T06',
    teamName: 'Airlock Syndicate',
    filedBy: 'Beta Moderator',
    filedAt: '19:43:58',
    category: 'Verbal Rule Breach',
    description: 'Possible off-channel hand signal reported near discussion boundary during voting.',
    status: 'under_review',
    sanction: 'Warning Issued',
    rulingNote: 'Awaiting chief judge video review before final sanction ruling.',
  },
  {
    id: 'DSP-03',
    zoneId: 'delta',
    zoneName: 'Delta Engine',
    teamId: 'T14',
    teamName: 'Shadow Diff',
    filedBy: 'Delta Moderator',
    filedAt: '19:31:05',
    category: 'Flaky Test Suite',
    description: 'Test runner intermittently timed out on surge-guard stress assertion.',
    status: 'resolved',
    sanction: 'None',
    rulingNote: 'Test rerun confirmed flaky infrastructure timeout; score preserved.',
  },
];

export const INITIAL_VOTE_TALLIES = {
  alpha: {
    round: 2,
    floorCheckComplete: true,
    floorCheckNote: 'All 4 Alpha Deck laptops locked and ballots verified.',
    ejectionConfirmed: false,
    ejectedTeamId: null,
    votes: [
      { teamId: 'T02', teamName: 'RedShift Phantoms', count: 2 },
      { teamId: 'T04', teamName: 'Stacktrace Raiders', count: 1 },
      { teamId: 'SKIP', teamName: 'Skip Vote', count: 1 },
    ],
  },
  beta: {
    round: 2,
    floorCheckComplete: true,
    floorCheckNote: 'Ballots matched physical sign-in count.',
    ejectionConfirmed: false,
    ejectedTeamId: null,
    votes: [
      { teamId: 'T06', teamName: 'Airlock Syndicate', count: 2 },
      { teamId: 'T07', teamName: 'Async Crew', count: 1 },
    ],
  },
  gamma: {
    round: 2,
    floorCheckComplete: false,
    floorCheckNote: 'Awaiting final confirmation from bench 3.',
    ejectionConfirmed: false,
    ejectedTeamId: null,
    votes: [
      { teamId: 'T10', teamName: 'Ghost Protocol', count: 2 },
      { teamId: 'T12', teamName: 'Heap Overflow', count: 1 },
      { teamId: 'SKIP', teamName: 'Skip Vote', count: 1 },
    ],
  },
  delta: {
    round: 2,
    floorCheckComplete: true,
    floorCheckNote: 'All stations confirmed.',
    ejectionConfirmed: false,
    ejectedTeamId: null,
    votes: [
      { teamId: 'T14', teamName: 'Shadow Diff', count: 2 },
      { teamId: 'T16', teamName: 'Kernel Panic', count: 2 },
    ],
  },
  epsilon: {
    round: 2,
    floorCheckComplete: true,
    floorCheckNote: 'All stations verified.',
    ejectionConfirmed: false,
    ejectedTeamId: null,
    votes: [
      { teamId: 'T18', teamName: 'Packet Saboteurs', count: 2 },
      { teamId: 'T20', teamName: 'Echo Checksum', count: 1 },
      { teamId: 'SKIP', teamName: 'Skip Vote', count: 1 },
    ],
  },
};

export const INITIAL_VOTE_RECORDS = [
  { id: 'VT-01', round: 2, zoneName: 'Alpha Deck', voterTeam: 'NullPointer Nova', target: 'RedShift Phantoms', module: 'reactor-valve.js', window: 'Window #2', status: 'Tallied', timestamp: '19:54:02' },
  { id: 'VT-02', round: 2, zoneName: 'Alpha Deck', voterTeam: 'Quantum Segfault', target: 'RedShift Phantoms', module: 'deck-sync.js', window: 'Window #2', status: 'Tallied', timestamp: '19:54:15' },
  { id: 'VT-03', round: 2, zoneName: 'Alpha Deck', voterTeam: 'RedShift Phantoms', target: 'Stacktrace Raiders', module: 'buffer.js', window: 'Window #2', status: 'Tallied', timestamp: '19:54:21' },
  { id: 'VT-04', round: 2, zoneName: 'Alpha Deck', voterTeam: 'Stacktrace Raiders', target: 'Skip', module: '-', window: '-', status: 'Tallied', timestamp: '19:54:40' },
  { id: 'VT-05', round: 2, zoneName: 'Beta Bay', voterTeam: 'Orbital Mutex', target: 'Airlock Syndicate', module: 'nav-router.js', window: 'Window #3', status: 'Tallied', timestamp: '19:54:11' },
  { id: 'VT-06', round: 2, zoneName: 'Gamma Lab', voterTeam: 'Medbay Patchers', target: 'Ghost Protocol', module: 'triage.js', window: 'Window #1', status: 'Tallied', timestamp: '19:55:01' },
  { id: 'VT-07', round: 2, zoneName: 'Delta Engine', voterTeam: 'Voltage Vectors', target: 'Shadow Diff', module: 'breaker.js', window: 'Window #2', status: 'Tallied', timestamp: '19:55:19' },
  { id: 'VT-08', round: 2, zoneName: 'Epsilon Comms', voterTeam: 'Signal Seekers', target: 'Packet Saboteurs', module: 'frame.js', window: 'Window #1', status: 'Tallied', timestamp: '19:55:32' },
];

export const SABOTAGE_EVENTS = [
  {
    id: 'SAB-01',
    zoneId: 'alpha',
    zoneName: 'Alpha Deck',
    round: 1,
    timestamp: '18:14:22',
    elapsedMinutes: 14,
    type: 'Valve Guard Bypass',
    severity: 'CRITICAL',
    targetModule: 'reactor-valve.js',
    authorTeamId: 'T02',
    authorTeamName: 'RedShift Phantoms',
    summary: 'Removed zero-pressure guard clause causing silent NaN propagation.',
    details: 'Injected during patch window #1 right before automated stress tests triggered. Crewmates stabilized after 7m 10s.',
    outcome: 'Detected & Patched',
  },
  {
    id: 'SAB-02',
    zoneId: 'alpha',
    zoneName: 'Alpha Deck',
    round: 2,
    timestamp: '18:42:08',
    elapsedMinutes: 42,
    type: 'Telemetry Buffer Trim',
    severity: 'HIGH',
    targetModule: 'buffer.js',
    authorTeamId: 'T02',
    authorTeamName: 'RedShift Phantoms',
    summary: 'Truncated outbound ring buffer from 64 frames to 32 during peak spike.',
    details: 'Concealed beneath a formatting refactor commit. Triggered warning flag on automated wildcard vetting.',
    outcome: 'Under Meeting Review',
  },
  {
    id: 'SAB-03',
    zoneId: 'beta',
    zoneName: 'Beta Bay',
    round: 1,
    timestamp: '18:22:41',
    elapsedMinutes: 22,
    type: 'Waypoint Sign Flip',
    severity: 'HIGH',
    targetModule: 'nav-router.js',
    authorTeamId: 'T06',
    authorTeamName: 'Airlock Syndicate',
    summary: 'Inverted azimuth sign offset on headings above 180°.',
    details: 'Passed shallow smoke tests but failed polar wrap-around assertion during mid-round audit.',
    outcome: 'Patched by Orbital Mutex',
  },
  {
    id: 'SAB-04',
    zoneId: 'gamma',
    zoneName: 'Gamma Lab',
    round: 2,
    timestamp: '18:51:15',
    elapsedMinutes: 51,
    type: 'Priority Inversion',
    severity: 'CRITICAL',
    targetModule: 'triage.js',
    authorTeamId: 'T10',
    authorTeamName: 'Ghost Protocol',
    summary: 'Reversed comparator order in emergency triage queue.',
    details: 'Critical alerts moved behind routine status checks until Medbay Patchers restored the FIFO tie-breaker.',
    outcome: 'Mitigated',
  },
  {
    id: 'SAB-05',
    zoneId: 'delta',
    zoneName: 'Delta Engine',
    round: 2,
    timestamp: '19:03:49',
    elapsedMinutes: 63,
    type: 'Surge Cap Drift',
    severity: 'MEDIUM',
    targetModule: 'breaker.js',
    authorTeamId: 'T14',
    authorTeamName: 'Shadow Diff',
    summary: 'Replaced synchronous trip check with deferred async reset.',
    details: 'Allowed brief over-voltage spike through unit harness before tripping secondary alert.',
    outcome: 'Contested in Dispute',
  },
  {
    id: 'SAB-06',
    zoneId: 'epsilon',
    zoneName: 'Epsilon Comms',
    round: 2,
    timestamp: '19:16:04',
    elapsedMinutes: 76,
    type: 'CRC Truncation',
    severity: 'HIGH',
    targetModule: 'frame.js',
    authorTeamId: 'T18',
    authorTeamName: 'Packet Saboteurs',
    summary: 'Sliced final 4 bytes containing frame verification checksum.',
    details: 'Caused downstream packet drops during cross-deck synchronization phase.',
    outcome: 'Detected in Comms Log',
  },
];

export const INITIAL_ACTIVITY_LOG = [
  { id: 'ACT-1', timestamp: '19:56:04', actor: 'Head Game Master', zone: 'GLOBAL', action: 'PHASE_SYNC', details: 'Round 2 entered Active Investigation & Patching phase.' },
  { id: 'ACT-2', timestamp: '19:52:40', actor: 'Ens. Clara Lindqvist', zone: 'Epsilon Comms', action: 'WILDCARD_QUEUED', details: 'WC-106 queued for moderator inspection.' },
  { id: 'ACT-3', timestamp: '19:48:12', actor: 'Capt. Elena Voss', zone: 'Alpha Deck', action: 'CLUE_DRAFT', details: '20:00 draft clue CL-A1 staged from EVT-412.' },
  { id: 'ACT-4', timestamp: '19:43:58', actor: 'Lt. Rohan Kulkarni', zone: 'Beta Bay', action: 'DISPUTE_FILED', details: 'DSP-02 logged against Airlock Syndicate for review.' },
  { id: 'ACT-5', timestamp: '19:40:12', actor: 'Capt. Elena Voss', zone: 'Alpha Deck', action: 'CONFLICT_ALERT', details: 'DECK-A-LAP-03 reported patch hunk failure.' },
];

export const ROUND_SCRIPTS = [
  {
    round: 1,
    title: 'Orbital Diagnostics & First Breach',
    totalMinutes: 35,
    cuePoints: [
      { time: '00:00', phase: 'Opening Briefing', speaker: 'MC / Zone Mod', instruction: 'Confirm all laptops are on the starter branch, sealed role envelopes remain closed until instructed, and sound checks pass.' },
      { time: '05:00', phase: 'Silent Coding Window', speaker: 'Zone Mod', instruction: 'Start 20-minute coding phase. Remind teams no cross-table gestures or verbal leaks are permitted.' },
      { time: '20:00', phase: 'Clue Broadcast Gate', speaker: 'Zone Mod', instruction: 'Review the 20:00 draft clue against its source event. Approve or reroll before publishing to the zone board.' },
      { time: '26:00', phase: 'Emergency Meeting', speaker: 'Zone Mod', instruction: 'Run 20-second discussion clock per active team. Lock laptops prior to ballot collection.' },
      { time: '32:00', phase: 'Vote & Floor Check', speaker: 'Zone Mod', instruction: 'Verify physical ballot count against active teams. Confirm ejection only after double-checking tally.' },
    ],
  },
  {
    round: 2,
    title: 'Reactor Cascade & Chaos Protocol',
    totalMinutes: 40,
    cuePoints: [
      { time: '00:00', phase: 'Chaos Card Briefing', speaker: 'MC', instruction: 'Announce the active Chaos Card on the Global Projector. Pause briefly so teams register window constraints.' },
      { time: '04:00', phase: 'Patch & Wildcard Window', speaker: 'Zone Mod', instruction: 'Monitor Conflict Management queue for failed laptop patches. Vet incoming wildcard diffs carefully.' },
      { time: '20:00', phase: 'Draft Clue Review', speaker: 'Zone Mod', instruction: 'Confirm no role identifiers appear in public clue text before approval.' },
      { time: '28:00', phase: 'Buzzer Huddle', speaker: 'Zone Mod', instruction: 'Trigger 60-second Buzzer Huddle timer and track total drops reported in the huddle log.' },
      { time: '33:00', phase: 'Voting & Ejection Gate', speaker: 'Zone Mod', instruction: 'Collect digital or fallback paper ballots. Confirm ejection only after floor verification.' },
    ],
  },
  {
    round: 3,
    title: 'Finale Lock-In & Judge Verification',
    totalMinutes: 30,
    cuePoints: [
      { time: '00:00', phase: 'Final Patch Lock', speaker: 'Head GM', instruction: 'Announce final 15-minute sprint. Prepare panic-freeze control if infrastructure alerts trigger.' },
      { time: '15:00', phase: 'Hard Freeze & Export', speaker: 'Head GM', instruction: 'Freeze round clock. Export Scores CSV, Votes CSV, and Audit Log CSV as archival fallback.' },
      { time: '20:00', phase: 'Judge Verification', speaker: 'Chief Judge', instruction: 'Resolve remaining open disputes, apply judges’ strategy bonus, and formally verify the top five.' },
      { time: '25:00', phase: 'Reveal Wall & Results', speaker: 'MC', instruction: 'Unlock Finale Reveal Wall for dramatic one-by-one flips, Sabotage Replay, and verified Podium ceremony.' },
    ],
  },
];
