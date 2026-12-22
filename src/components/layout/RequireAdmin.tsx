import React from 'react';
import { Navigate } from 'react-router-dom';
import { useGame } from '@/context/GameContext';

/**
 * Keeps the organizer console behind the sign-in. It is a convenience for people, not a security
 * boundary: this code runs in the visitor's browser, so real data must stay behind the API's own checks.
 */
export const RequireAdmin: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAdmin } = useGame();
  if (!isAdmin) return <Navigate to="/login" replace state={{ mode: 'admin' }} />;
  return <>{children}</>;
};
