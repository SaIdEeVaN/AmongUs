import { useFakePrisma } from './setup.js';
import assert from 'node:assert/strict';
import { createServer, type Server as HttpServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { after, before, beforeEach, test } from 'node:test';
import type { Server } from 'socket.io';
import { io as connect, type Socket } from 'socket.io-client';
import type { signAuthToken as Sign } from '../security/jwt.js';

let users: Record<string, any> = {};
let failWith: Error | null = null;
useFakePrisma({
  user: {
    findUnique: async ({ where }: { where: { id: string } }) => {
      if (failWith) throw failWith;
      return users[where.id] ?? null;
    },
  },
});

let http: HttpServer;
let io: Server;
let sign: typeof Sign;
const open: Socket[] = [];

before(async () => {
  const { initializeSocketServer } = await import('../realtime/socket.js');
  ({ signAuthToken: sign } = await import('../security/jwt.js'));
  http = createServer();
  io = initializeSocketServer(http, 50);
  await new Promise<void>((resolve) => http.listen(0, '127.0.0.1', resolve));
});
after(async () => {
  for (const socket of open) socket.disconnect();
  await io.close();
});
beforeEach(() => {
  failWith = null;
  users = {
    player: {
      isActive: true,
      accountRole: 'PARTICIPANT',
      participant: { team: { id: 'team-1', zoneId: 'zone-a', zone: { code: 'A' } } },
    },
    admin: { isActive: true, accountRole: 'ADMIN' },
    lost: { isActive: true, accountRole: 'MODERATOR', moderator: { assignedZone: null } },
  };
});

const player = () => sign({ sub: 'player', accountRole: 'PARTICIPANT', teamId: 'team-1', zoneCode: 'A' });

/** Resolves with the socket, or with the reason it was refused. */
function dial(token: unknown, options: { origin?: string; transport?: 'websocket' | 'polling' } = {}): Promise<Socket | string> {
  const socket = connect(`http://127.0.0.1:${(http.address() as AddressInfo).port}`, {
    auth: { token },
    transports: [options.transport ?? 'websocket'],
    extraHeaders: options.origin ? { Origin: options.origin } : undefined,
    reconnection: false,
    forceNew: true,
  });
  open.push(socket);
  return new Promise((resolve) => {
    socket.on('connect', () => resolve(socket));
    socket.on('connect_error', (err) => resolve(err.message));
  });
}

function rooms(socket: Socket | string): string[] {
  assert.ok(typeof socket !== 'string', String(socket));
  return [...io.sockets.sockets.get(socket.id!)!.rooms].filter((room) => room !== socket.id).sort();
}

test('a socket needs a valid token of a current account', async () => {
  assert.equal(await dial(undefined), 'UNAUTHORIZED_SOCKET');
  assert.equal(await dial({ not: 'a string' }), 'UNAUTHORIZED_SOCKET');
  assert.equal(await dial('forged.token.value'), 'INVALID_SOCKET_TOKEN');
  users.player.isActive = false;
  assert.equal(await dial(player()), 'INVALID_SOCKET_TOKEN');
  failWith = new Error('connect ECONNREFUSED secret-host');
  assert.equal(await dial(player()), 'SOCKET_UNAVAILABLE');
});

test('a socket joins only the rooms of its account, and cannot ask for others', async () => {
  const socket = await dial(player());
  assert.deepEqual(rooms(socket), ['team:team-1', 'zone:A']);
  for (const event of ['join', 'joinRoom', 'subscribe']) (socket as Socket).emit(event, 'admin:command');
  await new Promise((resolve) => setTimeout(resolve, 100));
  assert.deepEqual(rooms(socket), ['team:team-1', 'zone:A']);
  assert.deepEqual(rooms(await dial(sign({ sub: 'admin', accountRole: 'ADMIN' }))), ['admin:command']);
  assert.equal(await dial(sign({ sub: 'lost', accountRole: 'MODERATOR' })), 'ZONE_NOT_ASSIGNED');
});

test('another origin is refused on both transports', async () => {
  for (const transport of ['websocket', 'polling'] as const) {
    assert.equal(typeof (await dial(player(), { transport, origin: 'http://evil.test' })), 'string', transport);
    assert.equal(typeof (await dial(player(), { transport, origin: 'http://portal.test' })), 'object', transport);
  }
});

test('an open socket is dropped once its account is deactivated', { timeout: 5000 }, async () => {
  const socket = (await dial(player())) as Socket;
  const dropped = new Promise((resolve) => socket.on('disconnect', resolve));
  users.player.isActive = false;
  assert.equal(await dropped, 'io server disconnect');
});
