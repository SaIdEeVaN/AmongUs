import { Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Link, navigate } from './router.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { mmss, serverNow, useLive, useNow } from './api.js'

const BRIEFING = [
  ['shield', 'Keep your role private from the desks around you.'],
  ['clock', 'Five rounds. Each: 22 minutes of code, a 3-minute clue, 2.5 minutes of talk, 1.5 minutes to vote.'],
  ['users', 'Your moderator reads the clue. You decide who is ejected: the most votes, and at least a third of them.'],
]

function Countdown({ lobby }) {
  const now = useNow(500)
  const left = lobby.start_at ? lobby.start_at - now : null
  if (lobby.status === 'running') return <div className="digits mt-3 text-[2.6rem] leading-none">ROUND {lobby.round}</div>
  if (left == null) return <div className="digits mt-3 text-[2.6rem] leading-none">--:--</div>
  return <div className="digits mt-3 text-[3.2rem] leading-none" aria-live="off">{mmss(Math.max(0, left))}</div>
}

export default function Lobby({ state }) {
  const { data: lobby, error } = useLive('/api/lobby')
  if (!lobby) return <main className="p-8 text-muted">{error ? error.message : 'Opening the lobby…'}</main>
  const me = state?.team
  const ready = lobby.roster.filter((r) => r.ready).length
  const total = lobby.roster.length
  const pct = total ? Math.round((ready / total) * 100) : 0
  const running = lobby.status === 'running'
  return (
    <>
      <Scene variant="lobby" />
      <main className="relative mx-auto w-full max-w-[1400px] px-4 pb-28 pt-6 md:pb-12">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div><div className="kicker">Screen 04 · Zone allocation &amp; dropship bay</div><h1 className="title mt-1 text-6xl"><span className="skew">GAME LOBBY</span></h1></div>
          <div className="flex flex-wrap items-center gap-2">
            <Chip className="!normal-case !tracking-normal text-muted">Logged in as <b className="ml-1 text-ink">{me?.id} · {me?.name}</b>{me?.zone ? <span className="ml-1">(Zone {me.zone})</span> : null}</Chip>
            <span className="inline-flex items-center gap-2 rounded-[10px] border border-cyan/70 px-4 py-2 font-display text-xs font-bold uppercase tracking-[.14em] text-cyan"><Icon name="checkCircle" size={14} />Status: {running ? 'In round' : 'Ready'}</span>
          </div>
        </div>

        <div className="grid gap-5 lg:grid-cols-[17rem_1fr_21rem]">
          <aside className="flex flex-col gap-5">
            <section className="hull p-4" aria-label="Zones">
              <h2 className="m-0 mb-3 font-display text-[.72rem] font-bold uppercase tracking-[.16em] text-cyan"><Icon name="flag" size={13} className="mr-2 inline text-red" />Zones</h2>
              <ul className="m-0 flex list-none flex-col gap-2 p-0">
                {lobby.zones.map((z) => {
                  const mine = z.zone === lobby.zone
                  return (
                    <li key={z.zone} className={`flex items-center justify-between rounded-lg border px-3 py-2.5 text-sm font-extrabold ${mine ? 'border-red/70 bg-gradient-to-b from-[#ff5148] to-[#dd232e] text-white shadow-[0_0_18px_rgba(255,59,59,.3)]' : 'border-white/10 bg-black/30 text-ink'}`}>
                      <span>Zone {z.zone}<span className={`ml-2 text-xs font-bold ${mine ? 'text-white/80' : 'text-muted'}`}>{z.name}</span></span>
                      <span className={`text-[.68rem] uppercase tracking-wider ${mine ? 'text-white/90' : 'text-muted'}`}>{z.teams} teams</span>
                    </li>
                  )
                })}
                {lobby.zones.length === 0 && <li className="rounded-lg border border-white/10 bg-black/30 px-3 py-3 text-sm font-semibold text-muted">Zones are assigned at check-in. {lobby.registered} teams are registered.</li>}
              </ul>
            </section>
            <section className="hull hull-cyan p-4" aria-label="Your squad">
              <div className="kicker">Your squad</div>
              <div className="mt-3 flex items-center gap-3">
                <Crew id={me?.id} size={56} className="bob" />
                <div className="min-w-0"><div className="truncate font-display text-xl font-bold">{lobby.squad.name}</div><div className="text-xs font-bold text-muted">{lobby.squad.college || 'No college given'}</div></div>
              </div>
              <ul className="m-0 mt-3 list-none divide-y divide-white/10 p-0 text-sm font-bold">
                {lobby.squad.members.map((m) => <li key={m} className="flex justify-between py-1.5"><span>{m}</span><span className="text-cyan">@{m.toLowerCase()}</span></li>)}
              </ul>
            </section>
          </aside>

          <section className="hull hull-cyan flex min-w-0 flex-col gap-4 p-5" aria-label="Zone roster">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="m-0 font-display text-2xl font-bold uppercase tracking-wide">{lobby.zone ? <>Zone {lobby.zone} — {lobby.zone_name}</> : 'Waiting for a zone'}</h2>
                <p className="m-0 mt-1 text-sm font-semibold text-muted">{lobby.zone ? <>Moderator desk: <Mono className="text-ink">{lobby.moderator || 'to be named'}</Mono> · {ready} / {total} ready</> : 'The organisers place every team in a zone, balanced by skill tier, before the event.'}</p>
              </div>
              {lobby.zone && <Chip tone="cyan">{total} / {total} teams</Chip>}
            </div>
            {lobby.zone && (
              <div className="rounded-xl border border-white/10 bg-black/30 p-3">
                <div className="mb-2 flex justify-between text-[.68rem] font-extrabold uppercase tracking-[.14em]"><span className="text-ink">Zone {lobby.zone} readiness</span><span className="text-cyan">{ready}/{total} ({pct}%)</span></div>
                <div className="taskbar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Zone readiness"><i style={{ width: `${pct}%` }} /></div>
                <p className="m-0 mt-2 text-xs font-semibold text-muted">Ready means <Mono>ship doctor</Mono> passed on the team's laptop.</p>
              </div>
            )}
            <ul className="m-0 grid max-h-[34rem] list-none grid-cols-1 gap-2.5 overflow-y-auto p-0 pr-1 sm:grid-cols-2">
              {lobby.roster.map((t) => (
                <li key={t.id} className={`flex items-center gap-3 rounded-xl border p-3 ${t.you ? 'border-cyan/70 bg-cyan/10' : 'border-white/10 bg-black/25'}`}>
                  <Crew id={t.id} size={42} out={t.out} />
                  <div className="min-w-0 flex-1"><div className="truncate text-[.95rem] font-extrabold"><span className="mr-1.5 font-mono text-xs text-cyan">{t.id}</span>{t.name}</div><div className="truncate text-xs font-bold text-muted">{t.members.join(' & ') || 'No names given'}</div></div>
                  {t.out ? <Chip tone="muted">Out</Chip> : <Chip tone={t.ready ? 'mint' : 'amber'}><i className="size-1.5 rounded-full bg-current" />{t.ready ? 'Ready' : 'Waiting'}</Chip>}
                </li>
              ))}
            </ul>
          </section>

          <aside className="flex flex-col gap-5">
            <section className="hull hull-alarm flex flex-col items-center p-5 text-center" aria-label="Start">
              <div className="kicker !text-coral"><i className="mr-2 inline-block size-1.5 rounded-full bg-red" />{running ? 'The round is on' : 'Event starts in'}</div>
              <Countdown lobby={lobby} />
              <p className="m-0 mt-3 text-sm font-semibold text-[#f0c4c8]">
                {running ? `Round ${lobby.round} is in progress.` : lobby.start_at ? 'The MC starts the clock. Be seated with `ship doctor` green.' : lobby.reveal_open ? 'Roles are open. Collect yours quietly.' : 'Waiting for the moderator to launch secret role distribution…'}
              </p>
              <Crew id={me?.id} size={96} className="my-4 bob" />
              {running
                ? <Link to="/mission" className="btn btn-primary flex w-full items-center justify-center gap-2 !min-h-12 no-underline">Go to the mission <Icon name="arrow" size={16} /></Link>
                : <button type="button" disabled={!lobby.reveal_open} onClick={() => navigate('/role')} className="btn btn-primary flex w-full items-center justify-center gap-2 !min-h-12">Receive secret role <Icon name="arrow" size={16} /></button>}
              {!lobby.reveal_open && !running && <p className="m-0 mt-2 text-xs font-bold text-muted">This unlocks when the MC opens role distribution.</p>}
            </section>
            <section className="hull p-5" aria-label="Zone briefing rules">
              <div className="kicker mb-3"><Icon name="book" size={13} className="mr-2 inline" />Zone briefing rules</div>
              <ul className="m-0 flex list-none flex-col gap-3 p-0 text-sm font-semibold text-muted">
                {BRIEFING.map(([icon, text]) => <li key={text} className="flex gap-3"><Icon name={icon} size={16} className="mt-0.5 text-cyan" /><span>{text}</span></li>)}
              </ul>
            </section>
          </aside>
        </div>
      </main>
    </>
  )
}
