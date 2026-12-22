import { Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Link, navigate } from './router.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { mmss, useLive, useNow } from './api.js'

const BRIEFING = [
  ['shield', 'Keep your role private from the desks around you.'],
  ['clock', 'You have 22 minutes to code each round. Then listen for the clue, discuss and vote.'],
  ['users', 'Ejection takes the most votes and at least a third of all valid votes. A tie ejects nobody.'],
]

function Countdown({ lobby }) {
  const now = useNow(500)
  const left = lobby.start_at ? lobby.start_at - now : null
  if (lobby.status === 'running') return <div className="digits mt-3 text-[2.6rem] leading-none">ROUND {lobby.round}</div>
  if (left == null) return <div className="title mt-3 text-4xl">{lobby.reveal_open ? 'Roles available' : 'Stand by'}</div>
  return <div className="digits mt-3 text-[3.2rem] leading-none" aria-live="off">{mmss(Math.max(0, left))}</div>
}

export default function Lobby({ state }) {
  const { data: lobby, error } = useLive('/api/lobby')
  if (!lobby) return <main className="p-8 text-muted">{error ? error.message : 'Opening the lobby…'}</main>
  const me = state.team
  const ready = lobby.roster.filter((r) => r.ready).length
  const total = lobby.roster.length
  const pct = total ? Math.round((ready / total) * 100) : 0
  const running = lobby.status === 'running'
  return (
    <>
      <Scene variant="lobby" />
      <main className="relative mx-auto w-full max-w-[1400px] px-4 pb-28 pt-6 md:pb-12">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h1 className="title text-5xl sm:text-6xl"><span className="skew">Game lobby</span></h1>
          <div className="flex min-w-0 items-center gap-2 rounded-xl border border-white/15 bg-ground/90 px-3 py-2 text-sm font-extrabold">
            <Mono className="text-cyan">{me.id}</Mono>
            <span className="truncate">{me.name}</span>
            {!!me.zone && <span className="shrink-0 border-l border-white/20 pl-2 text-muted">Zone {me.zone}</span>}
          </div>
        </div>
        <div className="lobby-grid">
          <aside>
            <section className="lobby-start hull hull-alarm flex flex-col items-center p-5 text-center" aria-label="Start">
              <div className="kicker !text-coral"><i className="mr-2 inline-block size-1.5 rounded-full bg-red" />{running ? 'In progress' : lobby.start_at ? 'Event starts in' : 'Before the round'}</div>
              <Countdown lobby={lobby} />
              <p className="m-0 mt-3 text-sm font-semibold text-[#f0c4c8]">
                {running ? 'Open the mission to start coding.' : lobby.start_at ? 'Be ready when the host starts the clock.' : lobby.reveal_open ? 'Check your role in private.' : 'Your role unlocks when the host opens the reveal.'}
              </p>
              <Crew id={me.id} size={96} className="my-4 bob hidden! lg:inline-grid!" />
              <div className="mt-4 w-full lg:mt-0">
                {running
                  ? <Link to="/mission" className="btn btn-primary flex w-full items-center justify-center gap-2 !min-h-12 no-underline">Go to the mission <Icon name="arrow" size={16} /></Link>
                  : <button type="button" disabled={!lobby.reveal_open} onClick={() => navigate('/role')} className="btn btn-primary flex w-full items-center justify-center gap-2 !min-h-12">Receive secret role <Icon name="arrow" size={16} /></button>}
                {lobby.status === 'setup' && <Link to="/practice" className="btn btn-outline flex w-full items-center justify-center gap-2 !min-h-12 no-underline">Warm up: practice round</Link>}
              </div>
            </section>

            <section className="lobby-tips hull p-5" aria-label="Zone briefing">
              <div className="kicker mb-3"><Icon name="book" size={13} className="mr-2 inline" />Zone briefing</div>
              <ul className="m-0 flex list-none flex-col gap-3 p-0 text-sm font-semibold text-muted">
                {BRIEFING.map(([icon, text]) => <li key={text} className="flex gap-3"><Icon name={icon} size={16} className="mt-0.5 text-cyan" /><span>{text}</span></li>)}
              </ul>
            </section>
          </aside>

          <section className="lobby-roster hull hull-cyan flex min-w-0 flex-col gap-4 p-4 sm:p-5" aria-label="Zone roster">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="m-0 font-display text-2xl font-bold uppercase tracking-wide">{lobby.zone ? <>Zone {lobby.zone} — {lobby.zone_name}</> : 'Waiting for a zone'}</h2>
                <p className="m-0 mt-1 text-sm font-semibold text-muted">{lobby.zone ? <>Moderator desk: <Mono className="text-ink">{lobby.moderator || 'to be named'}</Mono></> : 'The organisers place every team in a zone, balanced by skill tier, before the event.'}</p>
              </div>
              {lobby.zone && <Chip tone="cyan">{total} teams</Chip>}
            </div>
            {lobby.zone && (
              <div className="rounded-xl border border-white/10 bg-black/30 p-3">
                <div className="mb-2 flex justify-between text-[.68rem] font-extrabold uppercase tracking-[.14em]"><span className="text-ink">Teams ready</span><span className="text-cyan">{ready}/{total} ({pct}%)</span></div>
                <div className="taskbar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Zone readiness"><i style={{ width: `${pct}%` }} /></div>
                <p className="m-0 mt-2 text-xs font-semibold text-muted">Readiness reflects the latest workspace or laptop check.</p>
              </div>
            )}
            <ul className="m-0 lobby-teams grid list-none gap-2 p-0">
              {lobby.roster.map((t) => (
                <li key={t.id} className={`flex min-w-0 items-center gap-2 rounded-xl border px-2.5 py-3 ${t.you ? 'border-cyan/70 bg-cyan/10' : 'border-white/10 bg-black/25'}`}>
                  <Crew id={t.id} size={36} out={t.out} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1 text-xs font-extrabold">
                      <Mono className="text-cyan">{t.id}{t.you && ' · You'}</Mono>
                      <span className={t.out ? 'text-muted' : t.ready ? 'text-mint' : 'text-amber'}>{t.out ? 'Out' : t.ready ? 'Ready' : 'Waiting'}</span>
                    </div>
                    <div className="truncate text-[.95rem] font-extrabold" title={t.name}>{t.name}</div>
                    <div className="truncate text-xs font-bold text-muted">{t.members.join(' & ') || 'No names given'}</div>
                  </div>
                </li>
              ))}
            </ul>
          </section>

          <aside>
            <section className="lobby-squad hull p-4" aria-label="Your squad">
              <div className="kicker">Your squad</div>
              <div className="mt-3 flex items-center gap-3">
                <Crew id={me.id} size={56} className="bob" />
                <div className="min-w-0"><div className="truncate font-display text-xl font-bold">{lobby.squad.name}</div><div className="break-words text-xs font-bold text-muted">{lobby.squad.college}</div></div>
              </div>
              <ul className="m-0 mt-3 list-none divide-y divide-white/10 p-0 text-sm font-bold">
                {lobby.squad.members.map((name, index) => <li key={index} className="flex items-center gap-2 break-all py-1.5"><Icon name="user" size={14} className="text-muted" />{name}</li>)}
              </ul>
            </section>

            <section className="lobby-zones hull p-4" aria-label="Zones">
              <h2 className="m-0 mb-3 font-display text-[.72rem] font-bold uppercase tracking-[.16em] text-cyan"><Icon name="flag" size={13} className="mr-2 inline text-red" />Zones</h2>
              <ul className="m-0 flex list-none flex-col gap-2 p-0">
                {lobby.zones.map((z) => {
                  const mine = z.zone === lobby.zone
                  return (
                    <li key={z.zone} className={`flex items-center justify-between rounded-lg border px-3 py-2.5 text-sm font-extrabold ${mine ? 'border-cyan/50 bg-cyan/10 text-cyan' : 'border-white/10 bg-black/30 text-ink'}`}>
                      <span>Zone {z.zone}<span className={`ml-2 text-xs font-bold ${mine ? 'text-ink' : 'text-muted'}`}>{z.name}</span></span>
                      <span className={`text-[.68rem] uppercase tracking-wider ${mine ? 'text-cyan' : 'text-muted'}`}>{z.teams} teams</span>
                    </li>
                  )
                })}
                {lobby.zones.length === 0 && <li className="rounded-lg border border-white/10 bg-black/30 px-3 py-3 text-sm font-semibold text-muted">Zones are assigned at check-in. {lobby.registered} teams are registered.</li>}
              </ul>
            </section>
          </aside>
        </div>
      </main>
    </>
  )
}
