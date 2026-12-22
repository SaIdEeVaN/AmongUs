/**
 * The checks that need a real database: the seat limit under simultaneous registrations, and that the queries are
 * valid. Skipped unless TEST_DATABASE_URL names a PostgreSQL database (with a password) the test may use. It works in
 * a schema of its own and drops that schema at the end:
 *
 *   TEST_DATABASE_URL=postgresql://tester:PASSWORD@127.0.0.1:5432/postgres npm test
 */
import { startApp, type Call } from './setup.js';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import type { PrismaClient } from '@prisma/client';

const serverDir = fileURLToPath(new URL('../../', import.meta.url));
const configured = process.env.TEST_DATABASE_URL;
const skip = configured ? false : 'TEST_DATABASE_URL is not set';
const schema = `prototype_test_${process.pid}_${Date.now()}`;

let prisma: PrismaClient;
let call: Call;
let close: () => Promise<void>;

function form(n: number, extra: object = {}) {
  return {
    registrationCode: 'unit-code-2468',
    teamName: `Team ${n}`,
    college: 'Test College',
    contactPhone: '5550100000',
    participant1: { fullName: `Ada${n} Lovelace`, email: `Ada${n}@test.test` },
    participant2: { fullName: `Grace${n} Hopper`, email: `grace${n}@test.test` },
    ...extra,
  };
}

before(async () => {
  if (!configured) return;
  const url = new URL(configured);
  url.searchParams.set('schema', schema);
  process.env.DATABASE_URL = url.href;
  execFileSync('npx', ['prisma', 'migrate', 'deploy'], { cwd: serverDir, stdio: 'pipe' });
  execFileSync(process.execPath, ['--import', 'tsx', 'prisma/seed.ts'], { cwd: serverDir, stdio: 'pipe' });
  ({ prisma } = await import('../db/prisma.js'));
  const { createApp } = await import('../app.js');
  ({ call, close } = await startApp(createApp()));
});

after(async () => {
  if (!configured) return;
  await close?.();
  await prisma?.$executeRawUnsafe(`DROP SCHEMA IF EXISTS "${schema}" CASCADE`);
  await prisma?.$disconnect();
});

test('a team registers, signs in and sees its own data', { skip }, async () => {
  const registered = await call('POST', '/auth/register', { body: form(0, { preferredZone: 'B' }) });
  assert.equal(registered.status, 201, registered.text);
  assert.equal(registered.body.data.teamCode, 'B01');

  const again = await call('POST', '/auth/register', { body: form(0) });
  assert.equal(again.status, 409);
  assert.equal(again.body.error?.code, 'ALREADY_REGISTERED');

  const { teamCode, accessCode, teamId } = registered.body.data;
  const login = await call('POST', '/auth/login', { body: { teamCode, accessCode } });
  assert.equal(login.status, 200, login.text);
  const token = login.body.data.token;

  const zone = await prisma.gameZone.findFirstOrThrow({ where: { code: 'B' } });
  const role = await prisma.secretRoleAssignment.create({
    data: { eventId: zone.eventId, zoneId: zone.id, teamId, role: 'IMPOSTOR' },
  });
  const me = await call('GET', '/auth/me', { token });
  assert.equal(me.status, 200, me.text);
  assert.equal(me.body.data.team.role, null);
  assert.ok(!/IMPOSTOR|\$2[aby]\$|5550100000|@test\.test/.test(me.text), me.text);
  await prisma.secretRoleAssignment.update({ where: { id: role.id }, data: { revealedToTeamAt: new Date() } });
  assert.equal((await call('GET', '/auth/me', { token })).body.data.team.role, 'IMPOSTOR');

  const roster = await call('GET', '/zones/B', { token });
  assert.equal(roster.status, 200, roster.text);
  assert.ok(!/Lovelace|Hopper|IMPOSTOR/.test(roster.text), roster.text);
  assert.equal((await call('GET', '/zones/A', { token })).status, 403);
  assert.equal((await call('GET', '/events/active')).body.data.maxTeams, 60);
});

test('70 simultaneous registrations fill exactly the 59 seats that are left', { skip }, async () => {
  const replies = await Promise.all(
    Array.from({ length: 70 }, (_, n) =>
      call('POST', '/auth/register', { body: form(n + 1, { preferredZone: 'ABCDE'[n % 5] }) }),
    ),
  );
  const statuses = replies.map((r) => r.status);
  assert.equal(statuses.filter((s) => s === 201).length, 59, statuses.join());
  assert.equal(statuses.filter((s) => s === 409).length, 11, statuses.join());
  assert.ok(replies.every((r) => r.status === 201 || r.body.error?.code === 'EVENT_CAPACITY_FULL'));

  const teams = await prisma.team.findMany({ select: { teamCode: true, zoneId: true } });
  assert.equal(teams.length, 60);
  assert.equal(new Set(teams.map((t) => t.teamCode)).size, 60);
  for (const zone of await prisma.gameZone.findMany()) {
    assert.equal(teams.filter((t) => t.zoneId === zone.id).length, 12, zone.code);
  }
  assert.equal(await prisma.user.count(), 120); // nothing is left behind by the refused ones
});

test('a removed team frees its seat, and the event limit holds when the zones have room', { skip }, async () => {
  const removed = await prisma.team.findFirstOrThrow({ where: { teamCode: 'C05' }, include: { participants: true } });
  await prisma.team.delete({ where: { id: removed.id } });
  await prisma.user.deleteMany({ where: { id: { in: removed.participants.map((p) => p.userId) } } });

  await prisma.event.updateMany({ data: { maxTeams: 59 } });
  assert.equal((await call('POST', '/auth/register', { body: form(900) })).status, 409);
  await prisma.event.updateMany({ data: { maxTeams: 60 } });
  assert.equal((await call('POST', '/auth/register', { body: form(900) })).body.data.teamCode, 'C05');
});

test('a newer event can hand out the same team codes again', { skip }, async () => {
  await prisma.event.create({ data: { slug: 'next-event', zones: { create: { code: 'A', name: 'Zone A' } } } });
  const registered = await call('POST', '/auth/register', { body: form(901) });
  assert.equal(registered.status, 201, registered.text);
  assert.equal(registered.body.data.teamCode, 'A01');
});
