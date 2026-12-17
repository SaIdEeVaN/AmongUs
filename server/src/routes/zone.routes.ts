import { Router } from 'express';
import { z } from 'zod';
import { ZoneCode } from '@prisma/client';
import { prisma } from '../db/prisma.js';
import { requireAuth, requireZoneAccess } from '../middleware/auth.js';
import { validateParams } from '../middleware/validate.js';
import { AppError } from '../middleware/errorHandler.js';

export const zoneRouter = Router();

const zoneParamsSchema = z.object({
  zoneCode: z
    .string()
    .transform((v) => v.toUpperCase())
    .pipe(z.nativeEnum(ZoneCode)),
});

/**
 * GET /api/v1/zones/:zoneCode
 * Strictly zone-isolated & role-sanitized: NEVER selects or exposes secretRole.
 */
zoneRouter.get(
  '/:zoneCode',
  requireAuth,
  validateParams(zoneParamsSchema),
  requireZoneAccess('zoneCode'),
  async (req, res, next) => {
    try {
      const code = req.params.zoneCode as ZoneCode;
      const zone = await prisma.gameZone.findFirst({
        where: { code },
        select: {
          id: true,
          code: true,
          name: true,
          capacity: true,
          status: true,
          currentPhase: true,
          activeRoundNumber: true,
          timerSeconds: true,
          timerRunning: true,
          teams: {
            orderBy: { teamCode: 'asc' },
            select: {
              id: true,
              teamCode: true,
              name: true,
              suitColor: true,
              isReady: true,
              isEliminated: true,
              eliminatedRound: true,
              participants: {
                orderBy: { slotNumber: 'asc' },
                select: {
                  slotNumber: true,
                  fullName: true,
                  handle: true,
                },
              },
            },
          },
        },
      });

      if (!zone) {
        throw new AppError(404, 'ZONE_NOT_FOUND', `Game zone ${code} not found`);
      }

      res.status(200).json({ success: true, data: zone });
    } catch (err) {
      next(err);
    }
  },
);
