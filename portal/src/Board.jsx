import { memo, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { Confetti, Laurel, PodiumScene, Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { useLive } from './api.js'
import { Link } from './router.jsx'
import { audio } from './audio.js'

const KIND = { impostor: 'Impostor', crew: 'Crewmate' }
const PLACE = {
  1: ['1st prize', 'border-amber/80 shadow-[0_0_36px_rgba(255,200,61,.25)] md:-translate-y-4 md:order-2'],
  2: ['2nd prize', 'border-white/25 md:order-1'],
  3: ['3rd prize', 'border-[#d9894b]/60 md:order-3'],
}

function Podium({ board, me }) {
  const byId = Object.fromEntries(board.rows.map((r) => [r.id, r]))
  const cards = (board.results?.prizes || []).map((p) => ({ place: p.place, amount: p.amount, row: byId[p.team], note: p.team ? `${KIND[p.kind]}${p.tie ? ' · judges decide' : ''}` : '' }))

  return (
    <section className="hull hull-gold flex flex-col gap-4 p-3 sm:p-5" aria-label="Podium">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="m-0 flex items-center gap-2 font-display text-base font-bold uppercase tracking-wide">
          <Icon name="trophy" size={20} className="text-amber" />Championship prizes
        </h2>
        <span className="font-mono text-sm font-bold text-amber">₹10,000 prize pool</span>
      </div>
      <div className="grid items-end gap-2 md:grid-cols-3 md:gap-4 md:pt-5">
        {cards.map(({ row, amount, place, note }) => {
          const [prize, style] = PLACE[place]
          return (
            <article key={place} className={`relative flex min-w-0 items-center gap-2 rounded-2xl border bg-[#0a0d18]/95 p-2 md:flex-col md:p-4 md:text-center ${style} ${row?.id === me ? 'ring-2 ring-cyan' : ''}`}>
              <span aria-hidden="true" className="flex w-14 shrink-0 items-center justify-center md:w-auto">
                {row ? <Crew id={row.id} size={place === 1 ? 92 : 74} className="max-md:scale-75 md:mt-3" /> : <span className="size-16" />}
              </span>
              <div className="min-w-0">
                <span className="rounded-md bg-amber px-2 py-0.5 font-display text-[.7rem] font-bold uppercase tracking-wider text-[#2b1d00] md:absolute md:-top-2 md:left-1/2 md:-translate-x-1/2 md:whitespace-nowrap">
                  {prize}{amount ? ` · ₹${amount.toLocaleString('en-IN')}` : ''}
                </span>
                <h3 className="my-1 font-display text-lg font-bold leading-tight [overflow-wrap:anywhere] md:text-2xl">{row?.name || 'Unclaimed'}</h3>
                {row && (
                  <div className="text-xs font-bold text-muted sm:text-sm">
                    <Mono className="text-cyan">{row.id}</Mono> · Zone {row.zone} · <span className="whitespace-nowrap text-ink">{row.total} pts</span>
                    {note && <div>{note}</div>}
                  </div>
                )}
              </div>
            </article>
          )
        })}
      </div>
      <p className="m-0 text-xs font-bold text-muted">Prize slots depend on the share of Impostors still active after round 5. Overall rank is based on points.</p>
    </section>
  )
}

function ScoreTable({ rows, revealed, me, myRow }) {
  return (
    <div className="max-h-[min(32rem,65dvh)] overflow-auto rounded-lg border border-white/10" role="region" aria-label={revealed ? 'Team scores' : 'Teams'} tabIndex={0}>
      <table className="w-full table-fixed border-collapse text-sm lg:table-auto">
        <caption className="sr-only">{revealed ? 'Overall rank by points across all zones' : 'Every team by zone, and whether it is still in the game'}</caption>
        <thead className="sticky top-0 z-10 bg-[#08111f] text-left text-[.65rem] uppercase tracking-wider text-muted">
          <tr>
            {revealed && <th scope="col" className="w-12 p-2 sm:w-16">Rank</th>}
            <th scope="col" className="p-2">Team</th>
            <th scope="col" className="hidden p-2 lg:table-cell">Zone</th>
            {revealed && ['Role', 'Fixes', 'Sabotage', 'Votes'].map((key) => <th key={key} scope="col" className="hidden p-2 lg:table-cell">{key}</th>)}
            {revealed && <th scope="col" className="w-16 p-2 text-right sm:w-24">Score</th>}
            <th scope="col" className="hidden p-2 lg:table-cell">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const mine = r.id === me
            const active = r.status === 'active'
            const word = active ? 'Active' : r.status === 'withdrawn' ? 'Withdrawn' : 'Ejected'
            return (
              <tr key={r.id} ref={mine ? myRow : null} tabIndex={mine ? -1 : undefined} aria-current={mine || undefined} className={`scroll-mt-12 border-t border-white/10 focus-visible:-outline-offset-2 ${mine ? 'bg-cyan/10' : ''}`}>
                {revealed && <td className="p-2 font-mono font-bold text-muted">{r.rank ? `#${r.rank}` : '-'}</td>}
                <th scope="row" className="px-2 py-3 text-left">
                  <div className="flex min-w-0 items-center gap-2">
                    <span aria-hidden="true" className="hidden sm:inline"><Crew id={r.id} size={30} out={!active} /></span>
                    <div className="min-w-0">
                      <Mono className="mr-2 text-xs text-cyan">{r.id}</Mono>
                      {mine && <span className="mr-2 text-xs text-mint">You</span>}
                      <span className="block font-bold [overflow-wrap:anywhere] sm:inline">{r.name}</span>
                      <div className="mt-1 text-xs font-semibold text-muted lg:hidden">
                        Zone {r.zone} · <span className={active ? 'text-mint' : 'text-coral'}>{word}</span>
                        {revealed && <><span className="block capitalize text-ink">{r.role}</span>Fixes {r.fixes} · Sabotage {r.sabotage} · Votes {r.votes}</>}
                      </div>
                    </div>
                  </div>
                </th>
                <td className="hidden whitespace-nowrap p-2 text-muted lg:table-cell">Zone {r.zone}</td>
                {revealed && (
                  <>
                    <td className="hidden p-2 lg:table-cell"><Chip tone={r.role === 'impostor' ? 'coral' : r.role === 'detective' ? 'violet' : 'cyan'}>{r.role}</Chip></td>
                    <td className="hidden p-2 font-mono lg:table-cell">{r.fixes}</td>
                    <td className="hidden p-2 font-mono lg:table-cell">{r.sabotage}</td>
                    <td className="hidden p-2 font-mono lg:table-cell">{r.votes}</td>
                  </>
                )}
                {revealed && <td className="p-2 text-right font-mono font-bold">{r.total}</td>}
                <td className="hidden p-2 lg:table-cell"><Chip tone={active ? 'mint' : 'coral'}>{word}</Chip></td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default memo(function Board({ state }) {
  const { data: board, error, reload } = useLive('/api/board', { interval: 5000 })
  const [zone, setZone] = useState('all')
  const [query, setQuery] = useState('')
  const myRow = useRef(null)
  if (!board) return <main className="p-8 text-muted" role="status">{error ? <>{error.message} <button className="btn btn-outline" type="button" onClick={reload}>Retry</button></> : 'Loading the board…'}</main>
  const me = state.team.id
  const mine = board.rows.find((r) => r.id === me)
  const needle = query.trim().toLowerCase()
  const rows = board.rows.filter((r) => (zone === 'all' || String(r.zone) === zone) && `${r.id} ${r.name}`.toLowerCase().includes(needle))
  const leaders = Object.fromEntries(board.zones.map((z) => [z.zone, board.rows.find((r) => r.zone === z.zone)]))
  const alive = board.rows.filter((r) => r.status === 'active')
  const stats = board.revealed
    ? [['Surviving crewmates', alive.filter((r) => r.role !== 'impostor').length, 'shield'], ['Surviving impostors', alive.filter((r) => r.role === 'impostor').length, 'mask'], ['Teams ejected', board.rows.length - alive.length, 'alert'], ['Teams', board.rows.length, 'users']]
    : [['Teams alive', alive.length, 'shield'], ['Teams ejected', board.rows.length - alive.length, 'alert'], ['Teams', board.rows.length, 'users'], ['Round', `${board.event.round || 0} / ${board.event.total_rounds}`, 'flag']]
  function resetFilters() {
    setQuery('')
    setZone('all')
  }
  function findTeam() {
    // Make the row available even when a zone filter or search had hidden it.
    flushSync(resetFilters)
    myRow.current?.focus({ preventScroll: true })
    myRow.current?.scrollIntoView({ block: 'center' })
  }
  return (
    <>
      {board.revealed ? <PodiumScene /> : <Scene variant="deck" blur />}
      {board.revealed && <Confetti />}
      <div className="relative mx-auto flex w-full min-w-0 max-w-6xl flex-col gap-4">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="hidden sm:block"><Laurel size={80} /></span>
            <div className="min-w-0">
              <div className="kicker">{board.revealed ? 'Championship standings' : 'Who is still in'}</div>
              <h1 className="title mt-1 text-[clamp(2.1rem,6vw,3.6rem)]"><span className="skew">{board.revealed ? 'Victory podium & Leaderboard' : 'Leaderboard'}</span></h1>
            </div>
          </div>
          {mine && (
            <button type="button" onClick={findTeam} className="hull hull-cyan flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-cyan/10 sm:w-auto">
              <div className="text-sm font-extrabold">Find my team <Mono className="text-cyan">{me}</Mono></div>
              {board.revealed && <Mono className="text-sm font-bold">#{mine.rank} · {mine.total} pts</Mono>}<Icon name="arrow" className="rotate-90 text-cyan" />
            </button>
          )}
        </header>
        {error && <p className="hull m-0 p-3 text-amber" role="alert">Showing the last available board. <button type="button" className="btn btn-ghost" onClick={reload}>Retry</button></p>}
        {!board.rows.length ? <p className="hull m-0 p-5 text-muted">Teams will appear once teams have been assigned to zones.</p> : (
          <>
            {board.revealed ? <Podium board={board} me={me} /> : <p className="hull m-0 p-4 text-sm font-bold text-muted">Scores stay secret until the finale, because they would give the Impostors away.</p>}
            {board.revealed && mine && <Link to="/report" className="btn btn-yellow self-start no-underline">See your team report</Link>}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {stats.map(([label, value, icon]) => (
                <div key={label} className="hull flex min-w-0 items-center justify-between gap-2 p-3">
                  <div><div className="text-[.65rem] font-extrabold uppercase tracking-[.1em] text-muted">{label}</div><div className="mt-1 font-title text-3xl leading-none">{value}</div></div>
                  <Icon name={icon} size={22} className="hidden text-cyan sm:block" />
                </div>
              ))}
            </div>
            <section className="hull flex min-w-0 flex-col gap-3 p-3 sm:p-5" aria-label={board.revealed ? 'Score breakdown' : 'All teams'}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="m-0 font-display text-base font-bold uppercase tracking-wide">{board.revealed ? 'Overall rank' : 'Teams'} <span role="status" className="text-sm font-semibold normal-case text-muted">({rows.length} of {board.rows.length} teams)</span></h2>
                <input type="search" className="field w-full min-w-0 sm:w-64" aria-label="Find team by name or code" placeholder="Team name or code" value={query} onChange={(e) => setQuery(e.target.value)} />
              </div>
              <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by zone">
                {['all', ...board.zones.map((z) => String(z.zone))].map((z) => (
                  <button key={z} type="button" aria-pressed={zone === z} onClick={() => { setZone(z); audio.play('blip') }} className={`btn !px-3 !text-xs ${zone === z ? 'btn-outline' : 'btn-ghost'}`}>{z === 'all' ? 'All zones' : `Zone ${z}`}</button>
                ))}
              </div>
              {rows.length ? <ScoreTable rows={rows} revealed={board.revealed} me={me} myRow={myRow} /> : (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-black/30 p-4">
                  <span className="text-sm text-muted">No teams match these filters.</span>
                  <button type="button" className="btn btn-outline" onClick={resetFilters}>Clear filters</button>
                </div>
              )}
            </section>
            <section aria-label={board.revealed ? 'Zone leaders' : 'Zones'} className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
              {board.zones.map((z) => (
                <div key={z.zone} className={`hull min-w-0 p-3 ${z.zone === mine?.zone ? 'hull-cyan' : ''}`}>
                  <div className="flex flex-wrap items-center justify-between gap-1 text-xs font-extrabold uppercase"><span className="text-cyan">Zone {z.zone}</span><span className="text-muted">{z.alive}/{z.teams} alive</span></div>
                  {board.revealed && <>
                    <div className="mt-2 font-display text-base font-bold [overflow-wrap:anywhere]">{leaders[z.zone]?.name || '—'}</div>
                    <div className="text-xs font-bold text-muted">#1 · {leaders[z.zone]?.total ?? 0} pts</div>
                  </>}
                </div>
              ))}
            </section>
          </>
        )}
      </div>
    </>
  )
})
