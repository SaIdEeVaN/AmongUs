import React, { createContext, useContext } from 'react';
import {
  type ApiError,
  type LiveEventBlock,
  type ServerHealth,
  type StaffSessionInfo,
  type TeamSessionInfo,
  roundTime,
  useHealth,
  useLive,
  useNow,
  useSession,
  useWsConnected,
} from '@/services/liveClient';

export interface LiveTeamState {
  now: number;
  event: LiveEventBlock;
  team: {
    id: string;
    name: string;
    members: string[];
    zone: number | null;
    status: string;
    ghost: boolean;
  };
  chaos: {
    card: string;
    text: string;
    started_rt: number;
    ends_rt: number | null;
    swap_every: number | null;
  } | null;
  reactor: { zone: number; ends_rt: number; count: number; fixed: number }[];
  huddle: { until_rt: number } | null;
  clue: {
    round: number;
    text: string;
    notes: { kind: 'whisper' | 'smear' | string; text: string }[];
  } | null;
  history: {
    round: number;
    text: string;
    notes: { kind: string; text: string }[];
  }[];
  voting: {
    open: boolean;
    mine?: { target: string | null; module: string | null; window: number | null } | null;
    candidates?: { id: string; name: string; members: string[] }[];
    ghosts?: { id: string; name: string; members: string[] }[];
    modules?: string[];
    turnout?: { cast: number; eligible: number };
    windows?: { id: number; label: string }[];
  };
  resolution: {
    status: 'pending' | 'confirmed' | 'none' | string;
    reason: string | null;
    valid: number;
    skips: number;
    counts: { id: string; name: string; votes: number }[];
    ejected: { id: string; name: string; role: string } | null;
  } | null;
  scores: {
    total: number;
    by_round: Record<string, Record<string, number>>;
    lines: Record<string, { label: string; points: number }[]>;
    rank: number | null;
    zone_size: number;
  };
  tools: { scan: boolean; hint: boolean; revert: boolean; buzzer: boolean };
  release: { round: number; available: boolean };
  mission: {
    brief: string[];
    tests: { modules: Record<string, unknown>; passed: number; failed: number; at: number } | null;
    doctor: { ok: boolean; at: number | null } | null;
    upload: { status: string; late: boolean; at: number } | null;
    attempts: number;
    drops: number;
  };
  uploads: boolean;
  demo: boolean;
  workspace: {
    enabled?: boolean;
    open: boolean;
    rev?: number;
    language?: string | null;
    files?: number;
    saved_at?: number | null;
    submitted_at?: number | null;
  } | null;
}

interface LiveContextValue {
  health: ServerHealth;
  wsConnected: boolean;
  teamSession: TeamSessionInfo | null;
  staffSession: StaffSessionInfo | null;
  teamState: LiveTeamState | null;
  teamStateError: ApiError | null;
  teamStateLoading: boolean;
  reloadTeamState: () => void;
  isLiveTeam: boolean;
  isLiveStaff: boolean;
  now: number;
  rt: number;
}

const LiveContext = createContext<LiveContextValue | null>(null);

export const LiveProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const health = useHealth(15000);
  const wsConnected = useWsConnected();
  const teamSession = useSession<TeamSessionInfo>('team');
  const staffSession = useSession<StaffSessionInfo>('staff');
  const now = useNow(500);

  const {
    data: teamState,
    error: teamStateError,
    loading: teamStateLoading,
    reload: reloadTeamState,
  } = useLive<LiveTeamState>('/api/state', {
    kind: 'team',
    interval: 4000,
    safetyPoll: 15000,
    enabled: Boolean(teamSession?.token),
  });

  const rt = roundTime(teamState?.event, now);

  return (
    <LiveContext.Provider
      value={{
        health,
        wsConnected,
        teamSession,
        staffSession,
        teamState,
        teamStateError,
        teamStateLoading,
        reloadTeamState,
        isLiveTeam: Boolean(teamSession?.token),
        isLiveStaff: Boolean(staffSession?.token),
        now,
        rt,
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
