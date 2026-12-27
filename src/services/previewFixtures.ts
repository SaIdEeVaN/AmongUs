// Sample fixtures strictly for the Showcase Tour (active ONLY when health.demo === true or VITE_PREVIEW === '1').
// Never imported or triggered during a real live event or normal production gameplay.

import type { PreviewState } from './previewTour';

const ADJ = ['Orbital', 'Quantum', 'Lunar', 'Cosmic', 'Solar', 'Nebula', 'Vector', 'Binary', 'Stellar', 'Photon', 'Kernel', 'Pixel'];
const NOUN = ['Compilers', 'Debuggers', 'Rovers', 'Rockets', 'Parsers', 'Comets', 'Mutexes', 'Daemons', 'Pointers', 'Satellites'];
const FIRST = ['Hari', 'Omar', 'Jaya', 'Meera', 'Rhea', 'Xena', 'Nikhil', 'Elan', 'Pooja', 'Cyrus', 'Chen', 'Noor', 'Aarav', 'Liam', 'Diya', 'Esha', 'Kiran', 'Sana', 'Ravi', 'Tara'];
const COLLEGES = ['Northfield Institute of Technology', 'Lakeside College of Engineering', 'Harbour City University'];

const name = (n: number) => `${ADJ[(n - 1) % ADJ.length]} ${NOUN[(Math.floor((n - 1) / ADJ.length) + (n - 1)) % NOUN.length]}`;
const id = (n: number) => `T${String(n).padStart(2, '0')}`;
const members = (n: number) => [FIRST[(n * 7) % FIRST.length], FIRST[(n * 11 + 3) % FIRST.length]];
const ME = 5;
const ZONE = 3;
const MY_ZONE_TEAMS = [1, 5, 6, 15, 19, 20, 30, 37, 40, 41, 50, 56];
const WINDOWS = [
  { id: 1, label: 'before minute 4' },
  { id: 2, label: 'between minute 4 and minute 9' },
  { id: 3, label: 'between minute 9 and minute 14' },
];
const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports'];
const PHASE_RT: Record<string, number> = { live: 700, discussion: 1540, voting: 1670, resolution: 1752 };
const phaseAt = (rt: number) => (rt < 1320 ? 'live' : rt < 1500 ? 'clue' : rt < 1650 ? 'discussion' : rt < 1740 ? 'voting' : 'resolution');

let vote: { target: string | null; module: string | null; window: number | null } | null = null;
let startAt: number | null = null;
let seenAt: string | null = null;

function reset(p: PreviewState) {
  const key = `${p.phase}:${p.role}`;
  if (key !== seenAt) {
    seenAt = key;
    vote = null;
    startAt = Date.now() / 1000 + 299;
  }
}

function event(p: PreviewState, now: number) {
  const phase = p.phase || 'live';
  const status = (phase as string) === 'setup' ? 'setup' : phase === 'ended' ? 'finished' : 'running';
  const rt = PHASE_RT[phase] ?? 700;
  return {
    status,
    round: status === 'setup' ? 0 : status === 'finished' ? 5 : 4,
    title: status === 'setup' ? '' : status === 'finished' ? 'Final Showdown' : 'Critical Breakdown',
    phase: status === 'running' ? phaseAt(rt) : status,
    rt,
    scale: 1,
    paused: false,
    started_at: status === 'running' ? now - rt : null,
    paused_total: 0,
    paused_at: null,
    total_rounds: 5,
    reveal_open: true,
    notice: null,
    windows: [240, 540, 840],
    hard_stop: 1320,
    round_seconds: 1800,
    voting_at: 1650,
    voting_lock: 1740,
    discussion_at: 1500,
    clue_draft_at: 1200,
  };
}

function state(p: PreviewState) {
  const now = Date.now() / 1000;
  const ev = event(p, now);
  const rt = ev.rt;
  const phase = p.phase || 'live';
  const running = ev.status === 'running';
  const others = MY_ZONE_TEAMS.filter((n) => n !== ME);
  const ejected = 20;
  const card = (n: number) => ({ id: id(n), name: name(n), members: members(n) });
  const voted = Boolean(vote);
  const clue = running && rt >= 1320
    ? {
        round: 4,
        text: 'A sabotage touched the billing module.',
        notes: [
          { kind: 'smear', text: 'T41 was hovering near the billing diff just before the second drop.' },
          { kind: 'whisper', text: 'billing felt wrong around the second drop.' },
        ],
      }
    : null;
  const counts: [number, number][] = [[41, 5], [40, 3], [5, 2], [6, 2], [1, 1]];
  return {
    now,
    event: ev,
    team: { id: id(ME), name: name(ME), zone: ZONE, tier: 'advanced', status: p.ghost ? 'ejected' : 'active', seat: 'Z3-05', ghost: Boolean(p.ghost) },
    chaos: running ? { card: 'radio_silence', text: 'Radio Silence: no talking between teams.', started_rt: 8, ends_rt: 308, swap_every: null } : null,
    reactor: [],
    huddle: null,
    clue,
    history: [
      { round: 1, text: 'A sabotage touched the shipping module.', notes: [] },
      { round: 2, text: 'The log is empty this round. The Impostors held back.', notes: [] },
      { round: 3, text: 'A sabotage touched the reports module, between minute 4 and minute 9.', notes: [] },
    ],
    voting: {
      open: phase === 'voting' || p.vote === 'cast',
      mine: vote,
      candidates: others.filter((n) => n !== ejected).map(card),
      ghosts: [card(ejected)],
      modules: MODULES,
      windows: WINDOWS,
      turnout: { cast: phase === 'voting' || p.vote === 'cast' ? 7 + (voted ? 1 : 0) : phase === 'resolution' ? 11 : 0, eligible: 11 },
    },
    resolution: phase === 'resolution' || p.result
      ? {
          status: p.result === 'pending' ? 'pending' : 'confirmed',
          reason: p.result === 'no-eject' ? 'tie' : 'ejected',
          valid: 11,
          skips: 1,
          counts: counts.map(([n, v]) => ({ id: id(n), name: name(n), votes: v })),
          ejected: p.result === 'no-eject' ? null : { id: id(41), name: name(41), role: 'impostor' },
        }
      : null,
    scores: { total: 215, by_round: { 1: { fixes: 60, quality: 10, survival: 5 }, 2: { fixes: 55, 'sabotage fixes': 20, survival: 5 }, 3: { fixes: 40, votes: 20 } }, lines: {}, rank: 3, zone_size: 12 },
    tools: { scan: false, hint: false, revert: false, buzzer: false },
    release: { round: ev.round, available: running },
    mission: {
      brief: [
        'Cross-module defects: a fix in one module can break another. Run the visible tests after every change.',
        'Watch the clue for the module an Impostor touched.',
        'Vote with evidence, not hunches.',
      ],
      tests: running
        ? { modules: { accounts: { passed: 3, failed: 0 }, inventory: { passed: 3, failed: 0 }, shipping: { passed: 2, failed: 1 }, billing: { passed: 3, failed: 0 }, reports: { passed: 3, failed: 0 } }, passed: 14, failed: 1, at: now - 140 }
        : null,
      doctor: { ok: true, at: now - 3000 },
      upload: rt >= 1320 ? { status: 'scored', late: false, at: now - (rt - 1318) } : null,
      attempts: 6,
      drops: 2,
    },
    workspace: { enabled: false },
    uploads: false,
    demo: true,
  };
}

function lobby(p: PreviewState) {
  const now = Date.now() / 1000;
  const ev = event(p, now);
  return {
    now,
    you: id(ME),
    zone: ZONE,
    zone_name: 'Reactor',
    moderator: 'mod3',
    roster: MY_ZONE_TEAMS.map((n, i) => ({ id: id(n), name: name(n), members: members(n), ready: i !== 3 && i !== 9, out: false, you: n === ME })),
    zones: [1, 2, 3, 4, 5].map((z, i) => ({ zone: z, name: ['Cafeteria', 'Navigation', 'Reactor', 'Electrical', 'Medbay'][i], teams: 12, ready: 10 })),
    registered: 60,
    status: ev.status,
    round: ev.round,
    reveal_open: true,
    start_at: startAt,
    squad: { name: name(ME), members: members(ME), college: COLLEGES[0] },
  };
}

function board(p: PreviewState) {
  const now = Date.now() / 1000;
  const ev = event(p, now);
  const finished = ev.status === 'finished' || p.board === 'revealed';
  const rows = Array.from({ length: 60 }, (_, i) => i + 1)
    .map((n) => ({ n, total: Math.round(560 - ((n * 37) % 60) * 5.4 - (n % 5) * 3 + (n === 41 ? 40 : 0)) }))
    .sort((a, b) => b.total - a.total || a.n - b.n)
    .map(({ n, total }, i) => {
      const zone = ((n - 1) % 5) + 1;
      const imp = n % 5 === 1 || n % 7 === 0;
      const out = n === 20 || n === 33 || n === 47;
      const row: Record<string, unknown> = { rank: i + 1, id: id(n), name: name(n), zone, status: out ? 'ejected' : 'active', total };
      if (finished) {
        Object.assign(row, { role: n === 17 ? 'detective' : imp ? 'impostor' : 'crewmate', fixes: Math.round(total * 0.62), sabotage: imp ? Math.round(total * 0.24) : 0, votes: Math.round(total * 0.14) });
      }
      return row;
    });
  const zones = [1, 2, 3, 4, 5].map((z) => ({ zone: z, teams: rows.filter((r) => r.zone === z).length, alive: rows.filter((r) => r.zone === z && r.status === 'active').length }));
  const top = rows.filter((r) => r.status === 'active');
  const crew = top.filter((r) => r.role !== 'impostor');
  const imps = top.filter((r) => r.role === 'impostor');
  const results = finished
    ? {
        survival_share: 0.62,
        impostors_active: imps.length,
        impostors_total: rows.filter((r) => r.role === 'impostor').length,
        band: ['impostor:1', 'impostor:2', 'crew:1'],
        final: true,
        prizes: [
          { place: 1, amount: 5000, slot: 'impostor:1', team: imps[0]?.id, kind: 'impostor', tie: false },
          { place: 2, amount: 3000, slot: 'impostor:2', team: imps[1]?.id, kind: 'impostor', tie: false },
          { place: 3, amount: 2000, slot: 'crew:1', team: crew[0]?.id, kind: 'crew', tie: false },
        ],
      }
    : null;
  return { now, event: ev, revealed: finished, rows, zones, results };
}

const REVEAL = {
  crewmate: { role: 'crewmate', ally: null },
  impostor: { role: 'impostor', ally: { id: id(30), name: name(30) } },
  detective: { role: 'detective', ally: null },
};

function sabotage() {
  const now = Date.now() / 1000;
  return {
    open: true,
    reason: '',
    round: 4,
    budget: { used: 0, total: 2 },
    cooldown: 0,
    next_window: { number: 3, at: 840, label: 'between minute 9 and minute 14' },
    menu: [
      { id: 'S4-01', tier: 'minor', module: 'shipping', title: 'free shipping threshold raised from $75 to $85', points: 10, heat: 1, visible: true, locked: null },
      { id: 'S4-03', tier: 'minor', module: 'accounts', title: 'a password length check off by one', points: 10, heat: 1, visible: false, locked: null },
      { id: 'S4-05', tier: 'major', module: 'billing', title: 'tax rounded down instead of half-up', points: 20, heat: 2, visible: false, locked: null },
      { id: 'S4-07', tier: 'major', module: 'inventory', title: 'a stock check compares with the wrong warehouse', points: 20, heat: 2, visible: true, locked: null },
      { id: 'S4-08', tier: 'critical', module: 'reports', title: 'the daily report swallows an exception: reactor meltdown', points: 35, heat: 3, visible: false, locked: null },
    ],
    herrings: [{ id: 'H-01', module: 'billing', title: 'an unused debug helper with an alarming comment' }],
    wildcard: { used: false, limit: 15 },
    vent_used: false,
    reactor_used: false,
    last_stand: { round: 5, available: false },
    smear: { used: false, cost: 15 },
    heat: { total: 2, level: 1 },
    queue: [],
    now,
  };
}

export function getTourData(p: PreviewState) {
  return { state: state(p), lobby: lobby(p), board: board(p) };
}

export function tourResponse(
  p: PreviewState,
  path: string,
  method = 'GET',
  body?: unknown,
  _setPreview?: (next: PreviewState | null) => void,
) {
  reset(p);
  const role = p.role || 'crewmate';
  const payload = (body || {}) as Record<string, any>;
  if (method === 'GET') {
    if (path === '/api/state') return state(p);
    if (path === '/api/lobby') return lobby(p);
    if (path === '/api/board') return board(p);
    if (path === '/api/role/sabotage') return sabotage();
    if (path === '/api/role/backchannel') {
      return {
        left: 3,
        messages: [
          { round: 3, mine: true, text: "I'm hitting S3-02", at: Date.now() / 1000 - 700 },
          { round: 3, mine: false, text: "Copy. I'll go after the second drop.", at: Date.now() / 1000 - 600 },
        ],
      };
    }
    if (path === '/api/tools/scan') {
      return {
        round: 4,
        bars: [
          ['accounts', 12, 12],
          ['inventory', 12, 5],
          ['shipping', 12, 11],
          ['billing', 12, 12],
          ['reports', 12, 12],
        ].map(([module, teams, green]) => ({ module, teams, green, share: Number(green) / Number(teams) })),
        teams_reporting: 12,
      };
    }
    return undefined;
  }
  if (path === '/api/role/reveal') return REVEAL[role] || REVEAL.crewmate;
  if (path === '/api/register') {
    return {
      token: 'preview',
      team: { id: 'T61', name: String(payload.name || 'Your team'), zone: null, tier: payload.tier || 'intermediate', status: 'active', seat: '' },
      pin: '4821',
      zone: null,
      zone_name: null,
    };
  }
  if (path === '/api/vote') {
    vote = { target: payload.target ?? null, module: payload.module ?? null, window: payload.window ?? null };
    return { ok: true };
  }
  if (path === '/api/role/detective') return { module: payload.module, answer: payload.module === 'billing' };
  if (path === '/api/tools/scan') return { round: 4, bars: [], teams_reporting: 12 };
  if (path === '/api/tools/hint') return { module: 'shipping', cost: 5 };
  if (path === '/api/tools/revert') return { file: payload.file };
  return { ok: true, preview: true };
}
