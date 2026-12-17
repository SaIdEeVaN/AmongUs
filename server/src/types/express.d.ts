import { AccountRole, ZoneCode } from '@prisma/client';

export interface AuthenticatedContext {
  userId: string;
  accountRole: AccountRole;
  teamId?: string;
  zoneCode?: ZoneCode;
}

declare global {
  namespace Express {
    interface Request {
      auth?: AuthenticatedContext;
    }
  }
}
