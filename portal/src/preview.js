import { useSyncExternalStore } from 'react'

// Preview mode: the real screens drawn from canned data, so a visitor can tour every screen in seconds, even when the live
// demo server is asleep or the real event has not started. Nothing here touches the server. The tour is offered only when
// the server says it is a demo (or the build sets VITE_PREVIEW, as the static Vercel mirror does).
const KEY = 'amongus.preview'
let current = null
try { current = JSON.parse(sessionStorage.getItem(KEY)) } catch { current = null }
const subs = new Set()

export const getPreview = () => current
export function setPreview(next) {
  current = next
  try { if (next) sessionStorage.setItem(KEY, JSON.stringify(next)); else sessionStorage.removeItem(KEY) } catch { /* private mode */ }
  subs.forEach((fn) => fn())
}
export function usePreview() { return useSyncExternalStore((fn) => { subs.add(fn); return () => subs.delete(fn) }, getPreview, getPreview) }
export const previewEnabled = !['', '0', 'false', 'off', 'no'].includes(String((import.meta.env && import.meta.env.VITE_PREVIEW) || '').toLowerCase())

/** The 13 screens of the tour: the route, the moment of the game it shows, and the role it is seen as. */
export const SCREENS = [
  { n: 1, title: 'Landing page', path: '/', phase: 'live' },
  { n: 2, title: 'Registration', path: '/register', phase: 'live' },
  { n: 3, title: 'Team login', path: '/login', phase: 'live' },
  { n: 4, title: 'Lobby / waiting room', path: '/lobby', phase: 'setup' },
  { n: 5, title: 'Role reveal: Crewmate', path: '/role', phase: 'live', role: 'crewmate', reveal: true },
  { n: 6, title: 'Role reveal: Impostor', path: '/role', phase: 'live', role: 'impostor', reveal: true },
  { n: 7, title: 'Mission console', path: '/mission', phase: 'live' },
  { n: 8, title: 'Sabotage panel (Impostor)', path: '/role', phase: 'live', role: 'impostor', reveal: true, panel: true },
  { n: 9, title: 'Clue reveal', path: '/clues', phase: 'discussion' },
  { n: 10, title: 'Voting screen', path: '/voting', phase: 'voting' },
  { n: 11, title: 'Elimination / round result', path: '/result', phase: 'resolution' },
  { n: 12, title: 'Leaderboard & podium', path: '/leaderboard', phase: 'finished' },
  { n: 13, title: 'Admin dashboard', path: '/admin', phase: 'live' },
]

/** The canned answer for a request made while the tour is on. Fixtures are registered by fixtures.js. */
const handlers = []
export function registerPreview(fn) { handlers.push(fn) }
export function previewResponse(path, method = 'GET', body) {
  for (const fn of handlers) {
    const out = fn(path.split('?')[0], method, body, current)
    if (out !== undefined) return out
  }
  if (method !== 'GET') return { ok: true, preview: true }
  throw Object.assign(new Error('This screen has no sample data in the tour.'), { status: 404 })
}
