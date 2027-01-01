import React from 'react';
import { Navigate } from 'react-router-dom';
import { useSession, type StaffSessionInfo, type TeamSessionInfo } from '@/services/liveClient';

/**
 * Keeps protected participant and organizer routes behind genuine backend session auth.
 * Real authorization is always enforced server-side.
 */
export const RequireTeam: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const team = useSession<TeamSessionInfo>('team');
  if (!team?.token) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export const RequireAdmin: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const staff = useSession<StaffSessionInfo>('staff');
  const allowed = Boolean(staff?.token && ['admin', 'mc', 'judge'].includes(staff.role));
  if (!allowed) return <Navigate to="/login" replace state={{ mode: 'admin' }} />;
  return <>{children}</>;
};

export const RequireModerator: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const staff = useSession<StaffSessionInfo>('staff');
  const allowed = Boolean(staff?.token && ['moderator', 'admin'].includes(staff.role));
  if (!allowed) return <Navigate to="/login" replace state={{ mode: 'admin' }} />;
  return <>{children}</>;
};
