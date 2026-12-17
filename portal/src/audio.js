// Sound, synthesized with the Web Audio API: no files to download, nothing to load from a venue LAN. Muted until a person
// unmutes it (seventy laptops in one room). The volume and the choice are remembered on that device.
import { useSyncExternalStore } from 'react'

const KEY = 'amongus.audio'
const saved = (() => { try { return JSON.parse(localStorage.getItem(KEY)) || {} } catch { return {} } })()
let state = { muted: saved.muted !== false, volume: typeof saved.volume === 'number' ? saved.volume : 0.55 }
const subs = new Set()
let ctx = null
let master = null
let hum = null

function emit() { try { localStorage.setItem(KEY, JSON.stringify(state)) } catch { /* private mode */ } subs.forEach((f) => f()) }

function ensure() {
  const AC = typeof window !== 'undefined' && (window.AudioContext || window.webkitAudioContext)
  if (!AC) return null
  if (!ctx) { ctx = new AC(); master = ctx.createGain(); master.connect(ctx.destination) }
  if (ctx.state === 'suspended') ctx.resume().catch(() => {})
  master.gain.value = state.muted ? 0 : state.volume * 0.6
  return ctx
}

function tone({ freq, to, type = 'sine', dur = 0.12, gain = 0.22, delay = 0 }) {
  if (state.muted) return  // no sound, and no AudioContext either: the browser only allows one after a click
  const c = ensure()
  if (!c) return
  const t0 = c.currentTime + delay
  const osc = c.createOscillator()
  const g = c.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(freq, t0)
  if (to) osc.frequency.exponentialRampToValueAtTime(to, t0 + dur)
  g.gain.setValueAtTime(0.0001, t0)
  g.gain.exponentialRampToValueAtTime(gain, t0 + 0.01)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  osc.connect(g).connect(master)
  osc.start(t0)
  osc.stop(t0 + dur + 0.05)
}

function noise({ dur = 0.4, gain = 0.2, from = 4000, to = 300, delay = 0 }) {
  if (state.muted) return
  const c = ensure()
  if (!c) return
  const t0 = c.currentTime + delay
  const buffer = c.createBuffer(1, Math.floor(c.sampleRate * dur), c.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1
  const src = c.createBufferSource()
  src.buffer = buffer
  const filter = c.createBiquadFilter()
  filter.type = 'bandpass'
  filter.frequency.setValueAtTime(from, t0)
  filter.frequency.exponentialRampToValueAtTime(to, t0 + dur)
  const g = c.createGain()
  g.gain.setValueAtTime(gain, t0)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  src.connect(filter).connect(g).connect(master)
  src.start(t0)
}

const SOUNDS = {
  blip: () => tone({ freq: 760, to: 1020, dur: 0.07, gain: 0.16 }),
  ok: () => { tone({ freq: 660, dur: 0.1 }); tone({ freq: 990, dur: 0.18, delay: 0.09 }) },
  err: () => tone({ freq: 190, to: 120, type: 'square', dur: 0.2, gain: 0.14 }),
  vote: () => { tone({ freq: 520, to: 300, type: 'triangle', dur: 0.12 }); tone({ freq: 880, dur: 0.1, delay: 0.1 }) },
  hush: () => noise({ dur: 1.1, gain: 0.22, from: 2400, to: 500 }),
  reveal: () => { tone({ freq: 90, to: 38, type: 'sine', dur: 0.7, gain: 0.4 }); noise({ dur: 0.5, gain: 0.25, from: 5000, to: 400 }); tone({ freq: 880, dur: 0.5, delay: 0.25, gain: 0.12 }) },
  alarm: () => { for (let i = 0; i < 4; i += 1) tone({ freq: i % 2 ? 420 : 640, type: 'sawtooth', dur: 0.22, gain: 0.12, delay: i * 0.24 }) },
  eject: () => { tone({ freq: 1000, to: 90, type: 'sawtooth', dur: 1, gain: 0.14 }); noise({ dur: 0.9, gain: 0.12, from: 3000, to: 200 }) },
  win: () => [523, 659, 784, 1047, 1319].forEach((f, i) => tone({ freq: f, type: 'triangle', dur: 0.28, gain: 0.18, delay: i * 0.11 })),
}

function startHum() {
  if (state.muted || hum) return
  const c = ensure()
  if (!c) return
  const g = c.createGain()
  g.gain.value = 0.035
  const filter = c.createBiquadFilter()
  filter.type = 'lowpass'
  filter.frequency.value = 220
  const a = c.createOscillator(); a.type = 'sawtooth'; a.frequency.value = 55
  const b = c.createOscillator(); b.type = 'sawtooth'; b.frequency.value = 55.7
  a.connect(filter); b.connect(filter); filter.connect(g).connect(master)
  a.start(); b.start()
  hum = { stop: () => { try { a.stop(); b.stop() } catch { /* already stopped */ } hum = null } }
}

export const audio = {
  get state() { return state },
  subscribe(fn) { subs.add(fn); return () => subs.delete(fn) },
  play(name) { SOUNDS[name]?.() },
  setMuted(muted) {
    state = { ...state, muted }
    if (muted) hum?.stop(); else { ensure(); startHum(); SOUNDS.ok() }
    if (master) master.gain.value = muted ? 0 : state.volume * 0.6
    emit()
  },
  setVolume(volume) {
    state = { ...state, volume, muted: volume === 0 }
    if (state.muted) hum?.stop(); else { ensure(); startHum() }
    if (master) master.gain.value = state.muted ? 0 : volume * 0.6
    emit()
  },
}

export function useAudio() { return useSyncExternalStore(audio.subscribe, () => state, () => state) }
