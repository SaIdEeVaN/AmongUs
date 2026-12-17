import { NextFunction, Request, Response } from 'express';
import { AccountRole, ZoneCode } from '@prisma/client';
import { verifyAuthToken } from '../security/jwt.js';
import { AppError } from './errorHandler.js';

export function requireAuth(req: Request, _res: Response, next: NextFunction): void {
  const header = req.headers.authorization;
  if (!header || !header.startsWith('Bearer ')) {
    next(new AppError(401, 'UNAUTHORIZED', 'Missing or invalid Authorization Bearer token'));
    return;
  }

  const token = header.slice('Bearer '.length).trim();
  try {
    const claims = verifyAuthToken(token);
    req.auth = {
      userId: claims.sub,
      accountRole: claims.accountRole,
      teamId: claims.teamId,
      zoneCode: claims.zoneCode,
    };
    next();
  } catch {
    next(new AppError(401, 'INVALID_TOKEN', 'Authentication token is expired or invalid'));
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
 * - MODERATOR and PARTICIPANT may only access their assigned zone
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
