import { Router } from 'express';
import { z } from 'zod';
import { AccountRole, ZoneCode } from '@prisma/client';
import { prisma } from '../db/prisma.js';
import { hashSecret, verifySecret } from '../security/password.js';
import { signAuthToken } from '../security/jwt.js';
import { validateBody } from '../middleware/validate.js';
import { requireAuth } from '../middleware/auth.js';
import { AppError } from '../middleware/errorHandler.js';

export const authRouter = Router();

const registerTeamSchema = z.object({
  teamName: z.string().trim().min(2).max(40),
  college: z.string().trim().min(2).max(120),
  contactPhone: z.string().trim().min(7).max(20),
  preferredZone: z.nativeEnum(ZoneCode).optional(),
  participant1: z.object({
    fullName: z.string().trim().min(2).max(80),
    email: z.string().trim().email(),
  }),
  participant2: z.object({
    fullName: z.string().trim().min(2).max(80),
    email: z.string().trim().email(),
  }),
});

const participantLoginSchema = z.object({
  teamCode: z.string().trim().min(2).max(12),
  accessCode: z.string().trim().min(4).max(64),
});

const staffLoginSchema = z.object({
  email: z.string().trim().email(),
  password: z.string().min(6).max(128),
});

/**
 * POST /api/v1/auth/register
 * Registers a two-member participant squad with hashed access code.
 * Server assigns teamCode and enforces zone capacity (never accepts client role/score).
 */
authRouter.post('/register', validateBody(registerTeamSchema), async (req, res, next) => {
  try {
    const body = req.body as z.infer<typeof registerTeamSchema>;
    if (body.participant1.email.toLowerCase() === body.participant2.email.toLowerCase()) {
      throw new AppError(400, 'DUPLICATE_PARTICIPANT', 'Two distinct participants are required');
    }

    const activeEvent = await prisma.event.findFirst({ orderBy: { createdAt: 'desc' } });
    if (!activeEvent) {
      throw new AppError(503, 'EVENT_NOT_INITIALIZED', 'Event configuration not seeded yet');
    }

    const zones = await prisma.gameZone.findMany({
      where: { eventId: activeEvent.id },
      include: { _count: { select: { teams: true } } },
      orderBy: { code: 'asc' },
    });

    const chosenZone =
      zones.find((z) => z.code === body.preferredZone && z._count.teams < z.capacity) ||
      zones.find((z) => z._count.teams < z.capacity);

    if (!chosenZone) {
      throw new AppError(409, 'EVENT_CAPACITY_FULL', 'All 5 game zones are at maximum capacity');
    }

    const nextSlot = chosenZone._count.teams + 1;
    const teamCode = `${chosenZone.code}${String(nextSlot).padStart(2, '0')}`;
    const generatedAccessCode = `AMONG-${teamCode}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
    const accessCodeHash = await hashSecret(generatedAccessCode);

    const createdTeam = await prisma.$transaction(async (tx) => {
      const team = await tx.team.create({
        data: {
          eventId: activeEvent.id,
          zoneId: chosenZone.id,
          teamCode,
          name: body.teamName,
          college: body.college,
          contactEmail: body.participant1.email,
          contactPhone: body.contactPhone,
          accessCodeHash,
        },
      });

      const members = [
        { slot: 1, ...body.participant1 },
        { slot: 2, ...body.participant2 },
      ];

      for (const m of members) {
        const user = await tx.user.create({
          data: {
            email: m.email.toLowerCase(),
            username: `${teamCode.toLowerCase()}_p${m.slot}`,
            passwordHash: accessCodeHash,
            accountRole: AccountRole.PARTICIPANT,
          },
        });
        await tx.participant.create({
          data: {
            userId: user.id,
            teamId: team.id,
            slotNumber: m.slot,
            fullName: m.fullName,
            email: m.email.toLowerCase(),
            handle: `@${m.fullName.toLowerCase().replace(/\s+/g, '_')}`,
          },
        });
      }

      return team;
    });

    res.status(201).json({
      success: true,
      data: {
        teamId: createdTeam.id,
        teamCode: createdTeam.teamCode,
        teamName: createdTeam.name,
        zoneCode: chosenZone.code,
        accessCode: generatedAccessCode,
      },
    });
  } catch (err) {
    next(err);
  }
});

/**
 * POST /api/v1/auth/login
 * Authenticates a team via teamCode + BCrypt-verified accessCode and issues a scoped JWT.
 */
authRouter.post('/login', validateBody(participantLoginSchema), async (req, res, next) => {
  try {
    const { teamCode, accessCode } = req.body as z.infer<typeof participantLoginSchema>;
    const team = await prisma.team.findFirst({
      where: { teamCode: teamCode.toUpperCase() },
      include: {
        zone: true,
        participants: { orderBy: { slotNumber: 'asc' }, include: { user: true } },
      },
    });

    if (!team) {
      throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid Team ID or access code');
    }

    const valid = await verifySecret(accessCode, team.accessCodeHash);
    if (!valid) {
      throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid Team ID or access code');
    }

    const primaryUserId = team.participants[0]?.userId;
    if (!primaryUserId) {
      throw new AppError(500, 'TEAM_CORRUPT', 'Team has no linked participant account');
    }

    const token = signAuthToken({
      sub: primaryUserId,
      accountRole: AccountRole.PARTICIPANT,
      teamId: team.id,
      zoneCode: team.zone.code,
    });

    res.status(200).json({
      success: true,
      data: {
        token,
        accountRole: AccountRole.PARTICIPANT,
        teamCode: team.teamCode,
        teamName: team.name,
        zoneCode: team.zone.code,
      },
    });
  } catch (err) {
    next(err);
  }
});

/**
 * POST /api/v1/auth/staff/login
 * Authenticates Administrators and Zone Moderators with BCrypt + JWT.
 */
authRouter.post('/staff/login', validateBody(staffLoginSchema), async (req, res, next) => {
  try {
    const { email, password } = req.body as z.infer<typeof staffLoginSchema>;
    const user = await prisma.user.findUnique({
      where: { email: email.toLowerCase() },
      include: { moderator: true, administrator: true },
    });

    if (!user || !user.isActive || user.accountRole === AccountRole.PARTICIPANT) {
      throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid staff credentials');
    }

    const valid = await verifySecret(password, user.passwordHash);
    if (!valid) {
      throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid staff credentials');
    }

    const token = signAuthToken({
      sub: user.id,
      accountRole: user.accountRole,
      zoneCode: user.moderator?.assignedZone ?? undefined,
    });

    res.status(200).json({
      success: true,
      data: {
        token,
        accountRole: user.accountRole,
        assignedZone: user.moderator?.assignedZone ?? null,
      },
    });
  } catch (err) {
    next(err);
  }
});

/**
 * GET /api/v1/auth/me
 * Returns authenticated identity and ONLY the caller's own secret role (if revealed/assigned).
 */
authRouter.get('/me', requireAuth, async (req, res, next) => {
  try {
    const auth = req.auth!;
    if (auth.accountRole === AccountRole.PARTICIPANT && auth.teamId) {
      const team = await prisma.team.findUnique({
        where: { id: auth.teamId },
        include: {
          zone: { select: { code: true, name: true, currentPhase: true, status: true } },
          secretRole: { select: { role: true, assignedAt: true } },
        },
      });
      res.status(200).json({ success: true, data: { auth, team } });
      return;
    }

    res.status(200).json({ success: true, data: { auth } });
  } catch (err) {
    next(err);
  }
});
