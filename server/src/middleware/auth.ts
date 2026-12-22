import { NextFunction, Request, Response } from 'express';
import { AccountRole, ZoneCode } from '@prisma/client';
import { resolveSession } from '../security/session.js';
import { AppError } from './errorHandler.js';

export async function requireAuth(req: Request, _res: Response, next: NextFunction): Promise<void> {
  const header = req.headers.authorization;
  if (!header || !header.startsWith('Bearer ')) {
    next(new AppError(401, 'UNAUTHORIZED', 'Missing or invalid Authorization Bearer token'));
    return;
  }

  const token = header.slice('Bearer '.length).trim();
  try {
    const session = await resolveSession(token);
    if (!session) {
      throw new AppError(401, 'INVALID_TOKEN', 'Authentication token is expired or invalid');
    }
    req.auth = session;
    next();
  } catch (err) {
    next(err);
  }
}

export function requireRole(...allowedRoles: AccountRole[]) {
  return (req: Request, _res: Response, next: NextFunction): void => {
    if (!req.auth) {
      next(new AppError(401, 'UNAUTHORIZED', 'Authentication required'));
      return;
    }

    if (!allowedRoles.includes(req.auth.accountRole)) {
      next(new AppError(403, 'FORBIDDEN', 'Insufficient role permissions for this resource'));
      return;
    }

    next();
  };
}

/**
 * Enforces strict server-side zone isolation:
 * - ADMIN may inspect any zone
 * - MODERATOR and PARTICIPANT may only access their assigned zone; a moderator without one is refused
 */
export function requireZoneAccess(paramKey = 'zoneCode') {
  return (req: Request, _res: Response, next: NextFunction): void => {
    if (!req.auth) {
      next(new AppError(401, 'UNAUTHORIZED', 'Authentication required'));
      return;
    }

    if (req.auth.accountRole === AccountRole.ADMIN) {
      next();
      return;
    }

    const requestedZone = String(req.params[paramKey] || '').toUpperCase() as ZoneCode;
    if (!req.auth.zoneCode || req.auth.zoneCode !== requestedZone) {
      next(
        new AppError(
          403,
          'ZONE_ISOLATION_VIOLATION',
          `Access denied: your session is isolated to Zone ${req.auth.zoneCode ?? 'UNASSIGNED'}`,
        ),
      );
      return;
    }

    next();
  };
}
