import { useEffect, useRef, useState } from 'react'
import { Alarm, Crew } from './crew.jsx'

export function Badge({ size = 44 }) {
  return <Alarm size={size} />
}

export function Card({ title, aside, children, tone = 'panel', className = '', ...rest }) {
  const tones = { panel: 'hull', cyan: 'hull hull-cyan', alarm: 'hull hull-alarm', gold: 'hull hull-gold' }
  return (
    <section className={`${tones[tone]} p-5 sm:p-6 flex flex-col gap-3 ${className}`} {...rest}>
      {(title || aside) && (
        <div className="flex items-center justify-between gap-3 flex-wrap">
          {title && <h2 className="font-display font-semibold text-xl m-0 tracking-wide">{title}</h2>}
          {aside}
        </div>
      )}
      {children}
    </section>
  )
}

export function Chip({ children, tone = 'plain', className = '' }) {
  const tones = {
    plain: 'bg-hull2 text-ink', mint: 'bg-[#1c5a33] text-[#9dffb7]', amber: 'bg-[#5a4a12] text-[#ffe074]', coral: 'bg-[#6a1620] text-[#ffa3a3]',
    cyan: 'bg-[#1d4f66] text-[#c2f3ff]', violet: 'bg-[#3d2a78] text-[#dccfff]', muted: 'bg-[#2a3350] text-muted',
  }
  return <span className={`chip ${tones[tone]} ${className}`}>{children}</span>
}

export function Btn({ children, tone = 'primary', className = '', ...rest }) {
  const tones = { primary: 'btn-primary', danger: 'btn-danger', ghost: 'btn-ghost', outline: 'btn-outline', outlineDanger: 'btn-outline-danger', yellow: 'btn-yellow' }
  return <button className={`btn ${tones[tone]} ${className}`} {...rest}>{children}</button>
}

export function Mono({ children, className = '', style }) {
  return <span className={`font-mono ${className}`} style={style}>{children}</span>
}

export function Field({ label, children }) {
  return (
    <label className="flex flex-col gap-1.5 text-xs font-extrabold uppercase tracking-wider text-muted">
      {label}
      {children}
    </label>
  )
}

export const inputClass = 'field'

export function Tabs({ tabs, value, onChange }) {
  return (
    <nav className="flex gap-3 overflow-x-auto px-1 pb-2 pt-1" aria-label="Sections">
      {tabs.map(([id, label]) => (
        <button key={id} onClick={() => onChange(id)} aria-current={value === id ? 'page' : undefined}
          className={`btn whitespace-nowrap ${value === id ? 'btn-primary' : 'btn-ghost'}`}>
          {label}
        </button>
      ))}
    </nav>
  )
}

export function Ring({ value, size = 200, stroke = 14, color = '#4ae26e', children }) {
  const r = (size - stroke) / 2 - 3
  const c = 2 * Math.PI * r
  const frac = Math.max(0, Math.min(1, value))
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={`${Math.round(frac * 100)} percent`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="#0d1224" stroke="#04050c" strokeWidth={stroke + 8} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1b2442" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - frac)} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(255,255,255,.22)" strokeWidth="3" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - frac)} transform={`rotate(-90 ${size / 2} ${size / 2}) translate(0 -4)`} opacity="0" />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">{children}</div>
    </div>
  )
}

/** Timeline of the 30-minute script with the drop windows, hard stop and vote marked, drawn as a task bar. */
export function Timeline({ rt, total = 1800, windows = [240, 540, 840], stop = 1320, discussion = 1500, voting = 1650 }) {
  const pct = (s) => `${(s / total) * 100}%`
  const marks = [[0, '00'], ...windows.map((w) => [w, String(w / 60).padStart(2, '0')]), [stop, '22'], [discussion, '25'], [voting, '27:30']]
  return (
    <div>
      <div className="taskbar relative" role="img" aria-label="Round timeline">
        <i style={{ width: pct(rt) }} />
        {marks.slice(1).map(([s, label]) => <b key={label} className="absolute inset-y-0 w-[3px] bg-outline" style={{ left: pct(s) }} />)}
      </div>
      <div className="relative h-8 font-mono text-[11px] font-bold text-muted sm:text-xs">
        {marks.map(([s, label]) => (
          <span key={label} className={`absolute top-2 ${s === stop ? 'text-amber' : ''} ${s === discussion ? 'hidden sm:inline' : ''}`} title={s === stop ? 'Hard stop' : undefined} style={{ left: pct(s), transform: s === 0 ? 'none' : 'translateX(-50%)' }}>{label}{s === stop && <span className="hidden sm:inline"> stop</span>}</span>
        ))}
      </div>
    </div>
  )
}

/** Press and hold for `ms`, then fire. Used for role reveal so nobody reveals by accident. */
export function useHold(ms, onDone) {
  const [progress, setProgress] = useState(0)
  const start = useRef(0)
  const frame = useRef(0)
  const done = useRef(false)
  const tick = () => {
    const p = (performance.now() - start.current) / ms
    if (p >= 1) { setProgress(1); if (!done.current) { done.current = true; onDone() } return }
    setProgress(p)
    frame.current = requestAnimationFrame(tick)
  }
  const down = () => { done.current = false; start.current = performance.now(); frame.current = requestAnimationFrame(tick) }
  const up = () => { cancelAnimationFrame(frame.current); setProgress(0) }
  useEffect(() => () => cancelAnimationFrame(frame.current), [])
  return { progress, handlers: { onPointerDown: down, onPointerUp: up, onPointerLeave: up, onPointerCancel: up, onKeyDown: (e) => { if (e.key === ' ' || e.key === 'Enter') down() }, onKeyUp: (e) => { if (e.key === ' ' || e.key === 'Enter') up() } } }
}

export function useToast() {
  const [toast, setToast] = useState(null)
  const show = (message, tone = 'ok') => { setToast({ message, tone }); setTimeout(() => setToast(null), 3500) }
  const view = toast && (
    <div role="status" className={`pop fixed bottom-5 left-1/2 z-50 -translate-x-1/2 ${toast.tone === 'err' ? 'hull hull-alarm text-[#ffb0b0]' : 'hull hull-cyan text-ink'} px-6 py-3 text-sm font-extrabold`}>
      {toast.message}
    </div>
  )
  return [show, view]
}

export function Login({ title, subtitle, fields, onSubmit, error, hint }) {
  const [values, setValues] = useState({})
  const [busy, setBusy] = useState(false)
  const [demo, setDemo] = useState(false)
  useEffect(() => { fetch('/api/health').then((r) => r.json()).then((h) => setDemo(!!h.demo)).catch(() => {}) }, [])
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-6 p-6">
      <div className="flex justify-center gap-1" aria-hidden="true">
        {['T01', 'T04', 'T09', 'T06', 'T11'].map((id, i) => <span key={id} className="bob" style={{ animationDelay: `${i * 0.25}s` }}><Crew id={id} size={i === 2 ? 72 : 56} /></span>)}
      </div>
      <div className="flex items-center gap-4"><Badge size={56} /><div><h1 className="outlined m-0 text-3xl">{title}</h1><p className="m-0 text-sm font-bold text-muted">{subtitle}</p></div></div>
      <form className="hull flex flex-col gap-4 p-6" onSubmit={async (e) => { e.preventDefault(); setBusy(true); await onSubmit(values); setBusy(false) }}>
        {fields.map(([name, label, type, hint]) => (
          <Field key={name} label={label}>
            <input className={inputClass} type={type || 'text'} autoComplete="off" inputMode={hint} value={values[name] || ''} onChange={(e) => setValues({ ...values, [name]: e.target.value })} required />
          </Field>
        ))}
        {error && <div role="alert" className="rounded-xl border-[3px] border-outline bg-[#6a1620] px-3 py-2 text-sm font-bold text-[#ffb0b0]">{error}</div>}
        <Btn type="submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</Btn>
      </form>
      {demo && hint && <p className="hull m-0 px-4 py-3 text-sm text-muted">Demo server: {hint}</p>}
    </main>
  )
}
