import { Router } from 'express';
import { prisma } from '../db/prisma.js';

export const eventRouter = Router();

/**
 * GET /api/v1/events/active
 * Public event overview & 5-round structure (never exposes secret roles or hidden tests).
 */
eventRouter.get('/active', async (_req, res, next) => {
  try {
    const event = await prisma.event.findFirst({
      orderBy: { createdAt: 'desc' },
      select: {
        id: true,
        slug: true,
        title: true,
        tagline: true,
        status: true,
        minParticipants: true,
        maxParticipants: true,
        minTeams: true,
        maxTeams: true,
        membersPerTeam: true,
        zoneCount: true,
        teamsPerZoneMax: true,
        totalRounds: true,
        totalDurationMinutes: true,
        prizePoolInr: true,
        firstPrizeInr: true,
        secondPrizeInr: true,
        thirdPrizeInr: true,
        activeRoundNumber: true,
        winnerAnnounced: true,
        rounds: {
          orderBy: { roundNumber: 'asc' },
          select: {
            roundNumber: true,
            title: true,
            description: true,
            codingMinutes: true,
            clueMinutes: true,
            votingMinutes: true,
            status: true,
          },
        },
      },
    });

    res.status(200).json({
      success: true,
      data: event,
    });
  } catch (err) {
    next(err);
  }
});
