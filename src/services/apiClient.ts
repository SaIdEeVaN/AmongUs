import { RUNTIME_CONFIG } from '@/config/runtimeMode';

export interface ApiEnvelope<T> {
  success: boolean;
  data?: T;
  error?: {
    code: string;
    message: string;
    details?: Record<string, string[]>;
  };
}

export interface HealthResponse {
  success: boolean;
  service: string;
  phase: string;
  environment: string;
  timestamp: string;
  uptimeSeconds: number;
  database: {
    status: 'connected' | 'disconnected';
    latencyMs?: number;
    note?: string;
  };
}

function getProdToken(): string | null {
  try {
    return localStorage.getItem(RUNTIME_CONFIG.prodTokenKey);
  } catch {
    return null;
  }
}

export function setProdToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(RUNTIME_CONFIG.prodTokenKey, token);
    } else {
      localStorage.removeItem(RUNTIME_CONFIG.prodTokenKey);
    }
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!RUNTIME_CONFIG.apiBaseUrl) {
    throw new Error('Organizer sign-in is closed: this build has no API address (VITE_API_BASE_URL).');
  }
  const token = getProdToken();
  const headers = new Headers(init.headers);
  headers.set('Content-Type', 'application/json');
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let res: Response;
  let payload: ApiEnvelope<T> & Record<string, unknown>;
  try {
    res = await fetch(`${RUNTIME_CONFIG.apiBaseUrl}${path}`, { ...init, headers });
    payload = await res.json();
  } catch {
    throw new Error('The API did not answer. Check that it is running, then try again.');
  }
  if (!res.ok || payload.success === false) {
    throw new Error(payload.error?.message || `API request failed (${res.status})`);
  }

  return (payload.data !== undefined ? payload.data : payload) as T;
}

export const apiClient = {
  checkHealth: () => request<HealthResponse>('/health', { method: 'GET' }),

  registerTeam: (body: {
    teamName: string;
    college: string;
    contactPhone: string;
    preferredZone?: 'A' | 'B' | 'C' | 'D' | 'E';
    participant1: { fullName: string; email: string };
    participant2: { fullName: string; email: string };
  }) =>
    request<{
      teamId: string;
      teamCode: string;
      teamName: string;
      zoneCode: string;
      accessCode: string;
    }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  loginParticipant: (teamCode: string, accessCode: string) =>
    request<{
      token: string;
      accountRole: string;
      teamCode: string;
      teamName: string;
      zoneCode: string;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ teamCode, accessCode }),
    }),

  loginStaff: (email: string, password: string) =>
    request<{
      token: string;
      accountRole: string;
      assignedZone: string | null;
    }>('/auth/staff/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  getMe: () => request<Record<string, unknown>>('/auth/me', { method: 'GET' }),

  getActiveEvent: () => request<Record<string, unknown> | null>('/events/active', { method: 'GET' }),

  getZoneState: (zoneCode: 'A' | 'B' | 'C' | 'D' | 'E') =>
    request<Record<string, unknown>>(`/zones/${zoneCode}`, { method: 'GET' }),

  getAdminOverview: () => request<Record<string, unknown>>('/admin/overview', { method: 'GET' }),
};
