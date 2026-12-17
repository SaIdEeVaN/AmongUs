import { createServer } from 'node:http';
import { env } from './config/env.js';
import { logger } from './config/logger.js';
import { createApp } from './app.js';
import { initializeSocketServer } from './realtime/socket.js';
import { checkDatabaseHealth, disconnectDatabase } from './db/prisma.js';

async function bootstrap() {
  const app = createApp();
  const httpServer = createServer(app);
  initializeSocketServer(httpServer);

  const dbStatus = await checkDatabaseHealth();
  if (!dbStatus.connected) {
    logger.warn('PostgreSQL is not reachable yet; health endpoint will report disconnected', {
      note: 'Configure DATABASE_URL in server/.env and run Prisma migrations.',
    });
  } else {
    logger.info('PostgreSQL connection established', { latencyMs: dbStatus.latencyMs });
  }

  httpServer.listen(env.PORT, () => {
    logger.info(`AMONG US backend listening on http://localhost:${env.PORT}`, {
      env: env.NODE_ENV,
      corsOrigin: env.CORS_ORIGIN,
    });
  });

  const shutdown = async (signal: string) => {
    logger.info(`Received ${signal}; shutting down gracefully`);
    httpServer.close(async () => {
      await disconnectDatabase();
      process.exit(0);
    });
  };

  process.on('SIGINT', () => void shutdown('SIGINT'));
  process.on('SIGTERM', () => void shutdown('SIGTERM'));
}

void bootstrap();
