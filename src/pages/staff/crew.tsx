import { useId } from 'react'

// The crew: a suited astronaut with a big visor, a backpack and a beacon on the helmet. Every team gets one of twelve suit
// colours. The artwork is drawn here, in SVG, from scratch: no frame, sprite or file from the game or from any other site.
// It is a fan-style character for an unofficial event (see README, "Artwork"). To use licensed art instead, replace the body of
// <CrewFull> and keep its props: every avatar in the app goes through it.

export const CREW_COLORS = [
  { name: 'red', base: '#c51111', shade: '#6d0a2c', light: '#ff6b6b' },
  { name: 'blue', base: '#132ed1', shade: '#08127a', light: '#6f88ff' },
  { name: 'green', base: '#117f2d', shade: '#093f27', light: '#43d873' },
  { name: 'pink', base: '#ed54ba', shade: '#a02699', light: '#ffa6e4' },
  { name: 'orange', base: '#ef7d0d', shade: '#a73512', light: '#ffbb68' },
  { name: 'yellow', base: '#f5f557', shade: '#b97e1c', light: '#ffffbe' },
  { name: 'black', base: '#3f474e', shade: '#15171d', light: '#8a95a1' },
  { name: 'white', base: '#d6e0f0', shade: '#7385b3', light: '#ffffff' },
  { name: 'purple', base: '#6b2fbb', shade: '#35156f', light: '#ad76f5' },
  { name: 'brown', base: '#71491e', shade: '#51210f', light: '#bb8644' },
  { name: 'cyan', base: '#38fedc', shade: '#1f98b2', light: '#c0fff4' },
  { name: 'lime', base: '#50ef39', shade: '#12983c', light: '#bbffa8' },
]

export const byName = (name: string) => CREW_COLORS.find((c) => c.name === name) || CREW_COLORS[0]

/** The suit colour of a team, from its code: T01 red, T02 blue ... T13 red again, so neighbours always differ. */
export function crewColor(teamId: any) {
  const n = parseInt(String(teamId || '').replace(/\D/g, ''), 10)
  return CREW_COLORS[(Number.isFinite(n) ? Math.max(0, n - 1) : 0) % CREW_COLORS.length]
}

const BODY = 'M100 14C137 14 160 40 160 84L160 186C160 200 154 210 144 214L144 238Q144 248 134 248L112 248Q104 248 104 240L104 222Q100 217 96 222L96 240Q96 248 88 248L66 248Q56 248 56 238L56 214C46 210 40 200 40 186L40 84C40 40 63 14 100 14Z'

/**
 * The full figure, facing right (flip = left). `color` is a CREW_COLORS entry, `rim` an optional glow along the lit edge,
 * `label` a short team code on the chest, `out` greys the suit (an ejected team), `legs={false}` hides the legs (sitting
 * behind something), `holo` draws a see-through hologram instead of a solid suit.
 */
export function CrewFull({ color = CREW_COLORS[0], size = 200, flip = false, rim = null as string | null, label = '', out = false, legs = true, holo = false, className = '', style, title }: any) {
  const u = useId().replace(/:/g, '')
  const c = color
  const w = size * 0.8
  return (
    <svg width={w} height={size} viewBox="-6 -30 212 292" className={className} role="img" aria-label={title || `${c.name} crew`} style={{ overflow: 'visible', ...(out ? { filter: 'grayscale(1) brightness(.62)' } : null), ...style }}>
      <defs>
        <linearGradient id={`${u}b`} x1="0.1" y1="0" x2="0.9" y2="1"><stop offset="0" stopColor={c.light} /><stop offset=".34" stopColor={c.base} /><stop offset="1" stopColor={c.shade} /></linearGradient>
        <linearGradient id={`${u}p`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={c.base} /><stop offset="1" stopColor={c.shade} /></linearGradient>
        <linearGradient id={`${u}v`} x1="0.1" y1="0" x2="0.9" y2="1"><stop offset="0" stopColor="#e4f8ff" /><stop offset=".38" stopColor="#6fc8f0" /><stop offset="1" stopColor="#123e6b" /></linearGradient>
        <linearGradient id={`${u}o`} x1="0" y1="0" x2="0" y2="1"><stop offset=".5" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".42" /></linearGradient>
        <linearGradient id={`${u}h`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={rim || '#2ad8f7'} stopOpacity=".55" /><stop offset="1" stopColor={rim || '#2ad8f7'} stopOpacity=".08" /></linearGradient>
        <pattern id={`${u}s`} width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="2" fill={rim || '#2ad8f7'} opacity=".35" /></pattern>
        <clipPath id={`${u}c`}><path d={BODY} /></clipPath>
        <filter id={`${u}g`} x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="5" /></filter>
      </defs>
      <g transform={flip ? 'translate(200 0) scale(-1 1)' : undefined}>
        <ellipse cx="100" cy="250" rx="78" ry="9" fill="#000" opacity={holo ? 0 : 0.42} />
        {holo ? (
          <>
            <path d={BODY} fill={`url(#${u}h)`} stroke={rim || '#2ad8f7'} strokeWidth="3" opacity=".95" />
            <g clipPath={`url(#${u}c)`}><rect x="30" y="0" width="140" height="260" fill={`url(#${u}s)`} /></g>
            <path d={BODY} fill="none" stroke={rim || '#2ad8f7'} strokeWidth="9" opacity=".35" filter={`url(#${u}g)`} />
            <rect x="74" y="46" width="94" height="50" rx="25" fill="rgba(180,240,255,.35)" stroke={rim || '#2ad8f7'} strokeWidth="3" />
            <rect x="14" y="92" width="34" height="80" rx="15" fill="none" stroke={rim || '#2ad8f7'} strokeWidth="3" opacity=".8" />
          </>
        ) : (
          <>
            <rect x="14" y="92" width="36" height="82" rx="16" fill={`url(#${u}p)`} />
            <rect x="19" y="99" width="9" height="58" rx="4.5" fill="#fff" opacity=".13" />
            <path d={BODY} fill={`url(#${u}b)`} />
            {!legs && <rect x="40" y="206" width="120" height="50" fill="#000" opacity="0" />}
            <path d={BODY} fill={`url(#${u}o)`} />
            <ellipse cx="72" cy="74" rx="22" ry="38" fill="#fff" opacity=".13" transform="rotate(-16 72 74)" />
            {rim && <path d="M160 86L160 186C160 198 155 208 146 213" fill="none" stroke={rim} strokeWidth="5" strokeLinecap="round" opacity=".85" filter={`url(#${u}g)`} />}
            {rim && <path d="M160 86L160 186C160 198 155 208 146 213" fill="none" stroke={rim} strokeWidth="2.4" strokeLinecap="round" opacity=".95" />}
            <path d="M104 222L104 240Q104 248 112 248L134 248" fill="none" stroke="#000" strokeWidth="2" opacity=".18" />
            <rect x="74" y="46" width="94" height="50" rx="25" fill={`url(#${u}v)`} stroke="#0a1426" strokeWidth="5" />
            <rect x="83" y="53" width="36" height="9" rx="4.5" fill="#fff" opacity=".88" />
            <rect x="124" y="53" width="13" height="9" rx="4.5" fill="#fff" opacity=".5" />
            <path d="M92 90C120 98 150 92 160 76" fill="none" stroke="#9fe0ff" strokeWidth="2" opacity=".35" strokeLinecap="round" />
            {label && (
              <g>
                <rect x="78" y="138" width="50" height="26" rx="8" fill="#000" opacity=".3" />
                <text x="103" y="156" textAnchor="middle" fontFamily="JetBrains Mono, monospace" fontSize="15" fontWeight="700" fill="#fff" opacity=".92">{label}</text>
              </g>
            )}
          </>
        )}
        <line x1="100" y1="14" x2="100" y2="-5" stroke={holo ? rim || '#2ad8f7' : '#0a1426'} strokeWidth="4.5" strokeLinecap="round" />
        <circle cx="100" cy="-10" r="12" fill={rim || c.light} opacity=".28" filter={`url(#${u}g)`} />
        <circle cx="100" cy="-10" r="6.5" fill={holo ? 'none' : c.light} stroke={holo ? rim || '#2ad8f7' : '#0a1426'} strokeWidth="2.6" />
      </g>
    </svg>
  )
}

/** A team avatar: the figure alone (lists, tables) or on a dark disc with a role-coloured ring (`ring`). `out` greys it. */
export function Crew({ id, size = 44, out = false, ring = null as string | null, className = '', title }: any) {
  const c = crewColor(id)
  const fig = ring ? size * 0.78 : size
  return (
    <span className={`relative inline-grid shrink-0 place-items-center ${className}`} style={{ width: size, height: size }} role="img" aria-label={title || `Team ${id}`}>
      {ring && <span className="absolute inset-0 rounded-full bg-[#060c18]" style={{ boxShadow: `inset 0 0 0 ${Math.max(2, size / 14)}px ${ring}` }} />}
      <span className="relative" style={{ marginTop: ring ? size * 0.04 : 0 }}><CrewFull color={c} size={fig} out={out} title={title} /></span>
      {out && (
        <svg className="absolute inset-0" viewBox="0 0 64 64" aria-hidden="true"><g stroke="#02050b" strokeWidth="9" strokeLinecap="round"><path d="M18 18L46 46M46 18L18 46" /></g><g stroke="#ff4a4a" strokeWidth="5" strokeLinecap="round"><path d="M18 18L46 46M46 18L18 46" /></g></svg>
      )}
    </span>
  )
}

/** The event's emblem: a red crew helmet in a dark rounded square, as in the nav bar. */
export function Logo({ size = 40 }) {
  return (
    <span className="inline-grid shrink-0 place-items-center overflow-hidden rounded-xl border border-red/70 bg-[#14070c]" style={{ width: size, height: size, boxShadow: '0 0 18px rgba(255,59,59,.28)' }} role="img" aria-label="Among Us Live Event">
      <CrewFull color={CREW_COLORS[0]} size={size * 0.9} style={{ marginTop: size * 0.12 }} />
    </span>
  )
}
