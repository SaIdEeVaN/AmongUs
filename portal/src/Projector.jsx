import { useEffect, useState } from 'react'
import { mmss, noteServerTime, roundTime, useLive, useNow } from './api.js'
import { Badge, Mono } from './ui.jsx'
import { Crew } from './crew.jsx'
import { PodiumScene, Scene } from './art.jsx'
import { MODULES } from './mission/parts.jsx'
import ShipMap from './ShipMap.jsx'

// [label, fill, text colour]: the phase pill is a lit console button
const PHASE = {
  live: ['Live: hands on keyboards', '#4ae26e', '#05260f'], clue: ['Clue reveal', '#8be6f7', '#06222b'], discussion: ['Discussion', '#ffd23f', '#2b2204'],
  voting: ['Voting is open', '#ffd23f', '#2b2204'], resolution: ['Resolution', '#b9a3ff', '#1a0f40'], ended: ['Round over', '#3d496b', '#f5f8ff'],
  setup: ['Waiting for the MC', '#3d496b', '#f5f8ff'], break: ['Break', '#3d496b', '#f5f8ff'], finished: ['Event finished', '#b9a3ff', '#1a0f40'],
}
const MILESTONES = [['hard_stop', 'Hands off in'], ['discussion_at', 'Discussion in'], ['voting_at', 'Voting opens in'], ['voting_lock', 'Votes lock in'], ['round_seconds', 'Round ends in']]
const MEDAL = ['#ffd23f', '#d5deee', '#e08f4f']

/** A 1920x1080 stage scaled to whatever screen the projector is. The page's starfield shows around it. */
function Stage({ children, scene = null }) {
  const [scale, setScale] = useState(1)
  useEffect(() => {
    const fit = () => setScale(Math.min(window.innerWidth / 1920, window.innerHeight / 1080))
    fit(); window.addEventListener('resize', fit); return () => window.removeEventListener('resize', fit)
  }, [])
  return (
    <div style={{ width: '100vw', height: '100vh', overflow: 'hidden' }}>
      {scene}
      <div style={{ width: 1920, height: 1080, transform: `scale(${scale})`, transformOrigin: 'top left' }} className="relative box-border flex flex-col gap-6 overflow-hidden px-16 py-10 text-ink">{children}</div>
    </div>
  )
}

export default function Projector() {
  const { data, error } = useLive('/api/projector', { interval: 1500, kind: 'public' })
  const now = useNow(200)
  useEffect(() => { if (data) noteServerTime(data.now) }, [data])
  if (!data) return <Stage scene={<Scene variant="deck" blur />}><div className="outlined m-auto text-5xl">{error ? error.message : 'Connecting to the ship…'}</div></Stage>
  const lost = error && <div role="status" className="absolute bottom-2 left-1/2 -translate-x-1/2 rounded-full bg-[#392b0e] px-6 py-1 text-2xl font-bold text-[#ffdf89]">Connection lost. Showing the last update.</div>
  if (data.finale) return <Stage scene={<PodiumScene />}><Finale data={data} now={now} />{lost}</Stage>
  return <Stage scene={<Scene variant={data.reactor.length > 0 ? 'meeting' : 'bridge'} dim />}><Main data={data} now={now} />{lost}</Stage>
}

function Main({ data, now }) {
  const ev = data.event
  const rt = roundTime(ev, now)
  const phase = ev.status === 'running' ? ev.phase : ev.status
  const [label, fill, ink] = PHASE[phase] || PHASE.setup
  const next = ev.status === 'running' ? MILESTONES.map(([k, text]) => [ev[k], text]).find(([t]) => t > rt) : null
  const big = ev.status === 'running' ? (phase === 'live' ? mmss(rt) : mmss(next ? next[0] - rt : 0)) : '--:--'
  const bigLabel = ev.status === 'running' ? (phase === 'live' ? 'Round time' : next?.[1] || 'Round ends in') : ev.status === 'finished' ? 'All rounds played' : ev.round ? 'Waiting for the next round' : 'The clock has not started'
  const nextDrop = ev.status === 'running' && phase === 'live' ? (ev.windows || []).find((w) => w > rt) : null
  const alarm = data.reactor.length > 0
  const compact = alarm || !!ev.notice
  const zones = Object.entries(data.roster)
  const biggest = Math.max(1, ...zones.map(([, list]) => list.length))
  const across = zones.length === 1 && biggest > 4 ? 2 : 1  // one zone: the list spreads instead of running down one side
  const down = Math.ceil(biggest / across)
  const soonest = alarm ? Math.min(...data.reactor.map((r) => r.ends_rt)) : 0
  const ticks = [...ev.windows, ev.hard_stop]
  return (
    <>
      {alarm && <div className="red-flash" aria-hidden="true" />}
      <header className="flex items-center justify-between">
        <div className="flex items-center gap-6">
          <Badge size={80} />
          <div>
            <h1 className="outlined m-0 text-[56px] leading-none">{ev.round ? `Round ${ev.round}: ${ev.title}` : 'Among Us Live'}</h1>
            <div className="mt-2.5 text-2xl font-bold text-muted">Among Us Live · Orbit Mart{data.demo ? ' · showcase' : ''}</div>
          </div>
        </div>
        <span className="rounded-full border-4 border-outline px-8 py-3 font-display text-[28px] font-semibold uppercase tracking-wider shadow-[0_5px_0_#04050c]" style={{ background: fill, color: ink }}>{label}{ev.paused ? ' · paused' : ''}</span>
      </header>
      {ev.notice && <div className="hull hull-gold px-8 py-3 font-display text-3xl font-semibold text-[#ffe074]">{ev.notice}</div>}
      {alarm && (
        <section aria-label="Reactor alert" className="hull hull-alarm alarm relative flex items-center gap-7 overflow-hidden px-10 py-5">
          <div className="hazard-red absolute inset-x-0 top-0 h-3" /><div className="hazard-red absolute inset-x-0 bottom-0 h-3" />
          <svg width="64" height="64" viewBox="0 0 24 24" fill="#ffd23f" stroke="#04050c" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3 2.5 20h19L12 3Z" /><path d="M12 10v4M12 17.2v.01" stroke="#04050c" strokeWidth="2.2" /></svg>
          <div className="outlined flex-1 text-[46px] leading-tight">
            REACTOR MELTDOWN · {data.reactor.length === 1 ? 'ZONE' : 'ZONES'} {data.reactor.map((r) => r.zone).join(' · ')}
            {data.reactor.some((r) => r.count > 1) && <span className="ml-4 text-[30px] text-[#ffb0b0]">×{Math.max(...data.reactor.map((r) => r.count))} at once</span>}
          </div>
          <div className="screen px-6 py-1"><Mono className="text-[72px] font-bold leading-none text-[#ff6b6b]">{mmss(soonest - rt)}</Mono></div>
        </section>
      )}
      <div className="flex min-h-0 flex-1 gap-10">
        <section aria-label="Round clock" className="flex min-w-0 flex-col justify-center gap-5" style={{ flex: '0 0 820px' }}>
          <div className="screen px-10 py-6">
            <div className="text-[26px] font-extrabold uppercase tracking-widest text-muted">{bigLabel}</div>
            <Mono className={`${compact ? 'text-[150px]' : 'text-[210px]'} block font-bold leading-[.95] tracking-tight text-[#c4f6ff]`} style={{ textShadow: '0 0 30px rgba(139,230,247,.5)' }}>{big}</Mono>
          </div>
          {ev.status === 'running' && (
            <div>
              <div className="taskbar relative" style={{ height: 32 }}>
                <i style={{ width: `${(rt / ev.round_seconds) * 100}%` }} />
                {ticks.map((t) => <b key={t} className="absolute inset-y-0 w-[4px] bg-outline" style={{ left: `${(t / ev.round_seconds) * 100}%` }} />)}
              </div>
              <div className="relative h-10 font-mono text-2xl font-bold text-muted">
                {[[0, '00'], ...ev.windows.map((w) => [w, String(w / 60).padStart(2, '0')]), [ev.hard_stop, '22 stop'], [ev.round_seconds, '30']].map(([s, l]) => (
                  <span key={l} className={`absolute top-2 ${s === ev.hard_stop ? 'text-amber' : ''}`} style={{ left: `${(s / ev.round_seconds) * 100}%`, transform: s === 0 ? 'none' : s === ev.round_seconds ? 'translateX(-100%)' : 'translateX(-50%)' }}>{l}</span>))}
              </div>
            </div>
          )}
          {nextDrop && <div className="text-3xl font-bold text-muted">Next patch drop in <Mono className="font-bold text-cyan">{mmss(nextDrop - rt)}</Mono></div>}
          {data.chaos && (
            <div className="hull hull-gold relative overflow-hidden px-7 pb-3 pt-6">
              <div className="hazard absolute inset-x-0 top-0 h-3" />
              <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
                <span className="whitespace-nowrap text-[22px] font-extrabold uppercase tracking-wider text-amber">Chaos card</span>
                <span className="outlined whitespace-nowrap text-4xl">{data.chaos.text.split(':')[0]}</span>
                <span className="min-w-0 flex-1 text-[24px] font-bold leading-snug text-[#f1e2ad]">{data.chaos.text.split(':').slice(1).join(':').trim()}</span>
              </div>
            </div>
          )}
        </section>
        <section aria-label="Teams still in" className="hull flex min-w-0 flex-1 flex-col gap-3 px-9 py-6">
          <div className="flex items-center justify-between"><h2 className="outlined m-0 text-[44px]">Who is still in</h2><span className="chip bg-hull2 text-xl">{data.teams} teams · {data.ejected} {data.ejected === 1 ? 'ghost' : 'ghosts'}</span></div>
          {zones.length === 0 && <div className="m-auto text-3xl text-muted">Teams appear once the zones are drawn.</div>}
          <div className="grid min-h-0 flex-1 gap-3" style={{ gridTemplateColumns: `repeat(${Math.max(1, zones.length)}, minmax(0, 1fr))` }}>
            {zones.map(([z, list]) => (
              <div key={z} className="flex min-h-0 min-w-0 flex-col">
                <div className="text-[20px] font-extrabold uppercase tracking-widest text-muted">Zone {z}</div>
                <div className="grid min-h-0 flex-1 content-start gap-x-3" style={{ gridAutoFlow: 'column', gridTemplateColumns: `repeat(${across}, minmax(0, 1fr))`, gridTemplateRows: `repeat(${down}, minmax(0, ${across > 1 ? '92px' : '1fr'}))` }}>
                  {list.map((t) => {
                    const out = t.status !== 'active'
                    return (
                      <div key={t.id} className={`flex min-h-0 min-w-0 items-center gap-2 overflow-hidden ${across > 1 ? 'my-0.5 rounded-xl border-[3px] border-outline bg-black/30 px-3' : ''} ${out ? 'opacity-50' : ''}`}>
                        {across > 1 && <Crew id={t.id} size={40} out={out} />}
                        <Mono className={`shrink-0 text-[20px] font-bold ${out ? 'line-through' : 'text-cyan'}`}>{t.id}</Mono>
                        <span className="min-w-0 flex-1 truncate font-display text-[19px] font-medium leading-tight">{t.name}</span>
                        {out && <span className="shrink-0 text-[16px] font-bold text-coral">out</span>}
                      </div>
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </>
  )
}

// ----------------------------------------------------------------------------------------------- finale
// role: [rim colour, tile fill, label]
const ROLE = { impostor: ['#ff5252', '#4a1019', 'IMPOSTOR'], detective: ['#b9a3ff', '#2c2460', 'DETECTIVE'], crewmate: ['#4ae26e', '#154a2c', 'CREW'] }
const STEP = 0.32  // these timings are mirrored in server/amongus/views.py, which keeps phones behind the reveal
const REPLAY_SECONDS = 10

function Finale({ data, now }) {
  const f = data.finale
  const t = (f.paused_at || now) - f.started_at  // stands still while the MC holds it
  const teams = f.teams
  const revealEnd = teams.length * STEP + 2.5
  const zones = Object.keys(f.replay).sort()
  const replayEnd = revealEnd + Math.max(1, zones.length) * REPLAY_SECONDS
  const stage = t < revealEnd ? 'reveal' : t < replayEnd ? 'replay' : 'results'
  return (
    <>
      <header className="flex items-center gap-6">
        <Badge size={72} />
        <h1 className="outlined m-0 text-[58px] leading-none">{stage === 'reveal' ? 'The roles' : stage === 'replay' ? 'The sabotage, replayed' : 'The results'}</h1>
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
  // Cards with an avatar, code, name and role fit about seven teams a zone on the 1080-pixel stage. Beyond that each team
  // is one row sharing the height that is left, so 14 a zone (70 teams in five zones) fits, and 20 a zone still does.
  const dense = biggest > 7
  const cols = zones.length >= 4 ? 1 : zones.length === 3 ? 2 : zones.length === 2 ? 3 : 4
  const [idSize, nameSize, roleSize] = biggest <= 14 ? [24, 18, 16] : biggest <= 18 ? [20, 16, 14] : [17, 13, 12]
  const avatar = dense ? Math.max(24, Math.min(44, Math.floor(790 / biggest) - 12)) : 64
  const showName = zones.length <= 6
  return (
    <div className={`grid flex-1 gap-6 ${dense ? 'min-h-0' : 'content-start'}`} style={{ gridTemplateColumns: `repeat(${Math.max(1, Math.min(zones.length, 8))}, minmax(0, 1fr))` }}>
      {zones.map((z) => (
        <div key={z} className={`flex min-w-0 flex-col gap-2 ${dense ? 'min-h-0' : ''}`}>
          <div className="outlined text-[26px] uppercase tracking-widest">Zone {z}</div>
          <div className={dense ? 'grid min-h-0 flex-1 gap-2' : 'grid gap-3'}
            style={dense ? { gridTemplateRows: `repeat(${biggest}, minmax(0, 1fr))`, gridTemplateColumns: 'minmax(0, 1fr)' } : { gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
            {teams.filter((x) => x.zone === z).map((team) => {
              const shown = t > teams.indexOf(team) * STEP
              const [rim, fill, name] = ROLE[team.role] || ROLE.crewmate
              const out = team.status !== 'active'
              const tag = `${name}${team.status === 'withdrawn' ? ' · LEFT' : out ? ` · R${team.ejected_round}` : ''}`
              const tile = { background: shown ? fill : '#171d30', boxShadow: shown ? `inset 0 0 0 3px ${rim}, 0 4px 0 #04050c` : '0 4px 0 #04050c' }
              if (dense) {
                return (
                  <div key={team.id} className={`${shown ? 'flip-in' : ''} flex min-h-0 min-w-0 items-center gap-3 overflow-hidden rounded-[14px] border-[3px] border-outline px-2`} style={tile}>
                    <span className={shown ? 'pop shrink-0' : 'shrink-0 opacity-35'}><Crew id={team.id} size={avatar} out={shown && out} /></span>
                    <Mono className={`font-bold ${shown ? '' : 'text-muted'}`} style={{ fontSize: idSize }}>{team.id}</Mono>
                    {shown && showName && <span className="min-w-0 flex-1 truncate font-display text-muted" style={{ fontSize: nameSize }}>{team.name}</span>}
                    {shown && <span className={`shrink-0 whitespace-nowrap font-display font-semibold tracking-wider ${showName ? '' : 'ml-auto'}`} style={{ color: rim, fontSize: roleSize }}>{tag}</span>}
                  </div>
                )
              }
              return (
                <div key={team.id} className={`${shown ? 'flip-in' : ''} flex items-center gap-4 rounded-[18px] border-[3px] border-outline px-4 py-3`} style={tile}>
                  <span className={shown ? 'pop shrink-0' : 'shrink-0 opacity-35'}><Crew id={team.id} size={avatar} out={shown && out} /></span>
                  <div className="min-w-0">
                    <Mono className={`block text-3xl font-bold ${shown ? '' : 'text-muted'}`}>{team.id}</Mono>
                    {shown && <span className="block truncate font-display text-xl text-muted">{team.name}</span>}
                    {shown && <span className="block font-display text-xl font-semibold tracking-wider" style={{ color: rim }}>{tag}</span>}
                  </div>
                </div>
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
  const tone = { minor: '#4ae26e', major: '#ffd23f', critical: '#ff6262', herring: '#b3bfdc' }
  const rounds = [1, 2, 3, 4, 5]
  const hit = Object.fromEntries(MODULES.map((m) => [m, events.filter((e) => e.module.split(' + ').includes(m))]))
  const rooms = Object.fromEntries(MODULES.map((m) => [m, { label: hit[m].length ? `${hit[m].length} drop${hit[m].length > 1 ? 's' : ''}` : 'quiet', pins: [...new Set(hit[m].map((e) => `R${e.round}`))] }]))
  return (
    <section className="flex flex-1 flex-col gap-3 overflow-hidden">
      <h2 className="outlined m-0 text-5xl">{zone ? `Zone ${zone}` : 'Every zone'} <span className="font-sans text-2xl font-bold text-muted" style={{ textShadow: 'none' }}>every drop, with its author</span></h2>
      {events.length === 0 && <div className="text-3xl font-bold text-muted">No sabotage was dropped {zone ? 'here. A very quiet zone.' : 'in any zone.'}</div>}
      <div className="grid min-h-0 flex-1 gap-4 overflow-hidden" style={{ gridTemplateColumns: 'minmax(0, 1.45fr) repeat(5, minmax(0, 1fr))' }}>
        <ShipMap name="Rooms that were hit" rooms={rooms} lit={MODULES.filter((m) => hit[m].length)} className="max-h-full self-start" />
        {rounds.map((r) => {
          const list = events.filter((e) => e.round === r)
          return (
            <div key={r} className="hull flex min-w-0 flex-col gap-2 overflow-hidden px-3 pb-4 pt-7">
              <div className="outlined text-2xl">ROUND {r}</div>
              {list.length === 0 && <div className="text-xl font-bold text-muted">quiet</div>}
              {list.slice(0, list.length > 8 ? 10 : 8).map((e, i) => {
                const tight = list.length > 6
                const kind = e.kind === 'red_herring' ? 'herring' : e.kind === 'reactor' ? 'critical' : e.tier
                return (
                  <div key={i} className={`flip-in rounded-[14px] border-[3px] border-outline bg-[#171d30] px-3 ${tight ? 'py-1' : 'py-2'}`} style={{ animationDelay: `${(r * 8 + i) * 0.04}s`, boxShadow: `inset 5px 0 0 ${tone[kind] || '#b3bfdc'}` }}>
                    <div className="flex items-center justify-between gap-2 pl-1.5"><span className="flex items-center gap-1.5"><Crew id={e.team} size={tight ? 24 : 30} /><Mono className="text-xl font-bold">{e.team}</Mono></span><Mono className="text-lg font-bold text-muted">{e.at}</Mono><span className="font-display text-base font-semibold uppercase" style={{ color: tone[kind] || '#b3bfdc' }}>{e.kind === 'reactor' ? 'meltdown' : kind}</span></div>
                    <div className={`mt-0.5 pl-1.5 font-bold leading-snug ${tight ? 'text-[15px] leading-tight' : 'text-[19px]'}`}>{e.title}</div>
                  </div>
                )
              })}
              {list.length > 10 && <div className="text-lg font-bold text-muted">+{list.length - 10} more</div>}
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
  const place = ['1st', '2nd', '3rd']
  const stand = [r.prizes[1], r.prizes[0], r.prizes[2]].filter(Boolean) // 2nd, 1st, 3rd: first place stands in the middle, and tallest
  return (
    <div className="flex flex-1 flex-col gap-6">
      <div className="flex items-center gap-5 text-3xl font-bold text-muted">
        <span>Impostors still active</span>
        <div className="taskbar w-80" style={{ height: 30 }}><i style={{ width: `${Math.round(r.survival_share * 100)}%`, background: 'linear-gradient(180deg, #ff8a8a, #e03232)' }} /></div>
        <Mono className="font-bold text-ink">{r.impostors_active} of {r.impostors_total}</Mono><span>({Math.round(r.survival_share * 100)}%)</span>
      </div>
      <div className="grid flex-1 grid-cols-3 items-end gap-8 pb-2">
        {stand.map((p) => {
          const first = p.place === 1
          return (
            <div key={p.place} className={`hull flip-in relative flex flex-col items-center gap-2 px-8 text-center ${first ? 'pb-12 pt-12' : 'pb-8 pt-10'}`}
              style={{ animationDelay: `${(3 - p.place) * 0.8}s`, boxShadow: `0 8px 0 #04050c, inset 0 0 0 4px ${MEDAL[p.place - 1]}` }}>
              <span className="absolute -top-8 left-1/2 grid h-16 w-16 -translate-x-1/2 place-items-center rounded-full border-4 border-outline font-display text-4xl font-bold text-[#1b1405]" style={{ background: MEDAL[p.place - 1], boxShadow: '0 4px 0 #04050c' }}>{p.place}</span>
              <div className="font-display text-[28px] font-semibold uppercase tracking-widest text-muted">{place[p.place - 1]} · {slot[p.slot]}</div>
              {p.team ? <Crew id={p.team} size={first ? 210 : 150} ring={MEDAL[p.place - 1]} /> : <div className="h-[150px]" />}
              <Mono className={`${first ? 'text-[92px]' : 'text-[72px]'} font-bold leading-none`}>{p.team || '-'}</Mono>
              <div className="font-display text-[34px] font-medium leading-tight">{p.team ? nameOf(p.team) : ''}</div>
              {p.tie && <div className="rounded-lg bg-amber px-4 py-1 font-display text-2xl font-bold text-[#2b1d00]">Tie: judges decide</div>}
              <div className={`outlined ${first ? 'text-[72px]' : 'text-[56px]'} text-[#ffd23f]`}>₹{p.amount.toLocaleString('en-IN')}</div>
            </div>
          )
        })}
      </div>
      <div className="text-2xl font-bold text-muted">Best Detective: <Mono className="font-bold text-violet">{r.best_detective || '-'}</Mono> · Zone winners: {Object.entries(r.zone_winners).map(([z, id]) => `Z${z} ${id}`).join(' · ')}</div>
    </div>
  )
}
