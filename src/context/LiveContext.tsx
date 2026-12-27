import React, { createContext, useContext, useEffect } from 'react';
import {
  api,
  EventClock,
  HealthStatus,
  noteServerTime,
  roundTime,
  signOut,
  StoredStaffSession,
  StoredTeamSession,
  useHealth,
  useLive,
  useNow,
  useSession,
} from '@/services/liveApi';
import { setPreview, usePreview, PreviewState } from '@/services/previewTour';

export interface LiveTeamState {
  now: number;
  event: EventClock;
  team: {
    id: string;
    name: string;
    zone: number | null;
    tier?: string;
    status: string;
    seat?: string;
    ghost?: boolean;
  };
  chaos: { card: string; text: string; started_rt?: number; ends_rt?: number | null; swap_every?: number | null } | null;
  reactor: { zone: number; ends_rt: number; count?: number }[];
  huddle: { zone: number; until_rt: number; by?: string } | null;
  clue: { round: number; text: string; notes: { kind: string; text: string }[] } | null;
  history: { round: number; text: string; notes?: { kind: string; text: string }[] }[];
  voting: {
    open: boolean;
    mine: { target: string | null; module: string | null; window: number | null } | null;
    candidates: { id: string; name: string; members?: string[] }[];
    ghosts: { id: string; name: string; members?: string[] }[];
    modules: string[];
    windows: { id: number; label: string }[];
    turnout: { cast: number; eligible: number };
  };
  resolution: {
    status: string;
    reason: string;
    valid: number;
    skips: number;
    counts: { id: string; name: string; votes: number }[];
    ejected: { id: string; name: string; role: 'crewmate' | 'impostor' | 'detective' } | null;
  } | null;
  scores: {
    total: number;
    by_round: Record<string, Record<string, number>>;
    lines?: Record<string, unknown>;
    rank?: number | null;
    zone_size?: number;
  };
  tools: { scan: boolean; hint: boolean; revert: boolean; buzzer: boolean };
  release?: { round: number; available: boolean };
  mission?: {
    brief: string[];
    tests?: { modules: Record<string, { passed: number; failed: number }>; passed: number; failed: number; at: number } | null;
    doctor?: { ok: boolean; at: number } | null;
    upload?: { status: string; late: boolean; at: number } | null;
    attempts: number;
    drops: number;
  };
  workspace?: { enabled: boolean; rev?: number };
  uploads?: boolean;
  demo?: boolean;
}

interface LiveContextValue {
  health: HealthStatus;
  teamSession: StoredTeamSession | null;
  staffSession: StoredStaffSession | null;
  preview: PreviewState | null;
  state: LiveTeamState | null;
  stateError: Error | null;
  reloadState: () => void;
  now: number;
  rt: number;
  logoutTeam: () => Promise<void>;
  logoutStaff: () => Promise<void>;
}

const LiveContext = createContext<LiveContextValue | null>(null);

export const LiveProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const teamSession = useSession('team');
  const staffSession = useSession('staff');
  const preview = usePreview();
  const inGame = Boolean(teamSession || preview);

  const health = useHealth(inGame ? 0 : 4000);
  const { data: state, error: stateError, reload: reloadState } = useLive<LiveTeamState>('/api/state', {
    enabled: inGame,
  });
  const now = useNow(250);

  useEffect(() => {
    if (state?.now) noteServerTime(state.now);
  }, [state?.now]);

  // If the server is NOT a showcase (health.demo === false), never leave stale preview state behind.
  useEffect(() => {
    if (health.ok && !health.demo && preview && import.meta.env.VITE_PREVIEW !== '1') {
      setPreview(null);
    }
  }, [health.ok, health.demo, preview]);

  // Warm the in-browser Pyodide test worker passively only when browser workspaces are enabled
  useEffect(() => {
    if (state?.workspace?.enabled && !preview && state?.event?.status !== 'finished') {
      void import('@/mission/runner').then((m) => m.warm()).catch(() => {});
    }
  }, [state?.workspace?.enabled, state?.event?.status, preview]);

  // Register browser readiness for teams using browser IDE (ship doctor on laptop outranks this)
  useEffect(() => {
    let cancelled = false;
    if (!state?.workspace?.enabled || preview) return;
    let told = false;
    let unsub: (() => void) | undefined;
    void import('@/mission/runner').then(({ onRunnerPhase, runnerPhase }) => {
      if (cancelled) return;
      const sendReady = () => {
        if (!told && runnerPhase() === 'ready') {
          told = true;
          api('/api/ship/doctor', {
            method: 'POST',
            body: { ok: true, via: 'browser', checks: [{ name: 'Python runs in this browser', ok: true }] },
          }).catch(() => {});
        }
      };
      sendReady();
      unsub = onRunnerPhase(sendReady);
    });
    return () => {
      cancelled = true;
      unsub?.();
    };
  }, [state?.workspace?.enabled, preview]);

  const rt = state ? roundTime(state.event, now) : 0;

  const logoutTeam = async () => {
    if (preview) {
      setPreview(null);
      return;
    }
    await signOut('team');
  };

  const logoutStaff = async () => {
    await signOut('staff');
  };

  return (
    <LiveContext.Provider
      value={{
        health,
        teamSession,
        staffSession,
        preview,
        state,
        stateError,
        reloadState,
        now,
        rt,
        logoutTeam,
        logoutStaff,
      }}
    >
      {children}
    </LiveContext.Provider>
  );
};

export function useLiveGame(): LiveContextValue {
  const ctx = useContext(LiveContext);
  if (!ctx) throw new Error('useLiveGame must be used inside LiveProvider');
  return ctx;
}
