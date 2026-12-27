import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { getPreview, previewResponse, usePreview } from './previewTour';

export type SessionKind = 'team' | 'staff';

export interface StoredTeamSession {
  token: string;
  team: {
    id: string;
    name: string;
    zone?: number | null;
    status?: string;
    ghost?: boolean;
  };
}

export interface StoredStaffSession {
  token: string;
  username: string;
  role: 'admin' | 'mc' | 'judge' | 'moderator';
  zone: number | null;
}

export interface ApiError extends Error {
  status?: number;
  data?: Record<string, unknown> & { retry_in?: number; current?: unknown };
}

export interface HealthStatus {
  ok: boolean;
  loading: boolean;
  waking: boolean;
  demo?: boolean;
  registration?: boolean;
  registration_code?: boolean;
  start_at?: number | null;
  status?: string;
  round?: number;
  runner?: string;
  version?: number;
  teams?: number;
}

export interface EventClock {
  status: string;
  round: number;
  round_no?: number;
  title?: string;
  phase?: string;
  paused?: boolean;
  paused_at?: number | null;
  paused_total?: number;
  started_at?: number | null;
  scale?: number;
  round_seconds: number;
  total_rounds?: number;
  windows?: number[];
  hard_stop: number;
  discussion_at?: number;
  voting_at?: number;
  voting_lock?: number;
  reveal_open?: boolean;
  notice?: string;
}

const KEYS: Record<SessionKind, string> = {
  team: 'amongus.team',
  staff: 'amongus.staff',
};

const API_ORIGIN = (import.meta.env.VITE_API_ORIGIN || '').replace(/\/$/, '');
const WS_ORIGIN = (import.meta.env.VITE_WS_ORIGIN || '').replace(/\/$/, '');

export function apiUrl(path: string): string {
  if (/^https?:\/\//.test(path)) return path;
  return `${API_ORIGIN}${path}`;
}

const sessionSubs = new Set<() => void>();
const cache: Partial<Record<SessionKind, { raw: string | null; value: unknown }>> = {};

function snapshot(kind: SessionKind): unknown {
  let raw: string | null = null;
  try {
    raw = localStorage.getItem(KEYS[kind]);
  } catch {
    /* private mode */
  }
  const entry = cache[kind];
  if (!entry || entry.raw !== raw) {
    let value: unknown = null;
    try {
      value = raw ? JSON.parse(raw) : null;
    } catch {
      value = null;
    }
    cache[kind] = { raw, value };
  }
  return cache[kind]!.value;
}

export const session = {
  get<T = StoredTeamSession>(kind: SessionKind): T | null {
    return snapshot(kind) as T | null;
  },
  set(kind: SessionKind, value: unknown) {
    localStorage.setItem(KEYS[kind], JSON.stringify(value));
    sessionSubs.forEach((fn) => fn());
  },
  clear(kind: SessionKind) {
    localStorage.removeItem(KEYS[kind]);
    sessionSubs.forEach((fn) => fn());
  },
};

export function useSession(kind: 'team'): StoredTeamSession | null;
export function useSession(kind: 'staff'): StoredStaffSession | null;
export function useSession(kind?: SessionKind): StoredTeamSession | StoredStaffSession | null;
export function useSession(kind: SessionKind = 'team'): StoredTeamSession | StoredStaffSession | null {
  useEffect(() => {
    function changed(event: StorageEvent) {
      if (event.storageArea === localStorage && (event.key === null || event.key === KEYS[kind])) {
        window.location.reload();
      }
    }
    window.addEventListener('storage', changed);
    return () => window.removeEventListener('storage', changed);
  }, [kind]);

  return useSyncExternalStore(
    (fn) => {
      sessionSubs.add(fn);
      return () => sessionSubs.delete(fn);
    },
    () => snapshot(kind) as StoredTeamSession | StoredStaffSession | null,
    () => null,
  );
}

export async function api<T = any>(
  path: string,
  {
    method = 'GET',
    body,
    kind = 'team',
    fileType,
    signal,
  }: {
    method?: string;
    body?: unknown;
    kind?: SessionKind | 'login' | 'public';
    fileType?: string;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  if (getPreview() && kind === 'team') {
    return previewResponse(path, method, body) as T;
  }
  const sessionKey = kind === 'team' || kind === 'staff' ? kind : null;
  const who = sessionKey ? session.get<{ token?: string }>(sessionKey) : null;
  const response = await fetch(apiUrl(path), {
    method,
    signal,
    headers: {
      ...(who?.token ? { Authorization: `Bearer ${who.token}` } : {}),
      ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.ok && fileType) {
    if (response.headers.get('content-type')?.split(';')[0] !== fileType) {
      throw new Error('Unexpected file type. Try again.');
    }
    return (await response.blob()) as unknown as T;
  }

  const isJson = (response.headers.get('content-type') || '').includes('json');
  const data = isJson ? await response.json() : await response.text();
  if (!response.ok) {
    if (
      response.status === 401 &&
      sessionKey &&
      who?.token &&
      session.get<{ token?: string }>(sessionKey)?.token === who.token
    ) {
      session.clear(sessionKey);
    }
    const err = new Error((data && data.error) || 'Request failed') as ApiError;
    err.status = response.status;
    const retry = Number(response.headers.get('retry-after'));
    err.data = retry > 0 ? { retry_in: retry, ...(typeof data === 'object' && data ? data : {}) } : data;
    throw err;
  }
  return data as T;
}

export async function signOut(kind: SessionKind) {
  const token = session.get<{ token?: string }>(kind)?.token;
  if (!token || (kind === 'team' && getPreview())) return;
  // Clear client session BEFORE revoking on server so active useLive hooks abort cleanly without firing 401 races.
  session.clear(kind);
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 5000);
  let unconfirmed = false;
  try {
    const response = await fetch(apiUrl('/api/logout'), {
      method: 'POST',
      signal: controller.signal,
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok && response.status !== 401) unconfirmed = true;
  } catch {
    unconfirmed = true;
  } finally {
    window.clearTimeout(timeout);
  }
  if (unconfirmed) {
    window.alert(
      'Signed out on this device. The server could not confirm sign-out, so the session may still be active.',
    );
  }
}

// --- Shared WebSocket nudge client ("{"t":"v"}") with backoff + jitter ---
const listeners = new Set<() => void>();
let socket: WebSocket | null = null;
let retryTimer: number | undefined;
let idleTimer: number | undefined;
let attempts = 0;

function reconnect() {
  if (!listeners.size) return;
  window.clearTimeout(retryTimer);
  const delay = Math.min(15000, 1000 * 2 ** Math.min(attempts++, 4));
  retryTimer = window.setTimeout(connect, delay * (0.75 + Math.random() * 0.5));
}

function connect() {
  if (!listeners.size || (socket && socket.readyState <= 1)) return;
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const base = WS_ORIGIN || `${proto}//${window.location.host}`;
  let current: WebSocket;
  try {
    current = new WebSocket(`${base}/ws`);
  } catch {
    reconnect();
    return;
  }
  socket = current;
  current.onopen = () => {
    if (socket !== current) return;
    if (attempts) listeners.forEach((fn) => fn());
    attempts = 0;
  };
  current.onmessage = (event) => {
    if (socket !== current) return;
    let message: { t?: string } | null = null;
    try {
      message = JSON.parse(event.data);
    } catch {
      return;
    }
    if (message?.t === 'v') listeners.forEach((fn) => fn());
  };
  current.onclose = () => {
    if (socket !== current) return;
    socket = null;
    reconnect();
  };
}

function onLive(fn: () => void) {
  window.clearTimeout(idleTimer);
  listeners.add(fn);
  connect();
  return () => {
    listeners.delete(fn);
    if (listeners.size) return;
    idleTimer = window.setTimeout(() => {
      window.clearTimeout(retryTimer);
      attempts = 0;
      const old = socket;
      socket = null;
      old?.close();
    }, 250);
  };
}

export function useLive<T = any>(
  path: string,
  {
    kind = 'team',
    interval = 4000,
    safetyPoll = 15000,
    enabled = true,
  }: {
    kind?: SessionKind | 'public';
    interval?: number;
    safetyPoll?: number;
    enabled?: boolean;
  } = {},
) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const refreshRef = useRef<(() => Promise<unknown>) | null>(null);
  const reload = useCallback(() => {
    void refreshRef.current?.();
  }, []);
  const preview = usePreview();
  const tour = kind === 'team' ? preview : null;
  const activeSession = useSession(kind === 'public' ? 'team' : kind);
  const active = enabled && (kind === 'public' || Boolean(activeSession?.token) || Boolean(tour));

  useEffect(() => {
    setData(null);
    setError(null);
    if (!active) return;

    let request: AbortController | null = null;
    let deferred = false;
    let disposed = false;
    let timer: number | undefined;
    let last = Date.now();

    async function load() {
      if (disposed) return;
      if (!tour && (kind === 'team' || kind === 'staff') && !session.get<{ token?: string }>(kind)?.token) {
        return;
      }
      if (request) {
        deferred = true;
        return;
      }
      window.clearTimeout(timer);
      const ctrl = new AbortController();
      request = ctrl;
      const deadline = window.setTimeout(() => ctrl.abort(), 12000);
      try {
        const next = await api<T>(path, { kind, signal: ctrl.signal });
        if (disposed) return;
        setData(next);
        setError(null);
        return next;
      } catch (e) {
        if (!disposed) {
          setError(ctrl.signal.aborted ? new Error('The server took too long to respond.') : (e as Error));
        }
      } finally {
        window.clearTimeout(deadline);
        last = Date.now();
        request = null;
        if (deferred && !disposed) {
          deferred = false;
          void load();
        }
      }
    }

    function nudge() {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        void load();
      }, 120 + Math.random() * 500);
    }

    refreshRef.current = load;
    void load();
    const off = tour ? null : onLive(nudge);
    const poll = window.setInterval(
      () => {
        if (request || (!tour && socket?.readyState === 1 && Date.now() - last < safetyPoll)) return;
        void load();
      },
      tour ? 1000 : interval,
    );
    window.addEventListener('online', nudge);

    return () => {
      disposed = true;
      refreshRef.current = null;
      request?.abort();
      off?.();
      window.clearInterval(poll);
      window.clearTimeout(timer);
      window.removeEventListener('online', nudge);
    };
  }, [path, kind, interval, safetyPoll, active, activeSession?.token, tour]);

  return { data, error, reload };
}

// --- Server-synchronized clock ---
let offset = 0;

export function noteServerTime(serverNowSec?: number) {
  if (serverNowSec) offset = serverNowSec - Date.now() / 1000;
}

export function serverNow(): number {
  return Date.now() / 1000 + offset;
}

export function roundTime(event: EventClock | null | undefined, now: number): number {
  if (!event || event.status !== 'running' || event.started_at == null) return 0;
  const until = event.paused_at ?? now;
  const real = Math.max(0, until - event.started_at - (event.paused_total || 0));
  return Math.min(real * (event.scale || 1), event.round_seconds || 1800);
}

export function useHealth(interval = 4000): HealthStatus {
  const [health, setHealth] = useState<HealthStatus>({ ok: false, loading: true, waking: false });

  useEffect(() => {
    if (!interval) return;
    let dead = false;
    let id: number | undefined;
    const controller = new AbortController();

    const ping = async () => {
      try {
        const r = await fetch(apiUrl('/api/health'), { cache: 'no-store', signal: controller.signal });
        if (!r.ok) throw new Error(String(r.status));
        const j = await r.json();
        if (!dead) setHealth({ ...j, ok: true, loading: false, waking: false });
      } catch {
        if (!dead) setHealth((prev) => ({ ...prev, ok: false, loading: false, waking: true }));
      }
      if (!dead) id = window.setTimeout(() => void ping(), interval);
    };
    void ping();

    return () => {
      dead = true;
      controller.abort();
      window.clearTimeout(id);
    };
  }, [interval]);

  return health;
}

export function useNow(ms = 250): number {
  const [now, setNow] = useState(() => serverNow());
  useEffect(() => {
    const id = window.setInterval(() => setNow(serverNow()), ms);
    return () => window.clearInterval(id);
  }, [ms]);
  return now;
}

export function mmss(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}
