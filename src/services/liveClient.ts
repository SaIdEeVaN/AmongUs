import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';

export type SessionKind = 'team' | 'staff';

export interface TeamSessionInfo {
  token: string;
  team: {
    id: string;
    name: string;
    members?: string[];
    zone?: number | null;
    status?: string;
    ghost?: boolean;
  };
}

export interface StaffSessionInfo {
  token: string;
  username: string;
  role: 'admin' | 'moderator' | 'mc' | 'judge';
  zone: number | null;
}

export interface ApiError extends Error {
  status?: number;
  data?: Record<string, unknown>;
}

const KEYS: Record<SessionKind, string> = {
  team: 'amongus.team',
  staff: 'amongus.staff',
};

const sessionSubs = new Set<() => void>();
const cache: Partial<Record<SessionKind, { raw: string | null; value: unknown }>> = {};
const ended: Partial<Record<SessionKind, string>> = {};

function snapshot<T>(kind: SessionKind): T | null {
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(KEYS[kind]);
  } catch {
    raw = null;
  }
  const hit = cache[kind];
  if (!hit || hit.raw !== raw) {
    let value: unknown = null;
    try {
      value = raw ? JSON.parse(raw) : null;
    } catch {
      value = null;
    }
    cache[kind] = { raw, value };
  }
  return (cache[kind]?.value as T | null) ?? null;
}

export const liveSession = {
  get<T = TeamSessionInfo | StaffSessionInfo>(kind: SessionKind): T | null {
    if (typeof window === 'undefined') return null;
    return snapshot<T>(kind);
  },
  getTeam(): TeamSessionInfo | null {
    return this.get<TeamSessionInfo>('team');
  },
  getStaff(): StaffSessionInfo | null {
    return this.get<StaffSessionInfo>('staff');
  },
  set<T>(kind: SessionKind, value: T): void {
    try {
      window.localStorage.setItem(KEYS[kind], JSON.stringify(value));
    } catch {
      // restricted browsing mode
    }
    delete ended[kind];
    if (kind === 'team') syncWsAuth();
    sessionSubs.forEach((fn) => fn());
  },
  clear(kind: SessionKind): void {
    try {
      window.localStorage.removeItem(KEYS[kind]);
    } catch {
      // restricted browsing mode
    }
    if (kind === 'team') {
      try {
        window.sessionStorage.removeItem('amongus.event_mode_armed');
        window.localStorage.removeItem('amongus.workspace.drafts');
        window.localStorage.removeItem('amongus.workspace.aside');
      } catch {
        // ignore storage errors
      }
      syncWsAuth();
    }
    sessionSubs.forEach((fn) => fn());
  },
};

export function sessionEndedAt(kind: SessionKind): string | undefined {
  return ended[kind];
}

export function useSession<T = TeamSessionInfo>(kind: SessionKind = 'team'): T | null {
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (
        event.storageArea === window.localStorage &&
        (event.key === null || event.key === KEYS[kind])
      ) {
        sessionSubs.forEach((fn) => fn());
      }
    };
    window.addEventListener('storage', onStorage);
    return () => window.removeEventListener('storage', onStorage);
  }, [kind]);

  return useSyncExternalStore(
    (cb) => {
      sessionSubs.add(cb);
      return () => {
        sessionSubs.delete(cb);
      };
    },
    () => snapshot<T>(kind),
    () => null,
  );
}

export const API_ORIGIN = (import.meta.env.VITE_API_ORIGIN as string | undefined) || '';
const WS_ORIGIN = (import.meta.env.VITE_WS_ORIGIN as string | undefined) || '';

export function apiUrl(path: string): string {
  return `${API_ORIGIN}${path}`;
}

export async function liveApi<T = Record<string, unknown>>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    kind?: SessionKind | 'public';
    fileType?: string;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const { method = 'GET', body, kind = 'team', fileType, signal } = options;
  const who = kind === 'team' || kind === 'staff' ? liveSession.get<{ token?: string }>(kind) : null;
  const headers: Record<string, string> = {};
  if (who?.token) headers.Authorization = `Bearer ${who.token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  const response = await fetch(`${API_ORIGIN}${path}`, {
    method,
    signal,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.ok && fileType) {
    const ct = response.headers.get('content-type')?.split(';')[0] ?? '';
    if (ct !== fileType) throw new Error('Unexpected file type returned by server.');
    return (await response.blob()) as unknown as T;
  }

  const isJson = (response.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    if (
      response.status === 401 &&
      (kind === 'team' || kind === 'staff') &&
      who?.token &&
      liveSession.get<{ token?: string }>(kind)?.token === who.token
    ) {
      if (path !== '/api/logout') ended[kind] = window.location.pathname;
      liveSession.clear(kind);
    }
    const msg =
      typeof data === 'object' && data !== null && 'error' in data && typeof data.error === 'string'
        ? data.error
        : `Request failed (HTTP ${response.status})`;
    const err = new Error(msg) as ApiError;
    err.status = response.status;
    const retry = Number(response.headers.get('retry-after'));
    err.data =
      typeof data === 'object' && data !== null
        ? { ...(retry > 0 ? { retry_in: retry } : {}), ...(data as Record<string, unknown>) }
        : undefined;
    throw err;
  }

  return data as T;
}

export async function liveSignOut(kind: SessionKind): Promise<{ confirmed: boolean }> {
  const token = liveSession.get<{ token?: string }>(kind)?.token;
  if (!token) return { confirmed: true };
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 5000);
  let confirmed = true;
  try {
    await liveApi('/api/logout', { method: 'POST', kind, signal: controller.signal });
  } catch (e) {
    const status = (e as ApiError).status;
    confirmed = status === 401;
  } finally {
    window.clearTimeout(timer);
    if (liveSession.get<{ token?: string }>(kind)?.token === token) {
      liveSession.clear(kind);
    }
  }
  return { confirmed };
}

// ============================================================================
// Single shared WebSocket client (zero role data transmitted over WS)
// Server nudges `{ t: "v", v, now }`; clients refetch with jitter to smooth 200-300+ clients.
// ============================================================================
type WsListener = () => void;
type WsStatusListener = (connected: boolean) => void;

const wsListeners = new Set<WsListener>();
const wsStatusListeners = new Set<WsStatusListener>();
let socket: WebSocket | null = null;
let reconnectTimer: number | null = null;
let idleCloseTimer: number | null = null;
let reconnectAttempts = 0;
let wsConnected = false;

function setWsConnected(next: boolean) {
  if (wsConnected === next) return;
  wsConnected = next;
  wsStatusListeners.forEach((fn) => fn(next));
}

export function syncWsAuth(): void {
  if (!socket || socket.readyState !== WebSocket.OPEN) return;
  const team = liveSession.getTeam();
  try {
    if (team?.token) {
      socket.send(JSON.stringify({ t: 'auth', token: team.token }));
    } else {
      socket.send(JSON.stringify({ t: 'unauth' }));
    }
  } catch {
    // socket closing; reconnect will re-authenticate
  }
}

function scheduleReconnect() {
  if (!wsListeners.size) return;
  if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
  const delay = Math.min(15000, 1000 * 2 ** Math.min(reconnectAttempts++, 4));
  reconnectTimer = window.setTimeout(connectSocket, delay * (0.75 + Math.random() * 0.5));
}

function connectSocket() {
  if (typeof window === 'undefined' || !wsListeners.size) return;
  if (socket && socket.readyState <= WebSocket.OPEN) return;
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const base = WS_ORIGIN || `${proto}//${window.location.host}`;
  let current: WebSocket;
  try {
    current = new WebSocket(`${base}/ws`);
  } catch {
    setWsConnected(false);
    scheduleReconnect();
    return;
  }
  socket = current;
  current.onopen = () => {
    if (socket !== current) return;
    setWsConnected(true);
    syncWsAuth();
    if (reconnectAttempts > 0) wsListeners.forEach((fn) => fn());
    reconnectAttempts = 0;
  };
  current.onmessage = (event) => {
    if (socket !== current) return;
    let message: { t?: string; now?: number } | null = null;
    try {
      message = JSON.parse(event.data);
    } catch {
      return;
    }
    if (message?.now) noteServerTime(message.now);
    if (message?.t === 'v') wsListeners.forEach((fn) => fn());
  };
  current.onclose = () => {
    if (socket !== current) return;
    socket = null;
    setWsConnected(false);
    scheduleReconnect();
  };
  current.onerror = () => {
    // onclose will trigger reconnection with jitter
  };
}

export function subscribeLive(fn: WsListener): () => void {
  if (idleCloseTimer !== null) {
    window.clearTimeout(idleCloseTimer);
    idleCloseTimer = null;
  }
  wsListeners.add(fn);
  connectSocket();
  return () => {
    wsListeners.delete(fn);
    if (wsListeners.size) return;
    idleCloseTimer = window.setTimeout(() => {
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      reconnectAttempts = 0;
      const old = socket;
      socket = null;
      setWsConnected(false);
      old?.close();
    }, 250);
  };
}

export function useWsConnected(): boolean {
  const [connected, setConnected] = useState(wsConnected);
  useEffect(() => {
    setConnected(wsConnected);
    wsStatusListeners.add(setConnected);
    return () => {
      wsStatusListeners.delete(setConnected);
    };
  }, []);
  return connected;
}

/**
 * Coalesced live fetch hook: one in-flight read per view, jittered WebSocket nudge refetch,
 * automatic fallback polling if WS disconnects, and immediate catch-up on reconnect/online.
 */
export function useLive<T = Record<string, unknown>>(
  path: string,
  options: {
    kind?: SessionKind | 'public';
    interval?: number;
    safetyPoll?: number;
    enabled?: boolean;
  } = {},
): { data: T | null; error: ApiError | null; loading: boolean; reload: () => void } {
  const { kind = 'team', interval = 4000, safetyPoll = 15000, enabled = true } = options;
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState<boolean>(enabled);
  const refreshRef = useRef<(() => void) | null>(null);

  const reload = useCallback(() => {
    refreshRef.current?.();
  }, []);

  useEffect(() => {
    setData(null);
    setError(null);
    if (!enabled) {
      setLoading(false);
      return;
    }
    setLoading(true);

    let activeReq: AbortController | null = null;
    let deferred = false;
    let disposed = false;
    let nudgeTimer: number | null = null;
    let lastLoaded = Date.now();

    const load = async () => {
      if (disposed) return;
      if (activeReq) {
        deferred = true;
        return;
      }
      if (nudgeTimer !== null) {
        window.clearTimeout(nudgeTimer);
        nudgeTimer = null;
      }
      const ctrl = new AbortController();
      activeReq = ctrl;
      const timeout = window.setTimeout(() => ctrl.abort(), 12000);
      try {
        const next = await liveApi<T>(path, { kind, signal: ctrl.signal });
        if (disposed) return;
        if (next && typeof next === 'object' && 'now' in next && typeof (next as { now?: unknown }).now === 'number') {
          noteServerTime((next as { now: number }).now);
        }
        setData(next);
        setError(null);
        setLoading(false);
      } catch (e) {
        if (!disposed) {
          setError(
            ctrl.signal.aborted
              ? (new Error('Server took too long to respond.') as ApiError)
              : (e as ApiError),
          );
          setLoading(false);
        }
      } finally {
        window.clearTimeout(timeout);
        lastLoaded = Date.now();
        activeReq = null;
        if (deferred && !disposed) {
          deferred = false;
          void load();
        }
      }
    };

    const nudge = () => {
      if (nudgeTimer !== null) window.clearTimeout(nudgeTimer);
      nudgeTimer = window.setTimeout(() => {
        void load();
      }, 120 + Math.random() * 500);
    };

    refreshRef.current = () => {
      void load();
    };
    void load();

    const unsubscribe = subscribeLive(nudge);
    const poll = window.setInterval(() => {
      if (activeReq || (socket?.readyState === WebSocket.OPEN && Date.now() - lastLoaded < safetyPoll)) {
        return;
      }
      void load();
    }, interval);

    window.addEventListener('online', nudge);
    return () => {
      disposed = true;
      refreshRef.current = null;
      activeReq?.abort();
      unsubscribe();
      window.clearInterval(poll);
      if (nudgeTimer !== null) window.clearTimeout(nudgeTimer);
      window.removeEventListener('online', nudge);
    };
  }, [path, kind, interval, safetyPoll, enabled]);

  return { data, error, loading, reload };
}

// ============================================================================
// Server-synchronized clock utilities (offset correction)
// ============================================================================
let clockOffset = 0;

export function noteServerTime(serverUnixSec?: number | null): void {
  if (typeof serverUnixSec === 'number' && Number.isFinite(serverUnixSec)) {
    clockOffset = serverUnixSec - Date.now() / 1000;
  }
}

export function serverNow(): number {
  return Date.now() / 1000 + clockOffset;
}

export interface LiveEventBlock {
  status: 'setup' | 'running' | 'break' | 'finished';
  round: number;
  title: string;
  phase: string;
  rt: number;
  scale: number;
  paused: boolean;
  started_at: number | null;
  paused_total: number;
  paused_at: number | null;
  total_rounds: number;
  reveal_open: boolean;
  notice?: string | null;
  finale?: boolean;
  finale_paused?: boolean;
  windows: number[];
  hard_stop: number;
  round_seconds: number;
  voting_at: number;
  voting_lock: number;
  discussion_at: number;
  clue_draft_at: number;
}

export function roundTime(event: Partial<LiveEventBlock> | null | undefined, now: number): number {
  if (!event || event.status !== 'running' || event.started_at == null) return 0;
  const until = event.paused_at ?? now;
  const real = Math.max(0, until - event.started_at - (event.paused_total || 0));
  return Math.min(real * (event.scale || 1), event.round_seconds || 1800);
}

export function useNow(ms = 250): number {
  const [now, setNow] = useState<number>(() => serverNow());
  useEffect(() => {
    const id = window.setInterval(() => setNow(serverNow()), ms);
    return () => window.clearInterval(id);
  }, [ms]);
  return now;
}

export function formatMmSs(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

export interface ServerHealth {
  ok: boolean;
  loading: boolean;
  now?: number;
  status?: string;
  round?: number;
  teams?: number;
  demo?: boolean;
  registration?: boolean;
  registration_code?: boolean;
  start_at?: number | null;
  runner?: string;
}

export function useHealth(interval = 12000): ServerHealth {
  const [health, setHealth] = useState<ServerHealth>({ ok: false, loading: true });
  useEffect(() => {
    if (!interval) return;
    let dead = false;
    let timer: number | null = null;
    const ctrl = new AbortController();

    const ping = async () => {
      try {
        const res = await fetch(`${API_ORIGIN}/api/health`, { cache: 'no-store', signal: ctrl.signal });
        const ct = res.headers.get('content-type') || '';
        if (!res.ok || !ct.includes('application/json')) throw new Error(String(res.status));
        const json = (await res.json()) as Partial<ServerHealth>;
        if (json.now) noteServerTime(json.now);
        if (!dead) setHealth({ ...json, ok: true, loading: false });
      } catch {
        if (!dead) setHealth({ ok: false, loading: false });
      }
      if (!dead) timer = window.setTimeout(ping, interval);
    };

    void ping();
    return () => {
      dead = true;
      ctrl.abort();
      if (timer !== null) window.clearTimeout(timer);
    };
  }, [interval]);
  return health;
}
