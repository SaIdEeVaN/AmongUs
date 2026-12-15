import { useEffect, useRef, useState } from 'react'
import { Link, navigate, useRoute } from './router.jsx'
import { Logo } from './crew.jsx'
import { Icon } from './ui.jsx'
import { audio, useAudio } from './audio.js'
import { SCREENS, setPreview, usePreview } from './preview.js'
import './fixtures.js'

const GAME_NAV = [
  ['/lobby', 'Lobby', 'users'], ['/mission', 'Mission', 'terminal'], ['/role', 'Role', 'mask'], ['/clues', 'Clues', 'book'], ['/voting', 'Voting', 'flag'], ['/leaderboard', 'Board', 'trophy'],
]
const PUBLIC_NAV = [['top', 'Home'], ['event', 'Event'], ['rules', 'Rules'], ['timeline', 'Timeline'], ['contact', 'Contact']]

function AudioControl() {
  const { muted, volume } = useAudio()
  return (
    <div className="flex items-center">
      <button type="button" onClick={() => audio.setMuted(!muted)} aria-pressed={!muted} aria-label={muted ? 'Sound is off. Turn it on' : 'Sound is on. Turn it off'} className="bar-control">
        <Icon name={muted ? 'speakerOff' : 'speaker'} size={19} />
      </button>
      <input type="range" min="0" max="1" step="0.05" value={muted ? 0 : volume} onChange={(e) => audio.setVolume(Number(e.target.value))} aria-label="Volume"
        className="mr-3 hidden h-1 w-16 cursor-pointer accent-cyan xl:block" />
    </div>
  )
}

function PageNav({ home }) {
  const [current, setCurrent] = useState('top')
  useEffect(() => {
    if (!home) return
    const sections = PUBLIC_NAV.map(([id]) => document.getElementById(id))
    // A direct /#rules visit can land before React has mounted the sections.
    const target = sections.find((section) => '#' + section.id === window.location.hash)
    target?.scrollIntoView({ behavior: 'instant' })
    const update = () => {
      const atEnd = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2
      const visible = sections.findLast((section) => section.getBoundingClientRect().top <= window.innerHeight * 0.34)
      const timeline = atEnd && window.location.hash === '#timeline'
      setCurrent(atEnd && !timeline ? 'contact' : visible?.id || 'top')
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    window.addEventListener('hashchange', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
      window.removeEventListener('hashchange', update)
    }
  }, [home])

  const links = PUBLIC_NAV.map(([id, label]) => (
    <a key={id} href={`/#${id}`} className="bar-link" aria-current={home && current === id ? 'location' : undefined}>{label}</a>
  ))
  return (
    <>
      <nav className="hidden items-center gap-6 lg:flex xl:gap-9" aria-label="Page sections">{links}</nav>
      <button type="button" className="bar-control lg:hidden!" popoverTarget="page-menu" aria-label="Page menu"><Icon name="menu" size={22} /></button>
      <nav popover="auto" id="page-menu" className="bar-menu" aria-label="Page sections" onClick={(e) => { if (e.target.closest('a')) e.currentTarget.hidePopover() }}>
        {links}
        <a className="bar-link border-t border-white/10" href="/admin"><Icon name="lock" size={16} />Admin access</a>
      </nav>
    </>
  )
}

const selected = (route, to) => route === to || (to === '/voting' && route === '/result')

export function TopBar({ mode = 'game', chips, right, tour = false }) {
  const route = useRoute()
  const preview = usePreview()
  const game = mode === 'game'
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#040914]/95 backdrop-blur-lg">
      <div className={`top-bar ${game ? 'game-bar' : 'public-bar'}`}>
        <a href="/#top" className="brand flex shrink-0 items-center gap-2.5 no-underline" aria-label="Among Us Live Event, home">
          <Logo size={36} />
          <span className="title skew whitespace-nowrap text-2xl sm:text-3xl">AMONG <span className="text-red">US</span></span>
        </a>
        {game ? (
          <nav className="hidden items-center gap-4 md:flex xl:gap-7" aria-label="Game screens">
            {GAME_NAV.map(([to, label, icon]) => (
              <Link key={to} to={to} className="bar-link" aria-current={selected(route, to) ? 'page' : undefined}>
                <Icon name={icon} size={16} className="hidden xl:block" />{label}
              </Link>
            ))}
          </nav>
        ) : <PageNav home={route === '/'} />}
        <div className="bar-tools flex items-center gap-1 sm:gap-2">
          <AudioControl />
          {(tour || preview) && <ScreenTour route={route} preview={preview} />}
          {chips}
          {right}
          {!game && <a href="/admin" className="hidden items-center gap-2 rounded-lg border border-white/20 px-3 py-2.5 text-sm font-extrabold text-ink no-underline hover:border-cyan/60 lg:flex"><Icon name="lock" size={15} />Admin access</a>}
        </div>
      </div>
    </header>
  )
}

export function BottomNav() {
  const route = useRoute()
  return (
    <nav aria-label="Game screens" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-6 border-t border-white/10 bg-[#050a15]/95 pb-[env(safe-area-inset-bottom)] md:hidden">
      {GAME_NAV.map(([to, label, icon]) => (
        <Link key={to} to={to} aria-current={selected(route, to) ? 'page' : undefined}
          className="flex min-h-14 flex-col items-center justify-center gap-1 border-t-2 border-transparent text-[.62rem] font-extrabold uppercase tracking-wide text-muted no-underline aria-[current=page]:border-cyan aria-[current=page]:bg-cyan/10 aria-[current=page]:text-cyan">
          <Icon name={icon} size={19} />{label}
        </Link>
      ))}
    </nav>
  )
}

function ScreenTour({ route, preview }) {
  const dialog = useRef(null)
  const role = preview?.role || 'crewmate'
  const here = SCREENS.find((s) => s.path === route && (!s.role || s.role === role) && !!s.panel === !!preview?.panel) || SCREENS.find((s) => s.path === route)
  const go = (s, nextRole) => {
    dialog.current.hidePopover()
    setPreview({ on: true, phase: s.phase, role: nextRole || s.role || role, reveal: !!s.reveal, panel: !!s.panel })
    navigate(s.path)
  }
  return (
    <>
      <button type="button" popoverTarget="screen-tour" aria-label="Open the screen tour" className="tour-toggle bar-control">
        <Icon name="play" size={16} /><span><span className="hidden xl:inline">Screen </span>tour</span>
      </button>
      <div popover="auto" id="screen-tour" ref={dialog} role="dialog" aria-label="Screen tour" className="bar-menu">
        <div className="mb-2 flex items-center justify-between">
          <div className="kicker">Screen tour · sample data</div>
          <button type="button" popoverTarget="screen-tour" popoverTargetAction="hide" aria-label="Close the tour" className="bar-control"><Icon name="x" /></button>
        </div>
        <div className="mb-3 grid grid-cols-3 gap-1.5" role="group" aria-label="See the game as">
          {['crewmate', 'impostor', 'detective'].map((r) => (
            <button key={r} type="button" aria-pressed={role === r} onClick={() => go(here || SCREENS[6], r)}
              className={`btn !min-h-10 !px-1 !text-[.66rem] ${role === r ? 'btn-primary' : 'btn-ghost'}`}>{r}</button>
          ))}
        </div>
        <ol className="m-0 grid list-none gap-1 overflow-y-auto p-1">
          {SCREENS.map((s) => (
            <li key={s.n}>
              <button type="button" onClick={() => go(s)} aria-current={here?.n === s.n ? 'step' : undefined}
                className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm font-bold hover:bg-white/5 aria-[current=step]:bg-cyan/10 aria-[current=step]:text-cyan">
                <span className="font-mono text-xs text-muted">{String(s.n).padStart(2, '0')}</span>{s.title}
              </button>
            </li>
          ))}
        </ol>
        {preview && <button type="button" onClick={() => { dialog.current.hidePopover(); setPreview(null); navigate('/') }} className="btn btn-outline mt-3 w-full">Leave the tour</button>}
      </div>
    </>
  )
}

export function PreviewBanner() {
  const preview = usePreview()
  if (!preview) return null
  return (
    <div role="status" className="border-b border-amber/40 bg-[#3a2c08]/95 px-4 py-2 text-center text-xs font-extrabold text-[#ffd873]">
      Screen tour · Using sample data
      <button type="button" onClick={() => { setPreview(null); navigate('/') }} className="ml-3 underline">Leave</button>
    </div>
  )
}
