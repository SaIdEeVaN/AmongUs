import { useCallback, useEffect, useRef, useState } from 'react'

const KEYS = { team: 'amongus.team', staff: 'amongus.staff' }

export const session = {
  get(kind) { try { return JSON.parse(localStorage.getItem(KEYS[kind])) } catch { return null } },
  set(kind, value) { localStorage.setItem(KEYS[kind], JSON.stringify(value)) },
  clear(kind) { localStorage.removeItem(KEYS[kind]) },
}

export async function api(path, { method = 'GET', body, kind = 'team' } = {}) {
  const who = session.get(kind)
  const response = await fetch(path, {
    method,
    headers: { ...(who?.token ? { Authorization: 'Bearer ' + who.token } : {}), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  const isJson = (response.headers.get('content-type') || '').includes('json')
  const data = isJson ? await response.json() : await response.text()
  if (!response.ok) {
    if (response.status === 401 && who) { session.clear(kind); window.location.reload() }
    const error = new Error((data && data.error) || 'Request failed')
    error.status = response.status
    throw error
  }
  return data
}

/** Download links need the token in the query string because a browser link cannot send headers. */
export function authedUrl(path, kind = 'staff') {
  const who = session.get(kind)
  return path + (path.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(who?.token || '')
}

// --- one shared WebSocket: the server only nudges ("version N is ready"); clients refetch.
const listeners = new Set()
let socket = null
let socketToken = ''
let retry = null

// The game server serves this UI itself, so the socket normally lives on the page's own host. When the UI is
// hosted apart from the server (the Vercel setup in the README), the build sets VITE_WS_ORIGIN, for example
// wss://amongus-live-demo.onrender.com, and the browser connects straight there. Without a socket the UI still
// works: useLive polls.
const WS_ORIGIN = (import.meta.env && import.meta.env.VITE_WS_ORIGIN) || ''

function connect() {
  if (socket && socket.readyState <= 1) return
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const base = WS_ORIGIN || `${proto}//${window.location.host}`
  try { socket = new WebSocket(`${base}/ws?token=${encodeURIComponent(socketToken)}`) } catch { return }
  socket.onmessage = (event) => { try { const message = JSON.parse(event.data); listeners.forEach((fn) => fn(message)) } catch { /* ignore */ } }
  socket.onclose = () => { clearTimeout(retry); retry = setTimeout(connect, 1500) }
}

export function onLive(token, fn) {
  socketToken = token || ''
  listeners.add(fn)
  connect()
  return () => listeners.delete(fn)
}

/** Fetch a path, refetch when the server nudges, and poll as a fallback if the socket is down. */
export function useLive(path, { kind = 'team', interval = 4000, enabled = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const timer = useRef(null)
  const load = useCallback(async () => {
    if (!enabled) return
    try { const next = await api(path, { kind }); setData(next); setError(null); return next } catch (e) { setError(e) }
  }, [path, kind, enabled])
  useEffect(() => {
    if (!enabled) return undefined
    load()
    const token = session.get(kind)?.token || ''
    const off = onLive(token, (message) => {
      if (message.t === 'v') { clearTimeout(timer.current); timer.current = setTimeout(load, 120 + Math.random() * 500) }  // jitter: every portal gets the same nudge at once
    })
    const poll = setInterval(load, interval)
    return () => { off(); clearInterval(poll); clearTimeout(timer.current) }
  }, [load, kind, interval, enabled])
  return { data, error, reload: load }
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

export function useNow(ms = 250) {
  const [now, setNow] = useState(serverNow())
  useEffect(() => { const id = setInterval(() => setNow(serverNow()), ms); return () => clearInterval(id) }, [ms])
  return now
}

export function mmss(seconds) {
  const s = Math.max(0, Math.floor(seconds))
  return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')
}
