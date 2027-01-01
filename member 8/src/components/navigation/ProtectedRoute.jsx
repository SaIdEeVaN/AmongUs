import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { UnauthorizedPage } from './UnauthorizedPage';

export function ProtectedModeratorRoute({ children }) {
  const { moderatorSession } = useAuth();
  const location = useLocation();
  if (!moderatorSession) {
    return <Navigate to="/control/moderator/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}

export function ProtectedAdminRoute({ children, permission = null }) {
  const { adminSession, canAdmin } = useAuth();
  const location = useLocation();
  if (!adminSession) {
    return <Navigate to="/control/admin/login" state={{ from: location.pathname }} replace />;
  }
  if (permission && !canAdmin(permission)) {
    return (
      <UnauthorizedPage
        reason={`Your current simulated role (${adminSession.adminRoleLabel}) does not have the "${permission}" permission.`}
        backTo="/control/admin"
        backLabel="Return to Admin Dashboard"
      />
    );
  }
  return children;
}
