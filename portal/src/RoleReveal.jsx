import { useSyncExternalStore } from 'react'
import { Crew } from './crew.jsx'

const motionQuery = typeof window !== 'undefined' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null
const subscribe = (cb) => { motionQuery?.addEventListener('change', cb); return () => motionQuery?.removeEventListener('change', cb) }
function useReducedMotion() {
  return useSyncExternalStore(subscribe, () => Boolean(motionQuery?.matches), () => false)
}

function Band({ tone = 'hazard', at = 'top' }) {
  const edge = at === 'top' ? 'top-0 border-b-[3px]' : 'bottom-0 border-t-[3px]'
  return <div aria-hidden="true" className={`${tone} absolute inset-x-0 h-3 border-outline ${edge}`} />
}

export function HoldToReveal({ open, progress, handlers }) {
  const still = useReducedMotion()
  const p = Math.max(0, Math.min(1, progress))
  const amp = still || p < 0.55 ? 0 : (p - 0.55) * 9
  const holding = p > 0
  const transform = [
    holding ? 'translateY(4px)' : '',
    amp ? `translate(${Math.sin(p * 90) * amp}px, ${Math.cos(p * 70) * amp * 0.5}px) rotate(${Math.sin(p * 60) * amp * 0.4}deg)` : '',
  ].join(' ') || undefined

  return (
    <section aria-labelledby="role-title" className="hull flex flex-col gap-6 overflow-hidden px-5 pb-6 pt-8">
      <Band />
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="role-title" className="m-0 font-display text-2xl font-semibold">Your role</h2>
        <span className="text-xs font-extrabold uppercase tracking-wider text-muted">Eyes only</span>
      </div>

      <button
        type="button"
        disabled={!open}
        aria-describedby="reveal-rules"
        onContextMenu={(e) => e.preventDefault()}
        {...handlers}
        style={{ transform, boxShadow: holding ? '0 2px 0 var(--color-outline)' : '0 6px 0 var(--color-outline)' }}
        className="relative mx-auto grid size-56 touch-none select-none place-items-center overflow-hidden rounded-full border-[4px] border-outline bg-hull2 text-ink [-webkit-touch-callout:none] [-webkit-user-select:none]"
      >
        <span aria-hidden="true" className="hazard absolute inset-x-0 bottom-0 border-t-[3px] border-outline" style={{ height: `${p * 100}%`, borderTopWidth: holding ? 3 : 0 }} />
        <span aria-hidden="true" className="absolute inset-3 rounded-full border-[3px] border-dashed border-rim/70" />
        <span className="relative flex flex-col items-center gap-1">
          <span className="outlined text-5xl leading-none">{open ? 'Hold' : 'Locked'}</span>
          <span className="outlined text-lg">{!open ? 'Not open yet' : holding ? 'Keep holding' : 'to reveal'}</span>
        </span>
      </button>

      <ul id="reveal-rules" className="m-0 flex list-none flex-col gap-2.5 p-0 text-sm leading-relaxed text-muted">
        {!open && <li className="font-display text-base font-medium text-amber">Waiting for the MC to open the reveal.</li>}
        <li>Hold for under a second. It hides itself after a few idle seconds, so nobody can read it over your shoulder.</li>
        <li><strong className="text-ink">Every reveal is written to the audit log.</strong> Never say your role aloud.</li>
      </ul>
    </section>
  )
}

const ROLES = {
  impostor: {
    word: 'Impostor', color: 'var(--color-coral)', className: 'hull hull-alarm', banded: true,
  },
  crewmate: {
    word: 'Crewmate', color: 'var(--color-mint)', className: 'hull',
    style: { background: 'var(--color-go)', boxShadow: '0 6px 0 var(--color-outline), inset 0 0 0 3px var(--color-mint)' },
  },
  detective: {
    word: 'Detective', color: 'var(--color-violet)', className: 'hull',
    style: { boxShadow: '0 6px 0 var(--color-outline), inset 0 0 0 3px var(--color-violet)' },
  },
}

export function RoleCard({ info, onHide }) {
  const r = ROLES[info.role] ?? ROLES.crewmate
  return (
    <section aria-labelledby="role-word" aria-live="polite" style={r.style}
      className={`${r.className} flip-in flex flex-col gap-5 overflow-hidden px-5 ${r.banded ? 'pb-9 pt-9' : 'pb-6 pt-7'}`}>
      {r.banded && <Band tone="hazard-red" />}
      {r.banded && <Band tone="hazard-red" at="bottom" />}

      <div className="flex flex-col gap-1">
        <p className="m-0 text-xs font-extrabold uppercase tracking-wider text-muted">You are</p>
        <h2 id="role-word" className="outlined pop m-0 text-[52px] uppercase leading-none" style={{ color: r.color }}>{r.word}</h2>
      </div>

      {info.role === 'impostor' && <Ally ally={info.ally} />}
      {info.role === 'crewmate' && (
        <p className="m-0 font-display text-lg font-medium leading-snug text-pretty">Fix the bugs. Read the clue. Vote the Impostors off the ship.</p>
      )}
      {info.role === 'detective' && (
        <p className="m-0 font-display text-lg font-medium leading-snug text-pretty">
          You may ask the server one yes/no question a round. Share the answer, or lie.
        </p>
      )}

      <button type="button" onClick={onHide} className="btn btn-ghost min-h-14! w-full text-lg!">Hide now</button>
      <p className="m-0 -mt-2 text-center text-xs text-muted">Hides itself after a few idle seconds.</p>
    </section>
  )
}

function Ally({ ally }) {
  if (!ally) return <p className="m-0 text-sm leading-relaxed text-muted">You do not know the other Impostors.</p>
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-4">
        <span className="bob shrink-0"><Crew id={ally.id} size={72} ring="#ff6262" title={`Team ${ally.id}`} /></span>
        <span className="flex flex-col gap-0.5">
          <span className="text-xs font-extrabold uppercase tracking-wider text-muted">Your one ally</span>
          <span className="font-display text-xl font-semibold leading-tight">{ally.name}</span>
          <span className="font-mono text-sm text-ink">{ally.id}</span>
        </span>
      </div>
      <p className="m-0 text-sm leading-relaxed text-muted">You do not know the third Impostor.</p>
    </div>
  )
}
