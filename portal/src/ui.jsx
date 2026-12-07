import { useEffect, useRef, useState } from 'react'

export function Badge({ size = 44 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="Orbit crew badge">
      <circle cx="20" cy="20" r="17" fill="#17223D" stroke="#38D4F2" strokeWidth="2" />
      <rect x="9" y="14" width="22" height="12" rx="6" fill="#38D4F2" />
      <rect x="12" y="16.5" width="8" height="3" rx="1.5" fill="#0A0F1E" opacity=".35" />
    </svg>
  )
}

export function Card({ title, aside, children, tone = 'panel', className = '', ...rest }) {
  const tones = { panel: 'bg-panel border-line', cyan: 'bg-panel border-cyan', alarm: 'bg-alarm border-coral', gold: 'bg-gold border-amber' }
  return (
    <section className={`rounded-2xl border p-5 sm:p-6 flex flex-col gap-3 ${tones[tone]} ${className}`} {...rest}>
      {(title || aside) && (
        <div className="flex items-center justify-between gap-3 flex-wrap">
          {title && <h2 className="font-display font-bold text-lg m-0">{title}</h2>}
          {aside}
        </div>
      )}
      {children}
    </section>
  )
}

export function Chip({ children, tone = 'plain', className = '' }) {
  const tones = {
    plain: 'bg-panel border-line text-ink', mint: 'bg-go text-mint border-transparent', amber: 'bg-gold text-amber border-transparent',
    coral: 'bg-alarm text-coral border-transparent', cyan: 'bg-panel2 text-cyan border-line', violet: 'bg-panel2 text-violet border-line', muted: 'bg-panel2 text-muted border-line',
  }
  return <span className={`inline-flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs font-semibold ${tones[tone]} ${className}`}>{children}</span>
}

export function Btn({ children, tone = 'primary', className = '', ...rest }) {
  const tones = {
    primary: 'bg-cyan text-[#06222B] border-transparent hover:brightness-110', danger: 'bg-coral text-[#2A060C] border-transparent hover:brightness-110',
    ghost: 'bg-panel2 text-ink border-line hover:border-cyan', outline: 'bg-transparent text-ink border-line hover:border-cyan', outlineDanger: 'bg-transparent text-coral border-coral hover:bg-alarm',
  }
  return <button className={`min-h-11 rounded-xl border px-4 text-sm font-bold transition ${tones[tone]} ${className}`} {...rest}>{children}</button>
}

export function Mono({ children, className = '', style }) {
  return <span className={`font-mono ${className}`} style={style}>{children}</span>
}

export function Field({ label, children }) {
  return (
    <label className="flex flex-col gap-1.5 text-xs font-semibold text-muted">
      {label}
      {children}
    </label>
  )
}

export const inputClass = 'min-h-11 rounded-xl border border-line bg-panel2 px-3 text-sm text-ink placeholder:text-muted/70'

export function Tabs({ tabs, value, onChange }) {
  return (
    <nav className="flex gap-2 overflow-x-auto pb-1" aria-label="Sections">
      {tabs.map(([id, label]) => (
        <button key={id} onClick={() => onChange(id)} aria-current={value === id ? 'page' : undefined}
          className={`min-h-11 whitespace-nowrap rounded-xl border px-4 text-sm font-semibold ${value === id ? 'border-cyan bg-panel2 text-cyan' : 'border-line bg-panel text-muted hover:text-ink'}`}>
          {label}
        </button>
      ))}
    </nav>
  )
}

export function Ring({ value, size = 200, stroke = 12, color = '#38D4F2', children }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={`${Math.round(value * 100)} percent`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#26345A" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - Math.max(0, Math.min(1, value)))} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">{children}</div>
    </div>
  )
}

/** Timeline of the 30-minute script with the drop windows, hard stop and vote marked. */
export function Timeline({ rt, total = 1800, windows = [240, 540, 840], stop = 1320, discussion = 1500, voting = 1650 }) {
  const pct = (s) => `${(s / total) * 100}%`
  const marks = [[0, '00'], ...windows.map((w) => [w, String(w / 60).padStart(2, '0')]), [stop, '22 stop'], [discussion, '25'], [voting, '27:30']]
  return (
    <div>
      <div className="relative h-3.5 overflow-hidden rounded-full bg-line" role="img" aria-label="Round timeline">
        <div className="h-full rounded-full bg-cyan" style={{ width: pct(rt) }} />
      </div>
      <div className="relative h-8 font-mono text-xs text-muted">
        {marks.map(([s, label]) => (
          <span key={label} className={`absolute top-2 ${s === stop ? 'text-amber' : ''}`} style={{ left: pct(s), transform: s === 0 ? 'none' : 'translateX(-50%)' }}>{label}</span>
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
    <div role="status" className={`fixed bottom-5 left-1/2 z-50 -translate-x-1/2 rounded-xl border px-5 py-3 text-sm font-semibold shadow-xl ${toast.tone === 'err' ? 'border-coral bg-alarm text-coral' : 'border-cyan bg-panel2 text-ink'}`}>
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
      <div className="flex items-center gap-4"><Badge size={56} /><div><h1 className="m-0 font-display text-2xl font-bold">{title}</h1><p className="m-0 text-sm text-muted">{subtitle}</p></div></div>
      <form className="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-6" onSubmit={async (e) => { e.preventDefault(); setBusy(true); await onSubmit(values); setBusy(false) }}>
        {fields.map(([name, label, type, hint]) => (
          <Field key={name} label={label}>
            <input className={inputClass} type={type || 'text'} autoComplete="off" inputMode={hint} value={values[name] || ''} onChange={(e) => setValues({ ...values, [name]: e.target.value })} required />
          </Field>
        ))}
        {error && <div role="alert" className="rounded-lg border border-coral bg-alarm px-3 py-2 text-sm text-coral">{error}</div>}
        <Btn type="submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</Btn>
      </form>
      {demo && hint && <p className="m-0 rounded-xl border border-line bg-panel px-4 py-3 text-sm text-muted">Demo server: {hint}</p>}
    </main>
  )
}
