// Team avatars. Every team gets one of twelve suit colours (the usual crew palette) and a helmet-and-shoulders badge
// with a visor and a little antenna. The artwork is original: this is NOT the game's character sprite, logo or fonts,
// which belong to their publisher. To use licensed artwork instead, replace the body of <Crew> and keep its props.

export const CREW_COLORS = [
  { name: 'red', base: '#c51111', shade: '#7a0838', light: '#ff6b6b' },
  { name: 'blue', base: '#132ed1', shade: '#09158e', light: '#5c78ff' },
  { name: 'green', base: '#117f2d', shade: '#0a4d2e', light: '#3fd16b' },
  { name: 'pink', base: '#ed54ba', shade: '#ab2bad', light: '#ff9be0' },
  { name: 'orange', base: '#ef7d0d', shade: '#b33e15', light: '#ffb25c' },
  { name: 'yellow', base: '#f5f557', shade: '#c38823', light: '#ffffb0' },
  { name: 'black', base: '#3f474e', shade: '#1e1f26', light: '#7b8691' },
  { name: 'white', base: '#d6e0f0', shade: '#8394bf', light: '#ffffff' },
  { name: 'purple', base: '#6b2fbb', shade: '#3b177c', light: '#a46cf0' },
  { name: 'brown', base: '#71491e', shade: '#5e2615', light: '#b07a3e' },
  { name: 'cyan', base: '#38fedc', shade: '#24a8be', light: '#b6fff0' },
  { name: 'lime', base: '#50ef39', shade: '#15a742', light: '#b3ff9f' },
]

/** The suit colour of a team, from its code: T01 red, T02 blue ... T13 red again, so neighbours always differ. */
export function crewColor(teamId) {
  const n = parseInt(String(teamId || '').replace(/\D/g, ''), 10)
  return CREW_COLORS[(Number.isFinite(n) ? Math.max(0, n - 1) : 0) % CREW_COLORS.length]
}

let serial = 0

/** A round badge: helmet, visor, antenna. `out` greys it and crosses it, `ring` draws a role-coloured rim. */
export function Crew({ id, size = 44, out = false, ring = null, className = '', title }) {
  const c = crewColor(id)
  const uid = `crew${id || 'x'}${size}${(serial = (serial + 1) % 1e6)}`
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" className={className} role="img" aria-label={title || `Team ${id}`} style={out ? { filter: 'grayscale(1) brightness(.7)' } : undefined}>
      <defs>
        <clipPath id={`${uid}c`}><circle cx="32" cy="32" r="29" /></clipPath>
        <radialGradient id={`${uid}h`} cx="35%" cy="28%" r="80%"><stop offset="0" stopColor={c.light} /><stop offset=".45" stopColor={c.base} /><stop offset="1" stopColor={c.shade} /></radialGradient>
        <linearGradient id={`${uid}v`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#d6f7ff" /><stop offset="1" stopColor="#6dbad6" /></linearGradient>
        <radialGradient id={`${uid}p`} cx="50%" cy="30%" r="80%"><stop offset="0" stopColor="#1c2550" /><stop offset="1" stopColor="#0a0e22" /></radialGradient>
      </defs>
      <circle cx="32" cy="32" r="29" fill={`url(#${uid}p)`} />
      <g clipPath={`url(#${uid}c)`}>
        <circle cx="12" cy="14" r="1" fill="#fff" opacity=".8" /><circle cx="52" cy="11" r="1.2" fill="#fff" opacity=".7" /><circle cx="55" cy="30" r=".8" fill="#fff" opacity=".6" />
        {/* shoulders */}
        <path d="M4 66 C5 49 18 45 32 45 C46 45 59 49 60 66 Z" fill={c.shade} stroke="#04050c" strokeWidth="3" strokeLinejoin="round" />
        <path d="M8 66 C9 52 19 48 32 48 C45 48 55 52 56 66 Z" fill={c.base} />
        <path d="M24 46 L32 54 L40 46" fill="none" stroke="#04050c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" opacity=".55" />
        {/* antenna */}
        <path d="M32 9 L32 3" stroke="#04050c" strokeWidth="4.5" strokeLinecap="round" /><path d="M32 9 L32 3" stroke={c.shade} strokeWidth="1.6" strokeLinecap="round" />
        <circle cx="32" cy="3.6" r="3.3" fill={c.light} stroke="#04050c" strokeWidth="2.2" />
        {/* helmet */}
        <circle cx="32" cy="28" r="19.5" fill={`url(#${uid}h)`} stroke="#04050c" strokeWidth="3" />
        {/* visor */}
        <rect x="19.5" y="20.5" width="25" height="15" rx="7.5" fill={`url(#${uid}v)`} stroke="#04050c" strokeWidth="2.6" />
        <rect x="23" y="23" width="9" height="3.2" rx="1.6" fill="#fff" opacity=".9" /><rect x="34" y="23" width="3" height="3.2" rx="1.6" fill="#fff" opacity=".6" />
      </g>
      <circle cx="32" cy="32" r="29" fill="none" stroke={ring || '#04050c'} strokeWidth={ring ? 4 : 3} />
      {ring && <circle cx="32" cy="32" r="31.2" fill="none" stroke="#04050c" strokeWidth="1.6" />}
      {out && <g stroke="#04050c" strokeWidth="9" strokeLinecap="round"><path d="M18 18 L46 46 M46 18 L18 46" /></g>}
      {out && <g stroke="#ff5252" strokeWidth="5" strokeLinecap="round"><path d="M18 18 L46 46 M46 18 L18 46" /></g>}
    </svg>
  )
}

/** The big red alarm button used as the event's emblem. */
export function Alarm({ size = 44 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label="Alarm button">
      <circle cx="32" cy="32" r="30" fill="#12131a" stroke="#04050c" strokeWidth="3" />
      <circle cx="32" cy="32" r="26" fill="none" stroke="#f5c518" strokeWidth="6" strokeDasharray="8 6" />
      <circle cx="32" cy="32" r="20" fill="#d62b2b" stroke="#04050c" strokeWidth="3" />
      <path d="M17 30 C18 20 26 14 34 14" fill="none" stroke="#ff9a9a" strokeWidth="3.4" strokeLinecap="round" />
      <circle cx="39" cy="40" r="9" fill="#a31212" opacity=".55" />
    </svg>
  )
}
