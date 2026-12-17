import { Router } from 'express';
import { checkDatabaseHealth } from '../db/prisma.js';
import { env } from '../config/env.js';

export const healthRouter = Router();

healthRouter.get('/', async (_req, res) => {
  const db = await checkDatabaseHealth();

  res.status(200).json({
    success: true,
    service: 'among-us-server',
    phase: 'production-phase-1-foundation',
    environment: env.NODE_ENV,
    timestamp: new Date().toISOString(),
    uptimeSeconds: Math.round(process.uptime()),
    database: db.connected
      ? { status: 'connected', latencyMs: db.latencyMs }
      : { status: 'disconnected', note: 'PostgreSQL not connected yet' },
  });
});
