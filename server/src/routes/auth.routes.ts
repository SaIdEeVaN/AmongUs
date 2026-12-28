import { NextFunction, Request, Response, Router } from 'express';
import { ipKeyGenerator } from 'express-rate-limit';
import { z } from 'zod';
import { AccountRole, Prisma, ZoneCode } from '@prisma/client';
import { env } from '../config/env.js';
import { findActiveEventId } from '../db/activeEvent.js';
import { prisma } from '../db/prisma.js';
import { FailureLimiter } from '../security/failureLimiter.js';
import { generateAccessCode, hashSecret, safeEqual, verifySecret } from '../security/password.js';
import { signAuthToken } from '../security/jwt.js';
import { validateBody } from '../middleware/validate.js';
import { requireAuth } from '../middleware/auth.js';
import { AppError } from '../middleware/errorHandler.js';

export const authRouter = Router();

const participantSchema = z.object({
  fullName: z.string().trim().min(2).max(80),
  email: z.string().trim().toLowerCase().pipe(z.email().max(254)),
});

const registerTeamSchema = z.object({
  teamName: z.string().trim().min(2).max(40),
  college: z.string().trim().min(2).max(120),
  contactPhone: z.string().trim().min(7).max(20),
  preferredZone: z.enum(ZoneCode).optional(),
  participant1: participantSchema,
  participant2: participantSchema,
});

const participantLoginSchema = z.object({
  teamCode: z.string().trim().toUpperCase().min(2).max(12),
  accessCode: z.string().trim().toUpperCase().min(4).max(64),
});

const staffLoginSchema = z.object({
  email: z.string().trim().toLowerCase().pipe(z.email().max(254)),
  password: z.string().min(6).max(128),
});

const lockout = { windowMs: env.LOGIN_WINDOW_MS, lockoutMs: env.LOGIN_LOCKOUT_MS };
const accountFailures = new FailureLimiter({ ...lockout, maxFailures: env.LOGIN_MAX_FAILURES_PER_ACCOUNT });
const addressFailures = new FailureLimiter({ ...lockout, maxFailures: env.LOGIN_MAX_FAILURES_PER_IP });
const registrationFailures = new FailureLimiter({ ...lockout, maxFailures: env.LOGIN_MAX_FAILURES_PER_IP });

function clientAddress(req: Request): string {
  return ipKeyGenerator(req.ip ?? 'unknown');
}

function beginAttempt(limiter: FailureLimiter, key: string, res: Response): void {
  const waitSeconds = limiter.begin(key);
  if (waitSeconds > 0) {
    res.setHeader('Retry-After', String(waitSeconds));
    throw new AppError(429, 'TOO_MANY_FAILURES', 'Too many failed attempts; please wait before retrying.');
  }
}

/**
 * Runs one sign-in check under the per-account and per-address failure limits. The account key is the name that was
 * typed, so a name that does not exist locks exactly like one that does.
 */
async function limitedSignIn<T>(
  req: Request,
  res: Response,
  account: string,
  failureMessage: string,
  check: () => Promise<T | null>,
): Promise<T> {
  const address = clientAddress(req);
  beginAttempt(addressFailures, address, res);
  try {
    beginAttempt(accountFailures, account, res);
  } catch (err) {
    addressFailures.refund(address); // one locked team must not lock out everybody behind the same router
    throw err;
  }

  let signedIn: T | null;
  try {
    signedIn = await check();
  } catch (err) {
    accountFailures.refund(account); // a database error is not a wrong password
    addressFailures.refund(address);
    throw err;
  }
  if (signedIn === null) throw new AppError(401, 'INVALID_CREDENTIALS', failureMessage);
  accountFailures.clear(account);
  addressFailures.refund(address);
  return signedIn;
}

/** Only people who hold the organizers' code may register; without a configured code nobody may. */
function requireRegistrationCode(req: Request, res: Response, next: NextFunction): void {
  try {
    if (!env.REGISTRATION_CODE) {
      throw new AppError(403, 'REGISTRATION_CLOSED', 'Registration is closed');
    }
    const address = clientAddress(req);
    beginAttempt(registrationFailures, address, res);
    const given: unknown = req.body?.registrationCode;
    if (typeof given !== 'string' || !safeEqual(given.trim(), env.REGISTRATION_CODE)) {
      throw new AppError(403, 'INVALID_REGISTRATION_CODE', 'The registration code is missing or wrong');
    }
    registrationFailures.refund(address);
    next();
  } catch (err) {
    next(err);
  }
}

/**
 * POST /api/v1/auth/register
 * Registers a two-member participant squad with hashed access code. Needs `registrationCode` in the body.
 * Server assigns teamCode and enforces zone capacity (never accepts client role/score).
 */
authRouter.post('/register', requireRegistrationCode, validateBody(registerTeamSchema), async (req, res, next) => {
  try {
    const body = req.body as z.infer<typeof registerTeamSchema>;
    if (body.participant1.email === body.participant2.email) {
      throw new AppError(400, 'DUPLICATE_PARTICIPANT', 'Two distinct participants are required');
    }

    const eventId = await findActiveEventId();
    if (!eventId) {
      throw new AppError(503, 'EVENT_NOT_INITIALIZED', 'Event configuration not seeded yet');
    }

    // Hashing is slow on purpose, so it happens before the event row is locked.
    const accessCode = generateAccessCode();
    const accessCodeHash = await hashSecret(accessCode);

    const { team, zoneCode } = await prisma.$transaction(
      async (tx) => {
        // One registration at a time per event: the seats counted below cannot change before this team is stored.
        await tx.$queryRaw`SELECT "id" FROM "Event" WHERE "id" = ${eventId} FOR UPDATE`;

        const event = await tx.event.findUniqueOrThrow({
          where: { id: eventId },
          select: {
            maxTeams: true,
            zones: {
              orderBy: { code: 'asc' },
              select: { id: true, code: true, capacity: true, teams: { select: { teamCode: true } } },
            },
          },
        });
        const registered = event.zones.reduce((sum, zone) => sum + zone.teams.length, 0);
        const open = event.zones.filter((zone) => zone.teams.length < zone.capacity);
        const zone = open.find((z) => z.code === body.preferredZone) ?? open[0];
        if (!zone || registered >= event.maxTeams) {
          throw new AppError(409, 'EVENT_CAPACITY_FULL', 'Every team slot is taken');
        }

        // The lowest free seat. Counting the teams would repeat a code after one was removed.
        const taken = new Set(zone.teams.map((t) => t.teamCode));
        let seat = 1;
        const codeFor = (n: number) => `${zone.code}${String(n).padStart(2, '0')}`;
        while (taken.has(codeFor(seat))) seat += 1;
        const teamCode = codeFor(seat);

        const created = await tx.team.create({
          data: {
            eventId,
            zoneId: zone.id,
            teamCode,
            name: body.teamName,
            college: body.college,
            contactEmail: body.participant1.email,
            contactPhone: body.contactPhone,
            accessCodeHash,
          },
          select: { id: true, teamCode: true, name: true },
        });

        for (const [index, member] of [body.participant1, body.participant2].entries()) {
          const slotNumber = index + 1;
          const user = await tx.user.create({
            data: {
              email: member.email,
              // Team codes repeat from one event to the next and usernames are unique across all of them.
              username: `${teamCode.toLowerCase()}_p${slotNumber}_${created.id}`,
              passwordHash: accessCodeHash,
              accountRole: AccountRole.PARTICIPANT,
            },
            select: { id: true },
          });
          await tx.participant.create({
            data: {
              userId: user.id,
              teamId: created.id,
              slotNumber,
              fullName: member.fullName,
              email: member.email,
              handle: `@${member.fullName.toLowerCase().replace(/\s+/g, '_')}`,
            },
            select: { id: true },
          });
        }

        return { team: created, zoneCode: zone.code };
      },
      { maxWait: 10_000, timeout: 10_000 }, // registrations queue for the lock when many teams press at once
    );

    res.status(201).json({
      success: true,
      data: {
        teamId: team.id,
        teamCode: team.teamCode,
        teamName: team.name,
        zoneCode,
        accessCode,
      },
    });
  } catch (err) {
    if (
      err instanceof Prisma.PrismaClientKnownRequestError &&
      err.code === 'P2002' &&
      String(err.meta?.target).includes('email')
    ) {
      next(new AppError(409, 'ALREADY_REGISTERED', 'One of these participants is already registered'));
      return;
    }
    next(err);
  }
});

/**
 * POST /api/v1/auth/login
 * Authenticates a team via teamCode + BCrypt-verified accessCode and issues a scoped JWT.
 * Every failure gets the same answer after the same work, so it does not tell whether the team exists.
 */
authRouter.post('/login', validateBody(participantLoginSchema), async (req, res, next) => {
  try {
    const { teamCode, accessCode } = req.body as z.infer<typeof participantLoginSchema>;

    const team = await limitedSignIn(
      req,
      res,
      `team:${teamCode}`,
      'Invalid Team ID or access code',
      async () => {
        const eventId = await findActiveEventId();
        const found = await prisma.team.findFirst({
          where: { teamCode, eventId: eventId ?? '' },
          select: {
            id: true,
            teamCode: true,
            name: true,
            accessCodeHash: true,
            zone: { select: { code: true } },
            participants: {
              where: { user: { isActive: true } },
              orderBy: { slotNumber: 'asc' },
              take: 1,
              select: { userId: true },
            },
          },
        });
        const valid = await verifySecret(accessCode, found?.accessCodeHash);
        const userId = found?.participants[0]?.userId;
        return valid && found && userId ? { ...found, userId } : null;
      },
    );

    const token = signAuthToken({
      sub: team.userId,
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

    const user = await limitedSignIn(req, res, `staff:${email}`, 'Invalid staff credentials', async () => {
      const found = await prisma.user.findUnique({
        where: { email },
        select: {
          id: true,
          accountRole: true,
          isActive: true,
          passwordHash: true,
          moderator: { select: { assignedZone: true } },
        },
      });
      const staff = found?.isActive && found.accountRole !== AccountRole.PARTICIPANT ? found : null;
      const valid = await verifySecret(password, staff?.passwordHash);
      return valid ? staff : null;
    });

    const assignedZone =
      user.accountRole === AccountRole.MODERATOR ? (user.moderator?.assignedZone ?? null) : null;
    const token = signAuthToken({
      sub: user.id,
      accountRole: user.accountRole,
      zoneCode: assignedZone ?? undefined,
    });

    res.status(200).json({
      success: true,
      data: {
        token,
        accountRole: user.accountRole,
        assignedZone,
      },
    });
  } catch (err) {
    next(err);
  }
});

/**
 * GET /api/v1/auth/me
 * Returns the caller's identity and, for a participant, their own team. Every field is listed here on purpose: the
 * team row also holds the access-code hash and contact details. `role` stays null until the team's role is revealed,
 * and the answer does not tell whether one has been assigned.
 */
authRouter.get('/me', requireAuth, async (req, res, next) => {
  try {
    const { userId, accountRole, teamId, zoneCode } = req.auth!;
    const auth = { userId, accountRole, teamId, zoneCode };
    if (accountRole !== AccountRole.PARTICIPANT || !teamId) {
      res.status(200).json({ success: true, data: { auth } });
      return;
    }

    const row = await prisma.team.findUnique({
      where: { id: teamId },
      select: {
        id: true,
        teamCode: true,
        name: true,
        college: true,
        suitColor: true,
        isReady: true,
        isEliminated: true,
        eliminatedRound: true,
        zone: { select: { code: true, name: true, currentPhase: true, status: true } },
        secretRole: { select: { role: true, revealedToTeamAt: true } },
      },
    });
    if (!row) throw new AppError(404, 'TEAM_NOT_FOUND', 'Team not found');

    const revealedAt = row.secretRole?.revealedToTeamAt;
    const revealed = revealedAt != null && revealedAt.getTime() <= Date.now();
    const team = {
      id: row.id,
      teamCode: row.teamCode,
      name: row.name,
      college: row.college,
      suitColor: row.suitColor,
      isReady: row.isReady,
      isEliminated: row.isEliminated,
      eliminatedRound: row.eliminatedRound,
      zone: {
        code: row.zone.code,
        name: row.zone.name,
        currentPhase: row.zone.currentPhase,
        status: row.zone.status,
      },
      role: revealed ? row.secretRole!.role : null,
    };
    res.status(200).json({ success: true, data: { auth, team } });
  } catch (err) {
    next(err);
  }
});
