import jwt from 'jsonwebtoken';
import { AccountRole, ZoneCode } from '@prisma/client';
import { env } from '../config/env.js';

export interface AuthTokenClaims {
  sub: string; // User ID
  accountRole: AccountRole;
  teamId?: string;
  zoneCode?: ZoneCode;
}

export function signAuthToken(claims: AuthTokenClaims): string {
  return jwt.sign(claims, env.JWT_SECRET, {
    expiresIn: env.JWT_EXPIRES_IN as jwt.SignOptions['expiresIn'],
    issuer: 'among-us-platform',
    audience: 'among-us-clients',
  });
}

export function verifyAuthToken(token: string): AuthTokenClaims {
  const decoded = jwt.verify(token, env.JWT_SECRET, {
    algorithms: ['HS256'],
    issuer: 'among-us-platform',
    audience: 'among-us-clients',
  });

  if (typeof decoded === 'string' || typeof decoded.sub !== 'string' || !decoded.accountRole) {
    throw new Error('Malformed token claims');
  }

  return decoded as unknown as AuthTokenClaims;
}
