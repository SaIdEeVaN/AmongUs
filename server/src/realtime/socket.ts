import { Server as HttpServer } from 'node:http';
import { Server } from 'socket.io';
import { AccountRole } from '@prisma/client';
import { env } from '../config/env.js';
import { logger } from '../config/logger.js';
import { resolveSession } from '../security/session.js';
import type { AuthenticatedContext } from '../types/express.js';

const RECHECK_MS = 30_000;

let ioInstance: Server | null = null;

/** The rooms an account may be in. Rooms are decided here only: no client message can join one. */
export function permittedRooms(auth: AuthenticatedContext): string[] {
  if (auth.accountRole === AccountRole.ADMIN) return ['admin:command'];
  if (!auth.zoneCode) return [];
  const rooms = [`zone:${auth.zoneCode}`];
  if (auth.teamId) rooms.push(`team:${auth.teamId}`);
  return rooms;
}

export function initializeSocketServer(httpServer: HttpServer, recheckMs = RECHECK_MS): Server {
  const io = new Server(httpServer, {
    cors: {
      origin: env.CORS_ORIGIN,
      credentials: true,
      methods: ['GET', 'POST'],
    },
    // CORS does not apply to WebSocket upgrades, so the origin is checked here for both transports. Browsers always
    // send it across origins; a client that sends none is not a browser and still needs a valid token.
    allowRequest: (req, callback) => {
      const origin = req.headers.origin;
      callback(null, origin === undefined || env.CORS_ORIGIN.includes(origin));
    },
    transports: ['websocket', 'polling'],
  });

  // Authenticate every Socket.IO connection via JWT handshake
  io.use(async (socket, next) => {
    const rawToken: unknown =
      socket.handshake.auth?.token || socket.handshake.headers.authorization?.replace(/^Bearer\s+/i, '');

    if (typeof rawToken !== 'string' || !rawToken) {
      next(new Error('UNAUTHORIZED_SOCKET'));
      return;
    }

    try {
      const auth = await resolveSession(rawToken);
      if (!auth) {
        next(new Error('INVALID_SOCKET_TOKEN'));
        return;
      }
      if (permittedRooms(auth).length === 0) {
        next(new Error('ZONE_NOT_ASSIGNED'));
        return;
      }
      socket.data.auth = auth;
      socket.data.token = rawToken;
      next();
    } catch (err) {
      logger.error('Socket sign-in failed', { error: err instanceof Error ? err.message : String(err) });
      next(new Error('SOCKET_UNAVAILABLE'));
    }
  });

  io.on('connection', (socket) => {
    const auth = socket.data.auth as AuthenticatedContext;
    void socket.join(permittedRooms(auth));

    logger.info('Authenticated socket connected', {
      socketId: socket.id,
      role: auth.accountRole,
      zone: auth.zoneCode ?? 'GLOBAL',
    });

    // A socket outlives the request that opened it: drop it once its token expires or its account changes.
    const recheck = setInterval(() => {
      resolveSession(socket.data.token as string).then(
        (current) => {
          if (!current) socket.disconnect(true);
        },
        (err: unknown) => {
          logger.warn('Socket recheck failed', { error: err instanceof Error ? err.message : String(err) });
        },
      );
    }, recheckMs);

    socket.on('disconnect', (reason) => {
      clearInterval(recheck);
      logger.debug('Socket disconnected', { socketId: socket.id, reason });
    });
  });

  ioInstance = io;
  return io;
}

export function getSocketServer(): Server | null {
  return ioInstance;
}
