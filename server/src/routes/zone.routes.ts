import { Router } from 'express';
import { z } from 'zod';
import { AccountRole, ZoneCode } from '@prisma/client';
import { findActiveEventId } from '../db/activeEvent.js';
import { prisma } from '../db/prisma.js';
import { requireAuth, requireZoneAccess } from '../middleware/auth.js';
import { validateParams } from '../middleware/validate.js';
import { AppError } from '../middleware/errorHandler.js';

export const zoneRouter = Router();

const zoneParamsSchema = z.object({
  zoneCode: z
    .string()
    .transform((v) => v.toUpperCase())
    .pipe(z.enum(ZoneCode)),
});

function firstName(fullName: string): string {
  return fullName.trim().split(/\s+/)[0].slice(0, 14);
}

/**
 * GET /api/v1/zones/:zoneCode
 * Strictly zone-isolated & role-sanitized: NEVER selects or exposes secretRole.
 * Participants get the first names of the people in their zone, as the event's own lobby shows them; staff get full
 * names. The handle is left out because it spells the full name.
 */
zoneRouter.get(
  '/:zoneCode',
  requireAuth,
  validateParams(zoneParamsSchema),
  requireZoneAccess('zoneCode'),
  async (req, res, next) => {
    try {
      const auth = req.auth!;
      const code = req.params.zoneCode as ZoneCode;
      const isStaff = auth.accountRole !== AccountRole.PARTICIPANT;
      const zone = await prisma.gameZone.findFirst({
        // Zone codes repeat in every event: staff see the current one, a participant the zone they belong to.
        where: isStaff ? { eventId: (await findActiveEventId()) ?? '', code } : { id: auth.zoneId ?? '', code },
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
                },
              },
            },
          },
        },
      });

      if (!zone) {
        throw new AppError(404, 'ZONE_NOT_FOUND', `Game zone ${code} not found`);
      }

      const teams = zone.teams.map(({ participants, ...team }) => ({
        ...team,
        participants: participants.map(({ slotNumber, fullName }) => ({
          slotNumber,
          firstName: firstName(fullName),
          ...(isStaff ? { fullName } : {}),
        })),
      }));
      res.status(200).json({ success: true, data: { ...zone, teams } });
    } catch (err) {
      next(err);
    }
  },
);
