import { Router } from 'express';
import { AccountRole } from '@prisma/client';
import { findActiveEventId } from '../db/activeEvent.js';
import { prisma } from '../db/prisma.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { AppError } from '../middleware/errorHandler.js';

export const adminRouter = Router();

adminRouter.use(requireAuth, requireRole(AccountRole.ADMIN, AccountRole.MODERATOR));

/**
 * GET /api/v1/admin/overview
 * Role-protected staff command overview (moderators are scoped to their assigned zone, and refused until they have one).
 */
adminRouter.get('/overview', async (req, res, next) => {
  try {
    const auth = req.auth!;
    const isAdmin = auth.accountRole === AccountRole.ADMIN;
    if (!isAdmin && !auth.zoneCode) {
      throw new AppError(403, 'ZONE_NOT_ASSIGNED', 'No zone is assigned to this moderator yet');
    }

    const eventId = (await findActiveEventId()) ?? '';
    const zones = await prisma.gameZone.findMany({
      where: isAdmin ? { eventId } : { eventId, code: auth.zoneCode },
      orderBy: { code: 'asc' },
      select: {
        id: true,
        code: true,
        name: true,
        status: true,
        currentPhase: true,
        activeRoundNumber: true,
        timerSeconds: true,
        timerRunning: true,
        _count: { select: { teams: true } },
      },
    });

    res.status(200).json({
      success: true,
      data: {
        scope: isAdmin ? 'ALL_ZONES' : `ZONE_${auth.zoneCode}`,
        zones,
      },
    });
  } catch (err) {
    next(err);
  }
});
