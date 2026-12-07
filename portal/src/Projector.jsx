import { useEffect, useState } from 'react'
import { mmss, noteServerTime, roundTime, useLive, useNow } from './api.js'
import { Badge, Mono } from './ui.jsx'

const PHASE = {
  live: ['Live: hands on keyboards', '#4FE3A1', '#0F2A22'], clue: ['Clue reveal', '#38D4F2', '#17223D'], discussion: ['Discussion', '#FFC247', '#2A2410'],
  voting: ['Voting is open', '#FFC247', '#2A2410'], resolution: ['Resolution', '#A99BFF', '#17223D'], ended: ['Round over', '#9FB0D6', '#17223D'],
  setup: ['Waiting for the MC', '#9FB0D6', '#17223D'], break: ['Break', '#9FB0D6', '#17223D'], finished: ['Event finished', '#A99BFF', '#17223D'],
}
const MILESTONES = [['hard_stop', 'Hands off in'], ['discussion_at', 'Discussion in'], ['voting_at', 'Voting opens in'], ['voting_lock', 'Votes lock in'], ['round_seconds', 'Round ends in']]

/** A 1920x1080 stage scaled to whatever screen the projector is. */
function Stage({ children }) {
  const [scale, setScale] = useState(1)
  useEffect(() => {
    const fit = () => setScale(Math.min(window.innerWidth / 1920, window.innerHeight / 1080))
    fit(); window.addEventListener('resize', fit); return () => window.removeEventListener('resize', fit)
  }, [])
  return (
    <div style={{ width: '100vw', height: '100vh', overflow: 'hidden', background: '#0A0F1E' }}>
      <div style={{ width: 1920, height: 1080, transform: `scale(${scale})`, transformOrigin: 'top left' }} className="box-border flex flex-col gap-6 overflow-hidden px-16 py-10 text-ink">{children}</div>
    </div>
  )
}

export default function Projector() {
  const { data, error } = useLive('/api/projector', { interval: 1500 })
  const now = useNow(200)
  useEffect(() => { if (data) noteServerTime(data.now) }, [data])
  if (!data) return <Stage><div className="m-auto text-4xl text-muted">{error ? error.message : 'Connecting to the game server…'}</div></Stage>
  if (data.finale) return <Stage><Finale data={data} now={now} /></Stage>
  return <Stage><Main data={data} now={now} /></Stage>
}

function Main({ data, now }) {
  const ev = data.event
  const rt = roundTime(ev, now)
  const phase = ev.status === 'running' ? ev.phase : ev.status
  const [label, color, bg] = PHASE[phase] || PHASE.setup
  const next = ev.status === 'running' ? MILESTONES.map(([k, text]) => [ev[k], text]).find(([t]) => t > rt) : null
  const big = ev.status === 'running' ? (phase === 'live' ? mmss(rt) : mmss(next ? next[0] - rt : 0)) : '--:--'
  const bigLabel = ev.status === 'running' ? (phase === 'live' ? 'Round time' : next?.[1] || 'Round ends in') : 'The clock has not started'
  const nextDrop = ev.status === 'running' && phase === 'live' ? (ev.windows || []).find((w) => w > rt) : null
  const alarm = data.reactor.length > 0
  const compact = alarm || !!ev.notice
  const rows = data.leaderboard.overall.slice(0, compact ? 5 : 9)
  const top = data.leaderboard.overall[0]?.total || 1
  const zones = Object.entries(data.leaderboard.zones)
  const soonest = alarm ? Math.min(...data.reactor.map((r) => r.ends_rt)) : 0
  return (
    <>
      <header className="flex items-center justify-between">
        <div className="flex items-center gap-6">
          <Badge size={72} />
          <div>
            <h1 className="m-0 font-display text-[44px] font-bold tracking-tight">{ev.round ? `Round ${ev.round}: ${ev.title}` : 'Among Us Live'}</h1>
            <div className="mt-0.5 text-2xl text-muted">Among Us Live · Orbit Mart{data.demo ? ' · demo' : ''}</div>
          </div>
        </div>
        <span className="rounded-full px-7 py-3 text-2xl font-semibold uppercase tracking-wider" style={{ color, background: bg }}>{label}{ev.paused ? ' · paused' : ''}</span>
      </header>
      {ev.notice && <div className="rounded-2xl border-2 border-amber bg-gold px-8 py-3 text-3xl font-semibold text-amber">{ev.notice}</div>}
      {alarm && (
        <section aria-label="Reactor alert" className="alarm flex items-center gap-7 rounded-3xl border-[3px] border-coral bg-alarm px-9 py-3">
          <svg width="60" height="60" viewBox="0 0 24 24" fill="none" stroke="#FF6B7A" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3 2.5 20h19L12 3Z" /><path d="M12 10v4M12 17.5v.01" /></svg>
          <div className="flex-1 font-display text-5xl font-bold tracking-wide text-[#FFB3BB]">
            REACTOR MELTDOWN · {data.reactor.length === 1 ? 'ZONE' : 'ZONES'} {data.reactor.map((r) => r.zone).join(' · ')}
            {data.reactor.some((r) => r.count > 1) && <span className="ml-4 text-3xl text-coral">×{Math.max(...data.reactor.map((r) => r.count))} simultaneous</span>}
          </div>
          <Mono className="text-[76px] font-bold leading-none text-coral">{mmss(soonest - rt)}</Mono>
        </section>
      )}
      <div className="flex min-h-0 flex-1 gap-10">
        <section aria-label="Round clock" className="flex min-w-0 flex-col justify-center gap-4" style={{ flex: '0 0 820px' }}>
          <div className="text-[26px] font-semibold uppercase tracking-widest text-muted">{bigLabel}</div>
          <Mono className={`${compact ? 'text-[160px]' : 'text-[220px]'} font-bold leading-[.9] tracking-tight`}>{big}</Mono>
          {ev.status === 'running' && (
            <div>
              <div className="h-5 overflow-hidden rounded-full bg-line"><div className="h-full bg-cyan" style={{ width: `${(rt / ev.round_seconds) * 100}%` }} /></div>
              <div className="relative h-10 font-mono text-2xl text-muted">
                {[[0, '00'], ...ev.windows.map((w) => [w, String(w / 60).padStart(2, '0')]), [ev.hard_stop, '22 stop'], [ev.round_seconds, '30']].map(([s, l]) => (
                  <span key={l} className={`absolute top-2 ${s === ev.hard_stop ? 'text-amber' : ''}`} style={{ left: `${(s / ev.round_seconds) * 100}%`, transform: s === 0 ? 'none' : s === ev.round_seconds ? 'translateX(-100%)' : 'translateX(-50%)' }}>{l}</span>))}
              </div>
            </div>
          )}
          {nextDrop && <div className="text-3xl text-muted">Next patch drop in <Mono className="font-bold text-cyan">{mmss(nextDrop - rt)}</Mono></div>}
          {data.chaos && (
            <div className="rounded-2xl border-2 border-amber bg-gold px-7 py-3">
              <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
                <span className="whitespace-nowrap text-[22px] font-bold uppercase tracking-wider text-amber">Chaos card</span>
                <span className="whitespace-nowrap font-display text-4xl font-bold">{data.chaos.text.split(':')[0]}</span>
                <span className="min-w-0 flex-1 text-[24px] leading-snug text-[#E8D9A8]">{data.chaos.text.split(':').slice(1).join(':').trim()}</span>
              </div>
            </div>
          )}
        </section>
        <section aria-label="Leaderboard" className="flex min-w-0 flex-1 flex-col gap-1.5 rounded-3xl border border-line bg-panel px-9 py-6">
          <div className="flex items-baseline justify-between"><h2 className="m-0 font-display text-[38px] font-bold">Leaderboard</h2><span className="text-2xl text-muted">{data.teams} teams · {data.ejected} {data.ejected === 1 ? 'ghost' : 'ghosts'}</span></div>
          {rows.length === 0 && <div className="m-auto text-3xl text-muted">Scores appear as submissions are marked.</div>}
          {rows.map((t, i) => (
            <div key={t.id} className="flex h-14 items-center gap-5">
              <Mono className="w-10 text-right text-[28px] text-muted">{i + 1}</Mono>
              <Mono className="w-24 text-3xl font-bold text-cyan">{t.id}</Mono>
              <span className="min-w-0 flex-1 truncate text-3xl font-medium">{t.name}</span>
              <Mono className="w-28 text-[22px] text-muted">Z{t.zone}{t.status === 'ejected' ? ' · out' : ''}</Mono>
              <div className="h-3.5 w-44 shrink-0 overflow-hidden rounded-full bg-line"><div className="h-full bg-cyan" style={{ width: `${Math.max(2, (t.total / top) * 100)}%` }} /></div>
              <Mono className="w-24 text-right text-[32px] font-bold">{Math.round(t.total)}</Mono>
            </div>
          ))}
        </section>
      </div>
      <footer className="flex gap-4">
        {zones.map(([z, list]) => (
          <div key={z} className="min-w-0 flex-1 rounded-2xl border border-line bg-panel px-5 py-3">
            <div className="text-[22px] text-muted">Zone {z}</div>
            <div className="mt-0.5 text-3xl font-bold"><Mono className="text-cyan">{list[0]?.id}</Mono> leads</div>
            <div className="text-[22px] text-muted">{Math.round(list[0]?.total || 0)} points</div>
          </div>
        ))}
      </footer>
    </>
  )
}

// ----------------------------------------------------------------------------------------------- finale
const ROLE = { impostor: ['#FF6B7A', '#3A1420', 'IMPOSTOR'], detective: ['#A99BFF', '#17223D', 'DETECTIVE'], crewmate: ['#4FE3A1', '#0F2A22', 'CREW'] }
const STEP = 0.32
const REPLAY_SECONDS = 10

function Finale({ data, now }) {
  const f = data.finale
  const t = now - f.started_at
  const teams = f.teams
  const revealEnd = teams.length * STEP + 2.5
  const zones = Object.keys(f.replay).sort()
  const replayEnd = revealEnd + Math.max(1, zones.length) * REPLAY_SECONDS
  const stage = t < revealEnd ? 'reveal' : t < replayEnd ? 'replay' : 'results'
  return (
    <>
      <header className="flex items-center gap-6">
        <Badge size={64} />
        <h1 className="m-0 font-display text-[52px] font-bold tracking-tight">{stage === 'reveal' ? 'The roles' : stage === 'replay' ? 'The sabotage, replayed' : 'The results'}</h1>
      </header>
      {stage === 'reveal' && <RevealWall teams={teams} t={t} />}
      {stage === 'replay' && <Replay f={f} zone={zones[Math.min(zones.length - 1, Math.floor((t - revealEnd) / REPLAY_SECONDS))]} />}
      {stage === 'results' && <Results r={f.results} teams={teams} />}
    </>
  )
}

function RevealWall({ teams, t }) {
  const zones = [...new Set(teams.map((x) => x.zone))].sort((x, y) => x - y)
  const sizes = zones.map((z) => teams.filter((x) => x.zone === z).length)
  const biggest = Math.max(1, ...sizes)
  // Three-line cards fit about seven teams a zone on the 1080-pixel stage. Beyond that each team is one row and the
  // rows share the height that is left, so 14 a zone (70 teams in five zones) fits, and 20 a zone still does.
  const dense = biggest > 7
  const cols = zones.length >= 4 ? 1 : zones.length === 3 ? 2 : zones.length === 2 ? 3 : 4
  const [idSize, nameSize, roleSize] = biggest <= 14 ? [24, 18, 16] : biggest <= 18 ? [20, 16, 14] : [17, 13, 12]
  const showName = zones.length <= 6
  return (
    <div className={`grid flex-1 gap-6 ${dense ? 'min-h-0' : 'content-start'}`} style={{ gridTemplateColumns: `repeat(${Math.max(1, Math.min(zones.length, 8))}, minmax(0, 1fr))` }}>
      {zones.map((z) => (
        <div key={z} className={`flex min-w-0 flex-col gap-2 ${dense ? 'min-h-0' : ''}`}>
          <div className="text-2xl font-semibold uppercase tracking-widest text-muted">Zone {z}</div>
          <div className={dense ? 'grid min-h-0 flex-1 gap-1.5' : 'grid gap-2'}
            style={dense ? { gridTemplateRows: `repeat(${biggest}, minmax(0, 1fr))`, gridTemplateColumns: 'minmax(0, 1fr)' } : { gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
            {teams.filter((x) => x.zone === z).map((team) => {
              const shown = t > teams.indexOf(team) * STEP
              const [color, bg, name] = ROLE[team.role] || ROLE.crewmate
              const out = team.status === 'ejected' ? ` · R${team.ejected_round}` : ''
              if (dense) {
                return shown ? (
                  <div key={team.id} className="flip-in flex min-h-0 min-w-0 items-center gap-3 overflow-hidden rounded-lg border-2 px-3" style={{ borderColor: color, background: bg }}>
                    <Mono className="font-bold" style={{ fontSize: idSize }}>{team.id}</Mono>
                    {showName && <span className="min-w-0 flex-1 truncate text-muted" style={{ fontSize: nameSize }}>{team.name}</span>}
                    <span className={`shrink-0 whitespace-nowrap font-bold tracking-wider ${showName ? '' : 'ml-auto'}`} style={{ color, fontSize: roleSize }}>{name}{out}</span>
                  </div>
                ) : (
                  <div key={team.id} className="flex min-h-0 items-center rounded-lg border border-line bg-panel px-3"><Mono className="text-muted" style={{ fontSize: idSize }}>{team.id}</Mono></div>
                )
              }
              return shown ? (
                <div key={team.id} className="flip-in flex flex-col gap-1 rounded-xl border-2 px-4 py-3" style={{ borderColor: color, background: bg }}>
                  <Mono className="text-3xl font-bold">{team.id}</Mono>
                  <span className="truncate text-xl text-muted">{team.name}</span>
                  <span className="text-xl font-bold tracking-wider" style={{ color }}>{name}{team.status === 'ejected' ? ` · out R${team.ejected_round}` : ''}</span>
                </div>
              ) : (
                <div key={team.id} className="flex flex-col gap-1 rounded-xl border border-line bg-panel px-4 py-3"><Mono className="text-3xl text-muted">{team.id}</Mono><span className="text-xl text-transparent">.</span><span className="text-xl text-transparent">.</span></div>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}

function Replay({ f, zone }) {
  const events = f.replay[zone] || []
  const tone = { minor: '#4FE3A1', major: '#FFC247', critical: '#FF6B7A', herring: '#9FB0D6' }
  const rounds = [1, 2, 3, 4, 5]
  return (
    <section className="flex flex-1 flex-col gap-3 overflow-hidden">
      <h2 className="m-0 font-display text-4xl font-bold">Zone {zone} <span className="text-2xl font-medium text-muted">every drop, with its author</span></h2>
      {events.length === 0 && <div className="text-3xl text-muted">No sabotage was dropped here. A very quiet zone.</div>}
      <div className="grid flex-1 gap-3 overflow-hidden" style={{ gridTemplateColumns: 'repeat(5, minmax(0, 1fr))' }}>
        {rounds.map((r) => {
          const list = events.filter((e) => e.round === r)
          return (
            <div key={r} className="flex min-w-0 flex-col gap-2 overflow-hidden rounded-2xl border border-line bg-panel p-3">
              <div className="font-mono text-xl font-bold text-muted">ROUND {r}</div>
              {list.length === 0 && <div className="text-xl text-muted">quiet</div>}
              {list.slice(0, list.length > 8 ? 10 : 8).map((e, i) => {
                const tight = list.length > 6
                const kind = e.kind === 'red_herring' ? 'herring' : e.kind === 'reactor' ? 'critical' : e.tier
                return (
                  <div key={i} className={`flip-in rounded-xl bg-panel2 px-3 ${tight ? 'py-1' : 'py-2'}`} style={{ animationDelay: `${(r * 8 + i) * 0.04}s` }}>
                    <div className="flex items-center justify-between gap-2"><Mono className="text-xl font-bold text-coral">{e.team}</Mono><Mono className="text-lg text-muted">{e.at}</Mono><span className="text-base font-bold uppercase" style={{ color: tone[kind] || '#9FB0D6' }}>{e.kind === 'reactor' ? 'meltdown' : kind}</span></div>
                    <div className={`mt-0.5 leading-snug ${tight ? 'text-[15px] leading-tight' : 'text-[19px]'}`}>{e.title}</div>
                  </div>
                )
              })}
              {list.length > 10 && <div className="text-lg text-muted">+{list.length - 10} more</div>}
            </div>
          )
        })}
      </div>
    </section>
  )
}

function Results({ r, teams }) {
  const nameOf = (id) => teams.find((t) => t.id === id)?.name || id
  const slot = { 'impostor:1': 'Top Impostor', 'impostor:2': 'Second Impostor', 'crew:1': 'Top Crewmate', 'crew:2': 'Second Crewmate', 'crew:3': 'Third Crewmate' }
  return (
    <div className="flex flex-1 flex-col gap-6">
      <div className="text-3xl text-muted">Impostors still active: <Mono className="font-bold text-ink">{r.impostors_active} of {r.impostors_total}</Mono> (S = {Math.round(r.survival_share * 100)}%)</div>
      <div className="grid flex-1 grid-cols-3 gap-6">
        {r.prizes.map((p) => (
          <div key={p.place} className="flip-in flex flex-col justify-center gap-3 rounded-3xl border-2 px-8 py-6" style={{ borderColor: ['#FFC247', '#BFD0F5', '#E0A070'][p.place - 1], background: '#111A30', animationDelay: `${(3 - p.place) * 0.8}s` }}>
            <div className="text-3xl font-semibold uppercase tracking-widest text-muted">{p.place === 1 ? '1st' : p.place === 2 ? '2nd' : '3rd'} · {slot[p.slot]}</div>
            <Mono className="text-[84px] font-bold leading-none text-cyan">{p.team || '-'}</Mono>
            <div className="text-4xl font-medium">{p.team ? nameOf(p.team) : ''}</div>
            <div className="text-4xl font-bold text-amber">₹{p.amount.toLocaleString('en-IN')}</div>
          </div>
        ))}
      </div>
      <div className="text-2xl text-muted">Best Detective: <Mono className="font-bold text-violet">{r.best_detective || '-'}</Mono> · Zone winners: {Object.entries(r.zone_winners).map(([z, id]) => `Z${z} ${id}`).join(' · ')}</div>
    </div>
  )
}
