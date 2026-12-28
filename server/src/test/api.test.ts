import { startApp, useFakePrisma, type Call } from './setup.js';
import assert from 'node:assert/strict';
import { after, before, beforeEach, test } from 'node:test';
import { hashSecret } from '../security/password.js';

/**
 * The fake database ignores `select` and always hands back whole rows, secrets included. So a field that is missing
 * from a response is missing because the route left it out.
 */
const SECRETS = ['HASH-', 'team@contact.test', '+91-5550100', 'Lovelace', 'Hopper', 'IMPOSTOR', 'secretRole'];
const ACCESS_CODE = 'AMONG-AAAAA-BBBBB';
const PASSWORD = 'correct horse battery';

let accessCodeHash = '';
let passwordHash = '';
let users: Record<string, any> = {};
let team: any;
let queries: { op: string; where: any }[] = [];
let failWith: Error | null = null;

const zone = { id: 'zone-a', code: 'A', name: 'Zone A', currentPhase: 'CODING', status: 'ACTIVE', eventId: 'event-1' };
const track = (op: string, result: (args: any) => unknown) => async (args: any) => {
  if (failWith) throw failWith;
  queries.push({ op, where: args?.where });
  return result(args);
};

useFakePrisma({
  event: { findFirst: track('event', () => ({ id: 'event-1' })) },
  team: {
    findFirst: track('team', ({ where }) => (where.teamCode === team.teamCode ? team : null)),
    findUnique: track('team', ({ where }) => (where.id === team.id ? team : null)),
  },
  user: {
    findUnique: track(
      'user',
      ({ where }) => users[where.id] ?? Object.values(users).find((u) => u.email === where.email) ?? null,
    ),
  },
  gameZone: {
    findFirst: track('zone', () => ({ ...zone, teams: [team] })),
    findMany: track('zones', () => [zone]),
  },
});

let call: Call;
let close: () => Promise<void>;
let sign: (typeof import('../security/jwt.js'))['signAuthToken'];

before(async () => {
  const { createApp } = await import('../app.js');
  ({ signAuthToken: sign } = await import('../security/jwt.js'));
  accessCodeHash = await hashSecret(ACCESS_CODE);
  passwordHash = await hashSecret(PASSWORD);
  ({ call, close } = await startApp(createApp()));
});
after(() => close());

beforeEach(() => {
  queries = [];
  failWith = null;
  team = {
    id: 'team-1',
    eventId: 'event-1',
    zoneId: 'zone-a',
    teamCode: 'A01',
    name: 'Night Owls',
    college: 'Test College',
    contactEmail: 'team@contact.test',
    contactPhone: '+91-5550100',
    accessCodeHash,
    suitColor: 'cyan',
    isReady: true,
    isEliminated: false,
    eliminatedRound: null,
    zone,
    participants: [
      { userId: 'player', slotNumber: 1, fullName: 'Ada Lovelace' },
      { userId: 'player2', slotNumber: 2, fullName: 'Grace Hopper' },
    ],
    secretRole: { role: 'IMPOSTOR', assignedAt: new Date(), revealedToTeamAt: null },
  };
  users = {
    player: { id: 'player', email: 'ada@test.test', isActive: true, accountRole: 'PARTICIPANT', passwordHash: accessCodeHash, participant: { team } },
    admin: { id: 'admin', email: 'admin@test.test', isActive: true, accountRole: 'ADMIN', passwordHash },
    mod: { id: 'mod', email: 'mod@test.test', isActive: true, accountRole: 'MODERATOR', passwordHash, moderator: { assignedZone: 'A' } },
    lost: { id: 'lost', email: 'lost@test.test', isActive: true, accountRole: 'MODERATOR', passwordHash, moderator: { assignedZone: null } },
  };
});

const player = () => sign({ sub: 'player', accountRole: 'PARTICIPANT', teamId: 'team-1', zoneCode: 'A' });
const admin = () => sign({ sub: 'admin', accountRole: 'ADMIN' });
const mod = () => sign({ sub: 'mod', accountRole: 'MODERATOR', zoneCode: 'A' });
const lost = () => sign({ sub: 'lost', accountRole: 'MODERATOR' });

function assertNoSecrets(text: string): void {
  for (const secret of [...SECRETS, accessCodeHash]) assert.ok(!text.includes(secret), `leaks ${secret}: ${text}`);
}

test('GET /me returns only the listed fields and hides the role before the reveal', async () => {
  const res = await call('GET', '/auth/me', { token: player() });
  assert.equal(res.status, 200);
  assertNoSecrets(res.text);
  assert.deepEqual(res.body.data, {
    auth: { userId: 'player', accountRole: 'PARTICIPANT', teamId: 'team-1', zoneCode: 'A' },
    team: {
      id: 'team-1',
      teamCode: 'A01',
      name: 'Night Owls',
      college: 'Test College',
      suitColor: 'cyan',
      isReady: true,
      isEliminated: false,
      eliminatedRound: null,
      zone: { code: 'A', name: 'Zone A', currentPhase: 'CODING', status: 'ACTIVE' },
      role: null,
    },
  });
  team.secretRole.revealedToTeamAt = new Date(Date.now() + 60_000);
  assert.equal((await call('GET', '/auth/me', { token: player() })).body.data.team.role, null);
  const assigned = await call('GET', '/auth/me', { token: player() });
  team.secretRole = null;
  assert.equal(assigned.text, (await call('GET', '/auth/me', { token: player() })).text); // unassigned looks the same
});

test('GET /me shows the role once it is revealed', async () => {
  team.secretRole.revealedToTeamAt = new Date(Date.now() - 1000);
  assert.equal((await call('GET', '/auth/me', { token: player() })).body.data.team.role, 'IMPOSTOR');
});

test('a participant sees first names only; staff of the zone see full names', async () => {
  const seen = await call('GET', '/zones/a', { token: player() });
  assert.equal(seen.status, 200);
  assert.ok(!/Lovelace|Hopper|handle/.test(seen.text), seen.text);
  assert.deepEqual(seen.body.data.teams[0].participants, [
    { slotNumber: 1, firstName: 'Ada' },
    { slotNumber: 2, firstName: 'Grace' },
  ]);
  assert.deepEqual(queries.at(-1)?.where, { id: 'zone-a', code: 'A' });

  const staff = await call('GET', '/zones/A', { token: mod() });
  assert.equal(staff.body.data.teams[0].participants[0].fullName, 'Ada Lovelace');
  assert.deepEqual(queries.at(-1)?.where, { eventId: 'event-1', code: 'A' });
  assert.equal((await call('GET', '/zones/B', { token: mod() })).status, 403);
  assert.equal((await call('GET', '/zones/B', { token: player() })).status, 403);
});

test('a moderator without a zone is refused, not shown every zone', async () => {
  for (const path of ['/admin/overview', '/zones/A']) {
    const res = await call('GET', path, { token: lost() });
    assert.equal(res.status, 403, path);
  }
  assert.ok(!queries.some((q) => q.op.startsWith('zone')));
  assert.equal((await call('GET', '/admin/overview', { token: mod() })).body.data.scope, 'ZONE_A');
  assert.deepEqual(queries.at(-1)?.where, { eventId: 'event-1', code: 'A' });
  assert.equal((await call('GET', '/admin/overview', { token: admin() })).body.data.scope, 'ALL_ZONES');
  assert.deepEqual(queries.at(-1)?.where, { eventId: 'event-1' });
  assert.equal((await call('GET', '/admin/overview', { token: player() })).status, 403);
});

test('a token stops working when the account it was issued for changes', async () => {
  const cases: [string, () => string, () => void][] = [
    ['deleted', player, () => delete users.player],
    ['deactivated', player, () => (users.player.isActive = false)],
    ['moved to another team', player, () => (team.id = 'team-2')],
    ['moved to another zone', player, () => (team.zone = { ...zone, code: 'B' })],
    ['without a team', player, () => delete users.player.participant],
    ['demoted', admin, () => (users.admin.accountRole = 'MODERATOR')],
    ['reassigned', mod, () => (users.mod.moderator.assignedZone = 'B')],
    ['unassigned', mod, () => (users.mod.moderator = null)],
  ];
  const original = { users: structuredClone(users), team: structuredClone(team) };
  for (const [name, token, change] of cases) {
    team = structuredClone(original.team);
    users = structuredClone(original.users);
    users.player.participant = { team };
    assert.equal((await call('GET', '/auth/me', { token: token() })).status, 200, `${name}: before`);
    change();
    const res = await call('GET', '/auth/me', { token: token() });
    assert.equal(res.status, 401, name);
    assert.equal(res.body.error?.code, 'INVALID_TOKEN');
  }
});

test('internal messages stay on the server', async () => {
  failWith = new Error('connect ECONNREFUSED postgres://secret-host');
  for (const [path, token] of [['/events/active', undefined], ['/auth/me', player()]] as const) {
    const res = await call('GET', path, { token });
    assert.equal(res.status, 500);
    assert.deepEqual(res.body.error, { code: 'INTERNAL_ERROR', message: 'An unexpected error occurred' });
  }
  const health = await call('GET', '/health');
  assert.ok(!health.text.includes('secret-host'));
  failWith = null;

  const malformed = await call('POST', '/auth/login', { rawBody: '{"teamCode": oops' });
  assert.equal(malformed.status, 400);
  assert.deepEqual(malformed.body.error, { code: 'BAD_REQUEST', message: 'The request could not be read' });
  const large = await call('POST', '/auth/login', { rawBody: JSON.stringify({ x: 'y'.repeat(200_000) }) });
  assert.equal(large.status, 413);
});

test('sign-in works for a team and for staff', async () => {
  const res = await call('POST', '/auth/login', { body: { teamCode: 'a01', accessCode: ACCESS_CODE.toLowerCase() }, ip: '10.1.0.1' });
  assert.equal(res.status, 200, res.text);
  assertNoSecrets(res.text);
  assert.equal((await call('GET', '/auth/me', { token: res.body.data.token })).status, 200);

  const staff = await call('POST', '/auth/staff/login', { body: { email: 'MOD@test.test', password: PASSWORD }, ip: '10.1.0.1' });
  assert.equal(staff.body.data.assignedZone, 'A');
  assert.equal((await call('GET', '/zones/A', { token: staff.body.data.token })).status, 200);
});

test('a failed sign-in answers the same whether or not the account exists, after a password check of the same cost', async () => {
  users.gone = { ...users.admin, id: 'gone', email: 'gone@test.test', isActive: false };
  const timed = async (path: string, body: object, ip: string) => {
    let ms = Infinity; // the faster of two tries, so that a busy machine does not decide the result
    let res = null as Awaited<ReturnType<Call>> | null;
    for (let i = 0; i < 2; i += 1) {
      const start = performance.now();
      res = await call('POST', path, { body, ip });
      ms = Math.min(ms, performance.now() - start);
    }
    return { status: res!.status, text: res!.text, ms };
  };
  const wrong = { accessCode: 'AMONG-WRONG-WRONG' };
  const known = await timed('/auth/login', { teamCode: 'A01', ...wrong }, '10.2.0.1');
  const unknown = await timed('/auth/login', { teamCode: 'E99', ...wrong }, '10.2.0.2');
  assert.equal(known.status, 401);
  assert.deepEqual([unknown.status, unknown.text], [known.status, known.text]);

  const staff: Awaited<ReturnType<typeof timed>>[] = [];
  for (const [i, body] of [
    { email: 'admin@test.test', password: 'wrong password' },
    { email: 'nobody@test.test', password: 'wrong password' },
    { email: 'gone@test.test', password: PASSWORD },
    { email: 'ada@test.test', password: ACCESS_CODE },
  ].entries()) {
    staff.push(await timed('/auth/staff/login', body, `10.2.1.${i}`));
  }
  assert.deepEqual(new Set(staff.map((r) => `${r.status} ${r.text}`)).size, 1);
  assert.equal(staff[0].status, 401);
  // A bcrypt check at cost 8 takes several milliseconds; skipping it answers in about one. Loose on purpose.
  assert.ok(unknown.ms > known.ms / 4, `${unknown.ms} against ${known.ms}`);
  assert.ok(staff.every((r) => r.ms > staff[0].ms / 4), staff.map((r) => r.ms).join());
});

test('an account locks after repeated failures, from any address, existing or not', async () => {
  team.teamCode = 'A07'; // failures are remembered between tests, so each of these uses names of its own
  for (const teamCode of ['A07', 'E98']) {
    const attempt = (n: number, accessCode: string) =>
      call('POST', '/auth/login', { body: { teamCode, accessCode }, ip: `10.3.${teamCode === 'A07' ? 0 : 1}.${n}` });
    for (let n = 0; n < 3; n += 1) assert.equal((await attempt(n, 'AMONG-WRONG-WRONG')).status, 401);
    const locked = await attempt(9, ACCESS_CODE); // the right code does not help while locked
    assert.equal(locked.status, 429);
    assert.equal(locked.body.error?.code, 'TOO_MANY_FAILURES');
    assert.ok(Number(locked.headers.get('retry-after')) > 0);
  }
});

test('parallel guesses cannot slip past the account limit', async () => {
  users.target = { ...users.admin, id: 'target', email: 'target@test.test' };
  const replies = await Promise.all(
    Array.from({ length: 12 }, (_, n) =>
      call('POST', '/auth/staff/login', { body: { email: 'target@test.test', password: `guess-${n}` }, ip: `10.4.0.${n}` }),
    ),
  );
  assert.equal(replies.filter((r) => r.status === 401).length, 3);
  assert.equal(replies.filter((r) => r.status === 429).length, 9);
});

test('an address locks after failures spread over many accounts, and other addresses do not', async () => {
  const guess = (n: number, ip: string) =>
    call('POST', '/auth/login', { body: { teamCode: `B${n}`, accessCode: 'AMONG-WRONG-WRONG' }, ip });
  for (let n = 10; n < 16; n += 1) assert.equal((await guess(n, '10.5.0.1')).status, 401);
  assert.equal((await guess(16, '10.5.0.1')).status, 429);
  // Only the last hop is believed: an address the client writes itself changes nothing.
  assert.equal((await guess(17, '1.2.3.4, 10.5.0.1')).status, 429);
  assert.equal((await guess(18, '10.5.0.2')).status, 401);
});

test('a database error is not counted as a wrong password', async () => {
  failWith = new Error('down');
  const attempt = () => call('POST', '/auth/staff/login', { body: { email: 'lost@test.test', password: PASSWORD }, ip: '10.6.0.1' });
  for (let n = 0; n < 8; n += 1) assert.equal((await attempt()).status, 500);
  failWith = null;
  assert.equal((await attempt()).status, 200);
});

test('registration needs the code, and wrong codes lock the address', async () => {
  const register = (registrationCode: unknown, ip = '10.7.0.1') => call('POST', '/auth/register', { body: { registrationCode }, ip });
  for (const code of [undefined, '', 'unit-code-2469', 'unit-code-24680', { a: 1 }, null]) {
    const res = await register(code);
    assert.equal(res.status, 403);
    assert.equal(res.body.error?.code, 'INVALID_REGISTRATION_CODE');
  }
  assert.equal((await register('unit-code-2468')).status, 429);
  const passed = await register('unit-code-2468', '10.7.0.2'); // past the code, and stopped by the empty form
  assert.equal(passed.body.error?.code, 'VALIDATION_ERROR');
});
