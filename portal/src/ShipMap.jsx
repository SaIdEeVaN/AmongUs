// An original five-room ship, one room per Orbit Mart module. Hull drawn with Lovable, trimmed and restyled here.
// Test state is told by shape as well as colour: tick, warning triangle, paused diamond.

const INK = '#02050b'
const TONE = { ok: '#3ee08a', failing: '#ff6b6b', idle: '#9bb0cd' }
// module, floor outline, label centre, top of its text
const ROOMS = [
  ['reports', 'M194 145 L250 90 H350 L406 145 V262 H194Z', 300, 150],
  ['accounts', 'M88 294 H276 V462 H60 V322Z', 168, 338],
  ['inventory', 'M324 294 H512 L540 322 V462 H324Z', 432, 338],
  ['billing', 'M60 510 H276 V678 H98 L60 640Z', 168, 554],
  ['shipping', 'M324 510 H540 V640 L502 678 H324Z', 432, 554],
]

function Sign({ state }) {
  const d = state === 'ok' ? 'M-6 0 L-2 5 L7 -6' : state === 'failing' ? 'M0 -5 V3 M0 8 V8.5' : 'M-4 -5 V5 M4 -5 V5'
  return (
    <g stroke={INK} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
      {state === 'failing' ? <path d="M0 -16 L18 14 H-18Z" fill={TONE.failing} /> : state === 'ok' ? <circle r="15" fill={TONE.ok} /> : <path d="M0 -17 L17 0 L0 17 L-17 0Z" fill={TONE.idle} />}
      <path d={d} fill="none" />
    </g>
  )
}

/**
 * rooms: { billing: { state: 'ok' | 'failing' | 'idle', label: '2 failing', pins: ['R1'] } }. A missing room is idle.
 * lit: modules to ring. onSelect: makes the rooms buttons.
 */
export default function ShipMap({ rooms = {}, lit = [], onSelect, selected, name, className = '' }) {
  const spoken = ROOMS.map(([m]) => `${m}: ${rooms[m]?.label || 'quiet'}${rooms[m]?.pins?.length ? `, patched ${rooms[m].pins.join(' ')}` : ''}`).join('; ')
  return (
    <svg viewBox="16 10 568 736" className={`block h-auto w-full ${className}`} role={onSelect ? 'group' : 'img'} aria-label={`${name || 'Ship map'}. ${spoken}`}>
      <g stroke={INK} strokeWidth="4" strokeLinejoin="round">
        <path d="M95 621H193V733H95Z M407 621H505V733H407Z" fill="#2a6b86" />
        <path d="M123 726V746H165V726Z M435 726V746H477V726Z" fill="#2ad8f7" />
        <path d="M300 18 L379 58 L448 137 V253 L557 295 L577 350 V634 L514 704 H86 L23 634 V350 L43 295 L152 253 V137 L221 58Z" fill="#2a6b86" />
        <path d="M300 39 L369 77 L429 146 V267 L541 310 L558 357 V625 L504 685 H96 L42 625 V357 L59 310 L171 267 V146 L231 77Z" fill="#0b1424" />
        <path d="M274 50 H326 L352 76 H248Z" fill="#2ad8f7" />
        <path d="M277 246H323V660H277Z M74 463H526V510H74Z" fill="#1d4a60" />
      </g>
      <path d="M292 300V450 M292 520V650 M308 300V450 M308 520V650" stroke="#9bb0cd" strokeOpacity=".35" strokeWidth="3" strokeDasharray="10 18" />
      {ROOMS.map(([m, path, x, y]) => {
        const room = rooms[m] || {}
        const state = room.state  // none: a map of patches, not of test results
        const pick = onSelect && (() => onSelect(m))
        return (
          <g key={m} className={onSelect ? 'group cursor-pointer outline-none' : undefined} role={onSelect ? 'button' : undefined} tabIndex={onSelect ? 0 : undefined}
            aria-label={onSelect ? `Open ${m}.py, ${room.label || 'no run'}` : undefined} aria-pressed={onSelect ? selected === m : undefined} onClick={pick}
            onKeyDown={onSelect && ((e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(m) } })}>
            <path d={path} fill={state === 'failing' ? '#3a1620' : state === 'ok' ? '#10302a' : '#13213a'} stroke={selected === m ? '#eaf3ff' : INK} strokeWidth="5" strokeLinejoin="round"
              className={onSelect ? 'group-hover:brightness-125 group-focus-visible:[stroke:#2ad8f7]' : undefined} />
            {lit.includes(m) && <path d={path} fill="none" stroke="#ffc83d" strokeWidth="9" strokeLinejoin="round" className="motion-safe:animate-pulse" />}
            <text x={x} y={y} textAnchor="middle" fill="#eaf3ff" className="font-display" fontSize="31" fontWeight="600">{m}</text>
            {state && <g transform={`translate(${x} ${y + 34})`}><Sign state={state} /></g>}
            <text x={x} y={y + 76} textAnchor="middle" fill={TONE[state] || (room.pins?.length ? '#ffc83d' : TONE.idle)} className="font-mono" fontSize="23" fontWeight="700">{room.label}</text>
            {(room.pins || []).slice(-4).map((pin, i, shown) => (
              <g key={`${pin}${i}`} transform={`translate(${x - shown.length * 23 + i * 46 + 3} ${y + 84})`}>
                <rect width="40" height="24" rx="6" fill="#ffc83d" stroke={INK} strokeWidth="3" />
                <text x="20" y="18" textAnchor="middle" fill={INK} className="font-mono" fontSize="17" fontWeight="800">{pin}</text>
              </g>
            ))}
          </g>
        )
      })}
    </svg>
  )
}
