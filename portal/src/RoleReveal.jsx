import { Crew } from './crew.jsx'
import { Btn, Mono } from './ui.jsx'

const reduced = () => typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** The hero interaction: a big round button. Holding fills it from the bottom with red hazard tape, and it trembles near the end. */
export function HoldToReveal({ open, progress, handlers }) {
  const p = Math.max(0, Math.min(1, progress))
  const amp = !reduced() && p > 0.55 ? (p - 0.55) * 9 : 0
  const t = typeof performance !== 'undefined' ? performance.now() : 0
  const shake = amp ? `translate(${(Math.sin(t / 22) * amp).toFixed(1)}px, ${(Math.cos(t / 17) * amp).toFixed(1)}px)` : undefined
  return (
    <button type="button" {...handlers} disabled={!open} aria-label="Hold to reveal your role"
      className="relative grid h-[232px] w-[232px] select-none touch-none place-items-center overflow-hidden rounded-full border-[5px] border-outline"
      style={{ background: open ? '#6e1620' : '#1b2236', boxShadow: p > 0 ? '0 3px 0 #04050c, inset 0 0 0 4px rgba(255,255,255,.12)' : '0 9px 0 #04050c, inset 0 5px 0 rgba(255,255,255,.2), inset 0 -8px 0 rgba(0,0,0,.25)', transform: shake || (p > 0 ? 'translateY(6px)' : undefined), transition: p > 0 ? 'none' : 'transform .12s, box-shadow .12s' }}>
      <span className="hazard-red absolute inset-x-0 bottom-0" style={{ height: `${p * 100}%`, opacity: p > 0 ? 1 : 0 }} aria-hidden="true" />
      <span className="outlined relative text-[26px] leading-tight">{open ? (p > 0 ? 'Keep holding' : 'Hold to reveal') : 'Not open yet'}</span>
    </button>
  )
}

const ROLES = {
  impostor: { name: 'IMPOSTOR', ink: '#ff8a8a', line: 'Sabotage from the menu. Stay out of the clue.', hull: 'hull hull-alarm' },
  crewmate: { name: 'CREWMATE', ink: '#7dffa0', line: 'Fix the bugs. Read every diff the server sends you.', hull: 'hull', rim: '#4ae26e' },
  detective: { name: 'DETECTIVE', ink: '#cdbdff', line: 'You may ask the server one yes/no question a round. Share the answer, or lie.', hull: 'hull', rim: '#b9a3ff' },
}

/** The splash after the hold. The role fills the card; an Impostor sees exactly one ally. */
export function RoleCard({ info, onHide }) {
  const r = ROLES[info.role] || ROLES.crewmate
  const hot = info.role === 'impostor'
  return (
    <div className={`${r.hull} pop relative w-full overflow-hidden px-5 pb-5 pt-8 text-center`} style={r.rim ? { boxShadow: `0 6px 0 #04050c, inset 0 0 0 4px ${r.rim}` } : undefined}>
      {hot && <><div className="hazard-red absolute inset-x-0 top-0 h-3" /><div className="hazard-red absolute inset-x-0 bottom-0 h-3" /></>}
      <div className="text-xs font-extrabold uppercase tracking-[.25em] text-muted">You are</div>
      <div className="outlined mt-1 text-[46px] leading-none" style={{ color: r.ink }}>{r.name}</div>
      <p className="m-0 mt-3 text-sm font-bold text-[#e3e9fb]">{r.line}</p>
      {info.ally && (
        <div className="mt-4 flex items-center gap-3 rounded-[16px] border-[3px] border-outline bg-[#2a0b11] px-3 py-2.5 text-left" style={{ boxShadow: '0 3px 0 #04050c' }}>
          <Crew id={info.ally.id} size={52} />
          <div className="min-w-0">
            <div className="text-[10px] font-extrabold uppercase tracking-widest text-[#ff9a9a]">Your one ally</div>
            <div className="truncate font-display text-lg font-semibold"><Mono>{info.ally.id}</Mono> {info.ally.name}</div>
            <div className="text-xs font-bold text-muted">You do not know the third Impostor.</div>
          </div>
        </div>
      )}
      <Btn tone="ghost" onClick={onHide} className="mt-5 w-full">Hide now</Btn>
    </div>
  )
}
