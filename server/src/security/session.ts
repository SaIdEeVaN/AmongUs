import { AccountRole } from '@prisma/client';
import { prisma } from '../db/prisma.js';
import type { AuthenticatedContext } from '../types/express.js';
import { AuthTokenClaims, verifyAuthToken } from './jwt.js';

/**
 * Turns a bearer token into the caller's identity, or null when the token is no good.
 *
 * A signed token only says what was true at sign-in, so the account is read again every time: it must still exist and
 * be active, with the role, team and zone the token was issued for. Database errors are thrown, not reported as null.
 */
export async function resolveSession(token: string): Promise<AuthenticatedContext | null> {
  let claims: AuthTokenClaims;
  try {
    claims = verifyAuthToken(token);
  } catch {
    return null;
  }

  const user = await prisma.user.findUnique({
    where: { id: claims.sub },
    select: {
      isActive: true,
      accountRole: true,
      moderator: { select: { assignedZone: true } },
      participant: {
        select: { team: { select: { id: true, zoneId: true, zone: { select: { code: true } } } } },
      },
    },
  });
  if (!user || !user.isActive || user.accountRole !== claims.accountRole) return null;

  const current: AuthenticatedContext = { userId: claims.sub, accountRole: user.accountRole };
  if (user.accountRole === AccountRole.PARTICIPANT) {
    if (!user.participant) return null;
    current.teamId = user.participant.team.id;
    current.zoneId = user.participant.team.zoneId;
    current.zoneCode = user.participant.team.zone.code;
  } else if (user.accountRole === AccountRole.MODERATOR) {
    current.zoneCode = user.moderator?.assignedZone ?? undefined;
  }

  return current.teamId === claims.teamId && current.zoneCode === claims.zoneCode ? current : null;
}
