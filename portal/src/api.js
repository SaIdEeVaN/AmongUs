import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { getPreview, previewResponse, usePreview } from './preview.js'

const KEYS = { team: 'amongus.team', staff: 'amongus.staff' }
const sessionSubs = new Set()
const cache = {}

function snapshot(kind) {
  let raw = null
  try { raw = localStorage.getItem(KEYS[kind]) } catch { /* private mode */ }
  if (!cache[kind] || cache[kind].raw !== raw) {
    let value = null
    try { value = raw ? JSON.parse(raw) : null } catch { value = null }
    cache[kind] = { raw, value }
  }
  return cache[kind].value
}

export const session = {
  get(kind) { return snapshot(kind) },
  set(kind, value) { localStorage.setItem(KEYS[kind], JSON.stringify(value)); delete ended[kind]; sessionSubs.forEach((fn) => fn()) },
  clear(kind) { localStorage.removeItem(KEYS[kind]); sessionSubs.forEach((fn) => fn()) },
}

// Where a person was when the server ended their session, so the sign-in page can say so and take them back.
const ended = {}
export const sessionEnded = (kind) => ended[kind]

/** The signed-in team (or staff) session, live: signing in or out anywhere re-renders everything that reads it. */
export function useSession(kind = 'team') {
  useEffect(() => {
    // Discard private views on account changes in another tab, without disturbing other consoles.
    function changed(event) {
      if (event.storageArea === localStorage && (event.key === null || event.key === KEYS[kind])) window.location.reload()
    }
    window.addEventListener('storage', changed)
    return () => window.removeEventListener('storage', changed)
  }, [kind])
  return useSyncExternalStore((fn) => { sessionSubs.add(fn); return () => sessionSubs.delete(fn) }, () => snapshot(kind), () => null)
}

export async function api(path, { method = 'GET', body, kind = 'team', fileType, signal } = {}) {
  if (getPreview() && kind === 'team') return previewResponse(path, method, body)  // the screen tour never reaches the server
  const who = KEYS[kind] ? session.get(kind) : null
  const response = await fetch(path, {
    method, signal,
    headers: { ...(who?.token ? { Authorization: 'Bearer ' + who.token } : {}), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (response.ok && fileType) {
    if (response.headers.get('content-type')?.split(';')[0] !== fileType) throw new Error('Unexpected file type. Try again.')
    return response.blob()
  }
  const isJson = (response.headers.get('content-type') || '').includes('json')
  const data = isJson ? await response.json() : await response.text()
  if (!response.ok) {
    if (response.status === 401 && who && session.get(kind)?.token === who.token) {
      if (path !== '/api/logout') ended[kind] = window.location.pathname
      session.clear(kind)
    }
    const error = new Error((data && data.error) || 'Request failed')
    error.status = response.status
    const retry = Number(response.headers.get('retry-after'))
    error.data = retry > 0 ? { retry_in: retry, ...data } : data
    throw error
  }
  return data
}

/** Revoke just this device's session. Always clear the local copy, including on a disconnected LAN. */
export async function signOut(kind) {
  const token = session.get(kind)?.token
  if (!token || (kind === 'team' && getPreview())) return
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 5000)
  let unconfirmed = false
  try {
    await api('/api/logout', { method: 'POST', kind, signal: controller.signal })
  } catch (e) {
    unconfirmed = e.status !== 401  // an expired token is already invalid
  } finally {
    clearTimeout(timeout)
    if (session.get(kind)?.token === token) session.clear(kind)
  }
  if (unconfirmed) window.alert('Signed out on this device. The server could not confirm sign-out, so the session may still be active.')
}

// --- one shared WebSocket: the server only nudges ("version N is ready"); clients refetch.
const listeners = new Set()
let socket = null
let retry = null

// The game server serves this UI itself, so the socket normally lives on the page's own host. When the UI is
// hosted apart from the server (the Vercel setup in the README), the build sets VITE_WS_ORIGIN, for example
// wss://amongus-live-demo.onrender.com, and the browser connects straight there. Without a socket the UI still
// works: useLive polls.
const WS_ORIGIN = (import.meta.env && import.meta.env.VITE_WS_ORIGIN) || ''

let attempts = 0
let idle = null

function reconnect() {
  if (!listeners.size) return
  clearTimeout(retry)
  // Stagger reconnection after a venue-wide interruption. HTTP polling continues.
  const delay = Math.min(15000, 1000 * 2 ** Math.min(attempts++, 4))
  retry = setTimeout(connect, delay * (0.75 + Math.random() * 0.5))
}

function connect() {
  if (!listeners.size || (socket && socket.readyState <= 1)) return
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const base = WS_ORIGIN || `${proto}//${window.location.host}`
  let current
  try { current = new WebSocket(`${base}/ws`) } catch { reconnect(); return }
  socket = current
  current.onopen = () => {
    if (socket !== current) return
    if (attempts) listeners.forEach((fn) => fn())  // catch up on missed changes
    attempts = 0
  }
  current.onmessage = (event) => {
    if (socket !== current) return
    let message
    try { message = JSON.parse(event.data) } catch { return }
    if (message?.t === 'v') listeners.forEach((fn) => fn())
  }
  current.onclose = () => {
    if (socket !== current) return
    socket = null
    reconnect()
  }
}

function onLive(fn) {
  clearTimeout(idle)
  listeners.add(fn)
  connect()
  return () => {
    listeners.delete(fn)
    if (listeners.size) return
    // React and route changes can replace a screen in the same turn.
    idle = setTimeout(() => {
      clearTimeout(retry)
      attempts = 0
      const old = socket
      socket = null
      old?.close()
    }, 250)
  }
}

/** One in-flight read per view. Coalesce changes during a slow read into a single follow-up. */
export function useLive(path, { kind = 'team', interval = 4000, safetyPoll = 15000, enabled = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const refresh = useRef(null)
  const reload = useCallback(() => refresh.current?.(), [])
  const preview = usePreview()
  const tour = kind === 'team' ? preview : null
  useEffect(() => {
    setData(null)
    setError(null)
    if (!enabled) return
    let request, deferred = false, disposed = false, timer
    let last = Date.now()
    async function load() {
      if (disposed) return
      if (request) { deferred = true; return }
      clearTimeout(timer)
      request = new AbortController()
      const deadline = setTimeout(() => request.abort(), 12000)
      try {
        const next = await api(path, { kind, signal: request.signal })
        if (disposed) return
        setData(next)
        setError(null)
        return next
      } catch (e) {
        if (!disposed) setError(request.signal.aborted ? new Error('The server took too long to respond.') : e)
      } finally {
        clearTimeout(deadline)
        last = Date.now()
        request = null
        if (deferred && !disposed) { deferred = false; load() }
      }
    }
    function nudge() {
      clearTimeout(timer)
      timer = setTimeout(load, 120 + Math.random() * 500)
    }
    refresh.current = load
    load()
    const off = tour ? null : onLive(nudge)
    const poll = setInterval(() => {
      if (request || (!tour && socket?.readyState === 1 && Date.now() - last < safetyPoll)) return
      load()
    }, tour ? 1000 : interval)
    window.addEventListener('online', nudge)
    return () => {
      disposed = true
      refresh.current = null
      request?.abort()
      off?.()
      clearInterval(poll)
      clearTimeout(timer)
      window.removeEventListener('online', nudge)
    }
  }, [path, kind, interval, safetyPoll, enabled, tour])
  return { data, error, reload }
}

// --- the round clock, from absolute timestamps and the measured offset to the server clock
let offset = 0
export function noteServerTime(serverNow) { if (serverNow) offset = serverNow - Date.now() / 1000 }
export function serverNow() { return Date.now() / 1000 + offset }

export function roundTime(event, now) {
  if (!event || event.status !== 'running' || event.started_at == null) return 0
  const until = event.paused_at ?? now
  const real = Math.max(0, until - event.started_at - (event.paused_total || 0))
  return Math.min(real * (event.scale || 1), event.round_seconds || 1800)
}

/** The server's health, polled. `waking` is true while a sleeping free-tier host is starting up (the first requests fail). */
export function useHealth(interval = 4000) {
  const [health, setHealth] = useState({ ok: false, loading: true, waking: false })
  useEffect(() => {
    if (!interval) return
    let dead = false, id
    const controller = new AbortController()
    const ping = async () => {
      try {
        const r = await fetch('/api/health', { cache: 'no-store', signal: controller.signal })
        if (!r.ok) throw new Error(String(r.status))
        const j = await r.json()
        if (!dead) setHealth({ ...j, ok: true, loading: false, waking: false })
      } catch { if (!dead) setHealth((prev) => ({ ...prev, ok: false, loading: false, waking: true })) }
      if (!dead) id = setTimeout(ping, interval)
    }
    ping()
    return () => { dead = true; controller.abort(); clearTimeout(id) }
  }, [interval])
  return health
}

export function useNow(ms = 250) {
  const [now, setNow] = useState(serverNow())
  useEffect(() => { const id = setInterval(() => setNow(serverNow()), ms); return () => clearInterval(id) }, [ms])
  return now
}

export function mmss(seconds) {
  const s = Math.max(0, Math.floor(seconds))
  return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')
}
