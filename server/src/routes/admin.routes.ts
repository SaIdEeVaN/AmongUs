import { Router } from 'express';
import { AccountRole } from '@prisma/client';
import { prisma } from '../db/prisma.js';
import { requireAuth, requireRole } from '../middleware/auth.js';

export const adminRouter = Router();

adminRouter.use(requireAuth, requireRole(AccountRole.ADMIN, AccountRole.MODERATOR));

/**
 * GET /api/v1/admin/overview
 * Role-protected staff command overview (moderators are scoped to their assigned zone).
 */
adminRouter.get('/overview', async (req, res, next) => {
  try {
    const auth = req.auth!;
    const zoneWhere =
      auth.accountRole === AccountRole.MODERATOR && auth.zoneCode
        ? { code: auth.zoneCode }
        : undefined;

    const zones = await prisma.gameZone.findMany({
      where: zoneWhere,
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
        scope: auth.accountRole === AccountRole.ADMIN ? 'ALL_ZONES' : `ZONE_${auth.zoneCode}`,
        zones,
      },
    });
  } catch (err) {
    next(err);
  }
});
