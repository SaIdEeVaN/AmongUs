import { Server as HttpServer } from 'node:http';
import { Server } from 'socket.io';
import { AccountRole } from '@prisma/client';
import { env } from '../config/env.js';
import { logger } from '../config/logger.js';
import { verifyAuthToken } from '../security/jwt.js';

let ioInstance: Server | null = null;

export function initializeSocketServer(httpServer: HttpServer): Server {
  const io = new Server(httpServer, {
    cors: {
      origin: env.CORS_ORIGIN.split(',').map((o) => o.trim()),
      credentials: true,
      methods: ['GET', 'POST'],
    },
    transports: ['websocket', 'polling'],
  });

  // Authenticate every Socket.IO connection via JWT handshake
  io.use((socket, next) => {
    const rawToken =
      (socket.handshake.auth?.token as string | undefined) ||
      socket.handshake.headers.authorization?.replace(/^Bearer\s+/i, '');

    if (!rawToken) {
      next(new Error('UNAUTHORIZED_SOCKET'));
      return;
    }

    try {
      const claims = verifyAuthToken(rawToken);
      socket.data.auth = {
        userId: claims.sub,
        accountRole: claims.accountRole,
        teamId: claims.teamId,
        zoneCode: claims.zoneCode,
      };
      next();
    } catch {
      next(new Error('INVALID_SOCKET_TOKEN'));
    }
  });

  io.on('connection', (socket) => {
    const auth = socket.data.auth as {
      userId: string;
      accountRole: AccountRole;
      teamId?: string;
      zoneCode?: string;
    };

    // Enforce server-side room isolation (never trust client-requested room joins)
    if (auth.accountRole === AccountRole.ADMIN) {
      void socket.join('admin:command');
    } else if (auth.zoneCode) {
      void socket.join(`zone:${auth.zoneCode}`);
      if (auth.teamId) {
        void socket.join(`team:${auth.teamId}`);
      }
    }

    logger.info('Authenticated socket connected', {
      socketId: socket.id,
      role: auth.accountRole,
      zone: auth.zoneCode ?? 'GLOBAL',
    });

    socket.on('disconnect', (reason) => {
      logger.debug('Socket disconnected', { socketId: socket.id, reason });
    });
  });

  ioInstance = io;
  return io;
}

export function getSocketServer(): Server | null {
  return ioInstance;
}
