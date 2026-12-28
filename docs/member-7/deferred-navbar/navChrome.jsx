// Scoped UI chrome for the Team Portal navigation bar (Member 7).
// Kept separate from ui.jsx so staff/projector consoles (Admin/Mod/Projector) remain unaffected.

const NAV_ICON_PATHS = {
  home: ['M3 10.5 12 3l9 7.5', 'M5.5 9.5V20h4.5v-5.5h4V20h4.5V9.5'],
  event: ['M12 3 14.2 8.2 19.8 8.8 15.5 12.6 16.8 18.2 12 15.2 7.2 18.2 8.5 12.6 4.2 8.8 9.8 8.2Z'],
  rules: ['M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z', 'M14 3v5h5', 'M9 12h6', 'M9 16h4.5'],
  timeline: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z', 'M12 7v5l3.5 2'],
  contact: ['M4 6h16a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 20 18H4a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 4 6Z', 'm3 7 9 6 9-6'],
  lobby: ['M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1', 'M9.5 11.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z', 'M21 19v-1a4 4 0 0 0-3-3.9', 'M15 4.3a3.5 3.5 0 0 1 0 6.4'],
  mission: ['M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z', 'M7 10l3 2-3 2', 'M12 15h5'],
  role: ['M3 8c3-2 6-2 9 0 3-2 6-2 9 0v4c0 4-4 7-9 8-5-1-9-4-9-8V8Z', 'M8 11l2 1.5', 'M16 11l-2 1.5'],
  clues: ['M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5Z', 'M8 7h7', 'M8 11h6'],
  voting: ['M5 21V4', 'M5 4h11l-2 4 2 4H5'],
  board: ['M5 20V13', 'M10.5 20V8', 'M16 20V11', 'M21 20V5', 'M3 20h19'],
  lock: ['M6 11h12a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1Z', 'M8 11V8a4 4 0 0 1 8 0v3'],
}

export function NavIcon({ name, size = 15, className = '' }) {
  const paths = NAV_ICON_PATHS[name] || []
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
      aria-hidden="true"
    >
      {paths.map((d) => <path key={d} d={d} />)}
    </svg>
  )
}

/**
 * Small 3D-shaded Among Us-inspired crewmate mascot for the navbar brand block.
 */
export function NavBrandMascot({ size = 38 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      className="nav-mascot shrink-0 overflow-visible"
      aria-hidden="true"
    >
      <defs>
        <radialGradient id="nm-body" cx="38%" cy="30%" r="68%">
          <stop offset="0%" stopColor="#FF6B6B" />
          <stop offset="38%" stopColor="#E11D2E" />
          <stop offset="82%" stopColor="#940B20" />
          <stop offset="100%" stopColor="#520413" />
        </radialGradient>
        <linearGradient id="nm-pack" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#E11D2E" />
          <stop offset="100%" stopColor="#630819" />
        </linearGradient>
        <linearGradient id="nm-visor" x1="0.1" y1="0" x2="0.95" y2="1">
          <stop offset="0%" stopColor="#F0FBFF" />
          <stop offset="32%" stopColor="#8DE4FF" />
          <stop offset="72%" stopColor="#2B8EC8" />
          <stop offset="100%" stopColor="#0E345A" />
        </linearGradient>
        <linearGradient id="nm-crown" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFF1A8" />
          <stop offset="55%" stopColor="#FACC15" />
          <stop offset="100%" stopColor="#B45309" />
        </linearGradient>
        <radialGradient id="nm-shadow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#00E5FF" stopOpacity="0.45" />
          <stop offset="65%" stopColor="#000000" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#000000" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="33" cy="58" rx="19" ry="4.2" fill="url(#nm-shadow)" />
      <rect x="9.5" y="25.5" width="9.5" height="20.5" rx="4.6" fill="url(#nm-pack)" stroke="#070B14" strokeWidth="2.4" />
      <rect x="11.8" y="27.5" width="2.4" height="11" rx="1.2" fill="#FFFFFF" opacity="0.22" />

      <path
        d="M33.5 12C43 12 49 18.6 49 29.5V46.5C49 49.5 47.4 51.2 44.8 51.8V56.4C44.8 58.1 43.4 59.2 41.6 59.2H37.2C35.7 59.2 34.7 58.2 34.7 56.7V52.5C34 51.8 33 51.8 32.3 52.5V56.7C32.3 58.2 31.3 59.2 29.8 59.2H25.2C23.4 59.2 22 58.1 22 56.4V51.8C19.4 51.2 17.8 49.5 17.8 46.5V29.5C17.8 18.6 24 12 33.5 12Z"
        fill="url(#nm-body)"
        stroke="#070B14"
        strokeWidth="2.6"
        strokeLinejoin="round"
      />

      <ellipse cx="26.5" cy="20.5" rx="5.5" ry="3.2" transform="rotate(-18 26.5 20.5)" fill="#FFFFFF" opacity="0.22" />
      <path d="M47.4 26V46.2" stroke="#2AD8F7" strokeWidth="1.4" strokeLinecap="round" opacity="0.55" />

      <rect x="27" y="20" width="23.5" height="13.5" rx="6.7" fill="url(#nm-visor)" stroke="#070B14" strokeWidth="2.5" />
      <rect x="30.2" y="22.1" width="10.2" height="3.2" rx="1.6" fill="#FFFFFF" opacity="0.88" />
      <rect x="42.2" y="22.1" width="4.2" height="3.2" rx="1.6" fill="#FFFFFF" opacity="0.5" />
      <path d="M31 31.2C37 32.8 43.5 31.6 47.5 28.4" fill="none" stroke="#9FE6FF" strokeWidth="1.3" strokeLinecap="round" opacity="0.45" />

      <path
        d="M25.5 13 24 6.5 29.2 9.4 33 4.2 36.8 9.4 42 6.5 40.5 13Z"
        fill="url(#nm-crown)"
        stroke="#070B14"
        strokeWidth="1.9"
        strokeLinejoin="round"
      />
    </svg>
  )
}

/**
 * Geometric 1:1 corner chamfer brackets and top/bottom edge lighting pods
 * anchored strictly to the outer metallic frame so buttons never overlap edge accents.
 */
export function SpaceshipHullAccents() {
  return (
    <div className="nav-hull-accents" aria-hidden="true">
      {/* Left side crimson bezel bracket & bottom-left light strip */}
      <svg className="nav-bevel-tl" width="28" height="28" viewBox="0 0 28 28" fill="none">
        <path d="M1.5 27V16L16 1.5H27" stroke="#FF4A4A" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <svg className="nav-bevel-bl" width="28" height="28" viewBox="0 0 28 28" fill="none">
        <path d="M1.5 1V12L16 26.5H27" stroke="#FF3B3B" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="nav-edge-red-left" />
      <span className="nav-edge-red-bottom" />

      {/* Center-top stepped metallic plate detail */}
      <svg className="nav-top-notch" width="260" height="12" viewBox="0 0 260 12" fill="none">
        <path d="M0 1.5H76L88 8H172L184 1.5H260" stroke="#4D6182" strokeWidth="1.5" strokeLinejoin="round" opacity="0.82" />
        <path d="M96 8H164" stroke="#2AD8F7" strokeWidth="1.5" strokeLinecap="round" opacity="0.45" />
      </svg>

      {/* Right side cyan bezel bracket & top/bottom light pods */}
      <svg className="nav-bevel-tr" width="28" height="28" viewBox="0 0 28 28" fill="none">
        <path d="M1 1.5H12L26.5 16V27" stroke="#2AD8F7" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <svg className="nav-bevel-br" width="28" height="28" viewBox="0 0 28 28" fill="none">
        <path d="M1 26.5H12L26.5 12V1" stroke="#2AD8F7" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="nav-edge-cyan-right" />
      <span className="nav-edge-cyan-top" />
      <span className="nav-edge-cyan-bottom" />
    </div>
  )
}
