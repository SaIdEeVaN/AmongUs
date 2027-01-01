import React, { createContext, useContext, useState, useCallback } from 'react';
import { ZONES } from '../data/mockData';
import { ADMIN_ROLES, hasAdminPermission } from '../services/permissions';

const AuthContext = createContext(null);

const MOD_KEY = 'amongus_sim_moderator';
const ADMIN_KEY = 'amongus_sim_admin';

function readStored(key) {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  // Temporary frontend-only session simulation. Not real authentication or security.
  const [moderatorSession, setModeratorSession] = useState(() => readStored(MOD_KEY));
  const [adminSession, setAdminSession] = useState(() => readStored(ADMIN_KEY));

  const loginModerator = useCallback(({ zoneId, displayName }) => {
    const zone = ZONES.find((z) => z.id === zoneId) || ZONES[0];
    const session = {
      role: 'MODERATOR',
      zoneId: zone.id,
      zoneName: zone.name,
      zoneCode: zone.code,
      deck: zone.deck,
      displayName: (displayName || '').trim() || zone.moderatorName,
      loggedInAt: new Date().toISOString(),
    };
    setModeratorSession(session);
    try {
      sessionStorage.setItem(MOD_KEY, JSON.stringify(session));
    } catch {
      // ignore
    }
    return session;
  }, []);

  const logoutModerator = useCallback(() => {
    setModeratorSession(null);
    try {
      sessionStorage.removeItem(MOD_KEY);
    } catch {
      // ignore
    }
  }, []);

  const loginAdmin = useCallback(({ roleId, displayName }) => {
    const roleMeta = ADMIN_ROLES[roleId] || ADMIN_ROLES.HEAD_GM;
    const session = {
      role: 'ADMIN',
      adminRoleId: roleMeta.id,
      adminRoleLabel: roleMeta.label,
      badge: roleMeta.badge,
      displayName: (displayName || '').trim() || roleMeta.label,
      loggedInAt: new Date().toISOString(),
    };
    setAdminSession(session);
    try {
      sessionStorage.setItem(ADMIN_KEY, JSON.stringify(session));
    } catch {
      // ignore
    }
    return session;
  }, []);

  const switchAdminRole = useCallback((roleId) => {
    const roleMeta = ADMIN_ROLES[roleId];
    if (!roleMeta) return;
    setAdminSession((prev) => {
      if (!prev) return prev;
      const updated = {
        ...prev,
        adminRoleId: roleMeta.id,
        adminRoleLabel: roleMeta.label,
        badge: roleMeta.badge,
      };
      try {
        sessionStorage.setItem(ADMIN_KEY, JSON.stringify(updated));
      } catch {
        // ignore
      }
      return updated;
    });
  }, []);

  const logoutAdmin = useCallback(() => {
    setAdminSession(null);
    try {
      sessionStorage.removeItem(ADMIN_KEY);
    } catch {
      // ignore
    }
  }, []);

  const canAdmin = useCallback(
    (permission) => {
      if (!adminSession) return false;
      return hasAdminPermission(adminSession.adminRoleId, permission);
    },
    [adminSession]
  );

  return (
    <AuthContext.Provider
      value={{
        moderatorSession,
        adminSession,
        loginModerator,
        logoutModerator,
        loginAdmin,
        switchAdminRole,
        logoutAdmin,
        canAdmin,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
