import { useSyncExternalStore } from 'react'
import { Link, navigate, useRoute } from './router.jsx'
import { Logo } from './crew.jsx'
import { Icon } from './ui.jsx'
import { audio, useAudio } from './audio.js'
import { SCREENS, setPreview, usePreview } from './preview.js'
import './fixtures.js'

let tourOpen = false
const tourSubs = new Set()
const setTourOpen = (value) => { tourOpen = value; tourSubs.forEach((fn) => fn()) }
const useTourOpen = () => useSyncExternalStore((fn) => { tourSubs.add(fn); return () => tourSubs.delete(fn) }, () => tourOpen, () => false)

// The screen tour needs its sample data (fixtures.js); it stays hidden until that is registered.
export const TOUR_READY = true

export function Wordmark({ compact = false }) {
  return (
    <Link to="/" className="flex items-center gap-3 no-underline" aria-label="Among Us Live Event, home">
      <Logo size={compact ? 34 : 40} />
      <span className="flex flex-col leading-none">
        <span className="title whitespace-nowrap text-[1.3rem] sm:text-[1.65rem]"><span className="skew">AMONG <span className="text-red">US</span></span></span>
        {!compact && <span className="mt-1 hidden font-display text-[.56rem] font-bold uppercase tracking-[.3em] text-cyan sm:block">Code. Confuse. Detect.</span>}
      </span>
    </Link>
  )
}

export function AudioControl() {
  const { muted, volume } = useAudio()
  return (
    <div className="flex items-center gap-2 rounded-[10px] border border-cyan/25 bg-[#050b17]/80 px-2.5 py-1.5">
      <button type="button" onClick={() => audio.setMuted(!muted)} aria-pressed={!muted} aria-label={muted ? 'Sound is off. Turn it on' : 'Sound is on. Turn it off'} className="text-cyan hover:text-white">
        <Icon name={muted ? 'speakerOff' : 'speaker'} size={18} />
      </button>
      <input type="range" min="0" max="1" step="0.05" value={muted ? 0 : volume} onChange={(e) => audio.setVolume(Number(e.target.value))} aria-label="Volume"
        className="hidden h-1 w-20 cursor-pointer accent-cyan sm:block" />
    </div>
  )
}

const GAME_NAV = [
  ['/lobby', 'Lobby', 'users'], ['/mission', 'Mission', 'terminal'], ['/role', 'Role', 'mask'], ['/clues', 'Clues', 'book'], ['/voting', 'Voting', 'flag'], ['/leaderboard', 'Board', 'trophy'],
]
const PUBLIC_NAV = [['#top', 'Home'], ['#event', 'Event'], ['#rules', 'Rules'], ['#timeline', 'Timeline'], ['#contact', 'Contact']]

/** The top bar. `mode` is 'public' (anchor links on the landing page) or 'game' (the six game screens). */
export function TopBar({ mode = 'game', chips = null, right = null, tour = false }) {
  const route = useRoute()
  const preview = usePreview()
  const items = mode === 'game' ? GAME_NAV : PUBLIC_NAV
  return (
    <header className="sticky top-0 z-40 border-b border-white/[.06] bg-[#050a15]/[.93]">
      <div className="mx-auto flex h-16 w-full max-w-[1500px] items-center gap-4 px-4">
        <Wordmark />
        <nav className="mx-auto hidden items-center gap-7 md:flex" aria-label={mode === 'game' ? 'Game screens' : 'Page sections'}>
          {items.map(([to, label]) => {
            const active = mode === 'game' && (route === to || (to === '/voting' && route === '/result'))
            const cls = `relative py-2 font-display text-sm font-semibold no-underline transition-colors ${active ? 'text-cyan' : 'text-muted hover:text-ink'}`
            return mode === 'game'
              ? <Link key={to} to={to} className={cls} aria-current={active ? 'page' : undefined}>{label}{active && <i className="absolute inset-x-0 -bottom-[13px] h-[2px] rounded bg-cyan shadow-[0_0_10px_var(--color-cyan)]" />}</Link>
              : <a key={to} href={to} className={cls}>{label}</a>
          })}
        </nav>
        <div className="ml-auto flex items-center gap-2 md:ml-0">
          {TOUR_READY && (tour || preview) && <button type="button" onClick={() => setTourOpen(!tourOpen)} aria-label="Open the screen tour" className="flex items-center gap-1.5 rounded-[10px] border border-cyan/40 bg-[#050b17]/80 px-2.5 py-2 text-xs font-extrabold text-cyan md:hidden"><Icon name="play" size={14} />Tour</button>}
          <AudioControl />
          {chips}
          {right}
        </div>
      </div>
    </header>
  )
}

/** The phone's bottom bar for the game screens. */
export function BottomNav() {
  const route = useRoute()
  return (
    <nav aria-label="Game screens" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-6 border-t border-white/[.08] bg-[#050a15]/[.96] pb-[env(safe-area-inset-bottom)] md:hidden">
      {GAME_NAV.map(([to, label, icon]) => {
        const active = route === to || (to === '/voting' && route === '/result')
        return (
          <Link key={to} to={to} aria-current={active ? 'page' : undefined} className={`flex min-h-14 flex-col items-center justify-center gap-0.5 text-[.62rem] font-bold uppercase tracking-wider no-underline ${active ? 'text-cyan' : 'text-muted'}`}>
            <Icon name={icon} size={20} />{label}
          </Link>
        )
      })}
    </nav>
  )
}

export function PortalButton() {
  return <Link to="/login" aria-label="Portal: team login" className="btn btn-outline-danger inline-flex items-center gap-2 !min-h-10 !px-3 no-underline sm:!px-4"><Icon name="user" size={15} /><span className="hidden sm:inline">Portal</span></Link>
}

/** The preview tour: a pill in the corner (a button in the top bar on a phone) that opens the list of all 13 screens, and a role
 *  switch. Demo servers only. */
export function DemoNav({ enabled }) {
  const open = useTourOpen()
  const route = useRoute()
  const preview = usePreview()
  if (!TOUR_READY || (!enabled && !preview)) return null
  const role = preview?.role || 'crewmate'
  const here = SCREENS.find((s) => s.path === route && (!s.role || s.role === role)) || SCREENS.find((s) => s.path === route)
  const go = (s, nextRole) => {
    const r = nextRole || s.role || role
    setPreview({ on: true, phase: s.phase, role: r, reveal: !!s.reveal, panel: !!s.panel })
    setTourOpen(false)
    navigate(s.path)
  }
  return (
    <>
      {open && (
        <div role="dialog" aria-label="Screen tour" className="hull hull-cyan rise fixed inset-x-3 top-[4.5rem] z-50 p-4 md:inset-x-auto md:bottom-[4.4rem] md:right-4 md:top-auto md:w-[360px]">
          <div className="mb-3 flex items-center justify-between">
            <div className="kicker">Screen tour · sample data</div>
            <button type="button" onClick={() => setTourOpen(false)} aria-label="Close the tour" className="text-muted hover:text-ink"><Icon name="x" size={16} /></button>
          </div>
          <div className="mb-3 grid grid-cols-3 gap-1.5" role="group" aria-label="See the game as">
            {['crewmate', 'impostor', 'detective'].map((r) => (
              <button key={r} type="button" aria-pressed={role === r} onClick={() => go(here || SCREENS[6], r)}
                className={`btn !min-h-9 !px-2 !text-[.68rem] ${role === r ? 'btn-primary' : 'btn-ghost'}`}>{r}</button>
            ))}
          </div>
          <ol className="m-0 grid max-h-[52vh] list-none grid-cols-1 gap-1 overflow-y-auto p-0">
            {SCREENS.map((s) => (
              <li key={s.n}>
                <button type="button" onClick={() => go(s)} aria-current={here?.n === s.n ? 'step' : undefined}
                  className={`flex w-full items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm font-bold ${here?.n === s.n ? 'border-cyan/70 bg-cyan/10 text-cyan' : 'border-white/10 bg-white/[.03] text-ink hover:border-cyan/40'}`}>
                  <span className="font-mono text-xs text-muted">{String(s.n).padStart(2, '0')}</span>{s.title}
                </button>
              </li>
            ))}
          </ol>
          {preview && <button type="button" onClick={() => { setPreview(null); setTourOpen(false); navigate('/') }} className="btn btn-outline mt-3 w-full !min-h-10">Leave the tour, use live data</button>}
        </div>
      )}
      <button type="button" onClick={() => setTourOpen(!open)} aria-expanded={open}
        className="fixed bottom-4 right-4 z-50 hidden items-center gap-2 rounded-[10px] border border-cyan/40 bg-[#050b17]/[.94] px-3 py-2 text-xs font-bold text-ink shadow-[0_0_18px_rgba(42,216,247,.18)] md:flex">
        <Icon name="play" size={13} className="text-cyan" />
        <span className="font-display tracking-wide">Screen tour · {String(here?.n || 1).padStart(2, '0')} / 13</span>
        <span className="rounded border border-cyan/50 px-1.5 py-0.5 text-[.6rem] font-extrabold uppercase tracking-widest text-cyan">{role}</span>
        <Icon name="chevron" size={14} className={`text-muted transition-transform ${open ? '' : 'rotate-180'}`} />
      </button>
    </>
  )
}

export function PreviewBanner() {
  const preview = usePreview()
  if (!preview) return null
  return (
    <div role="status" className="border-b border-amber/40 bg-[#3a2c08]/95 px-4 py-1.5 text-center text-xs font-extrabold uppercase tracking-[.14em] text-[#ffd873]">
      Screen tour: sample data, nothing here touches the live event
      <button type="button" onClick={() => { setPreview(null); navigate('/') }} className="ml-3 underline">Leave</button>
    </div>
  )
}
