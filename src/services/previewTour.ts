import { useSyncExternalStore } from 'react';
import { getTourData, tourResponse } from './previewFixtures';

export interface PreviewState {
  phase?: 'open' | 'closed' | 'live' | 'ended' | 'setup' | 'discussion' | 'voting' | 'resolution' | 'finished';
  role?: 'crewmate' | 'impostor' | 'detective';
  reveal?: boolean;
  panel?: boolean;
  tools?: boolean;
  vote?: 'cast' | 'ghost';
  result?: 'ejected' | 'no-eject' | 'pending';
  board?: 'revealed';
  ghost?: boolean;
  voted?: boolean;
  registered?: boolean;
  step?: number;
}

const KEY = 'amongus.preview';
export const previewEnabled = import.meta.env.VITE_PREVIEW === '1';

const subs = new Set<() => void>();
let cached: { raw: string | null; value: PreviewState | null } | undefined;

export function getPreview(): PreviewState | null {
  let raw: string | null = null;
  try {
    raw = sessionStorage.getItem(KEY);
  } catch {
    /* private mode */
  }
  if (!cached || cached.raw !== raw) {
    let value: PreviewState | null = null;
    try {
      value = raw ? (JSON.parse(raw) as PreviewState) : null;
    } catch {
      value = null;
    }
    cached = { raw, value };
  }
  return cached.value;
}

export function setPreview(value: PreviewState | null) {
  try {
    if (value) sessionStorage.setItem(KEY, JSON.stringify(value));
    else sessionStorage.removeItem(KEY);
  } catch {
    /* private mode */
  }
  subs.forEach((fn) => fn());
}

export function usePreview(): PreviewState | null {
  return useSyncExternalStore(
    (fn) => {
      subs.add(fn);
      return () => subs.delete(fn);
    },
    getPreview,
    () => null,
  );
}

export function previewResponse(path: string, method = 'GET', body?: unknown) {
  const preview = getPreview() || {};
  return tourResponse(preview, path, method, body, setPreview);
}

export { getTourData };
