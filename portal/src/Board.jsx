import { memo, useState } from 'react'
import { Confetti, Laurel, PodiumScene, Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { useLive } from './api.js'
import { audio } from './audio.js'

const KIND = { impostor: 'Impostor', crew: 'Crewmate' }
const PLACE = { 1: ['1st prize', 'border-amber/80 shadow-[0_0_36px_rgba(255,200,61,.35)] md:-translate-y-6'], 2: ['2nd prize', 'border-white/25'], 3: ['3rd prize', 'border-[#d9894b]/60'] }

function Podium({ board, me }) {
  const rows = board.rows
  const byId = Object.fromEntries(rows.map((r) => [r.id, r]))
  const prizes = board.results?.prizes
  const cards = board.revealed && prizes
    ? prizes.map((p) => ({ place: p.place, amount: p.amount, row: byId[p.team], note: p.team ? `${KIND[p.kind]}${p.tie ? ' · judges decide' : ''}` : 'unclaimed' }))
    : rows.slice(0, 3).map((row, i) => ({ place: i + 1, amount: null, row, note: 'Current leader' }))
  const order = cards.filter(Boolean)
  return (
    <section className="hull hull-gold flex flex-col gap-5 p-5 sm:p-7" aria-label="Podium">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="m-0 flex items-center gap-2 font-display text-lg font-extrabold uppercase tracking-wide"><Icon name="trophy" size={20} className="text-amber" />{board.revealed ? 'Winner podium (overall championship)' : 'Current leaders'}</h2><p className="m-0 mt-1 text-xs font-bold text-muted">{board.revealed ? 'Who takes which place depends on how many Impostors are still active after round 5.' : 'Totals only: roles and the fix / sabotage / vote split stay hidden until the finale.'}</p></div>
        <div className="digits text-xl !text-amber" style={{ textShadow: '0 0 16px rgba(255,200,61,.5)' }}>TOTAL POOL: ₹10,000</div>
      </div>
      <div className="grid items-end gap-4 pt-8 md:grid-cols-3">
        {order.map((c) => {
          const [label0, style] = PLACE[c.place]
          const label = board.revealed ? label0 : `Leader #${c.place}`
          return (
            <article key={c.place} className={`relative flex flex-col items-center gap-1 rounded-2xl border bg-[#0a0d18]/90 p-5 text-center ${{ 1: 'md:order-2', 2: 'md:order-1', 3: 'md:order-3' }[c.place]} ${style} ${c.row?.id === me ? 'ring-2 ring-cyan' : ''}`}>
              <span className="absolute -top-3 rounded-md bg-amber px-3 py-0.5 font-display text-[.66rem] font-extrabold uppercase tracking-widest text-[#2b1d00]">{label}{c.amount ? ` · ₹${c.amount.toLocaleString('en-IN')}` : ''}</span>
              {c.row ? <Crew id={c.row.id} size={c.place === 1 ? 104 : 84} className="mt-3" /> : <span className="mt-6 size-20" />}
              <div className="font-mono text-xs font-bold text-cyan">{c.row ? `${c.row.id} · Zone ${c.row.zone}` : '—'}</div>
              <div className="font-display text-2xl font-bold">{c.row?.name || 'Unclaimed'}</div>
              <div className="text-sm font-bold text-muted">{c.row ? `${c.row.total} pts` : ''} · {c.note}</div>
            </article>
          )
        })}
      </div>
    </section>
  )
}

export default memo(function Board({ state }) {
  const { data: board, error } = useLive('/api/board', { interval: 5000 })
  const [zone, setZone] = useState('all')
  if (!board) return <main className="p-8 text-muted">{error ? error.message : 'Loading the board…'}</main>
  const me = state.team.id
  const rows = board.rows.filter((r) => zone === 'all' || String(r.zone) === zone)
  const finished = board.event.status === 'finished'
  const leaders = Object.fromEntries(board.zones.map((z) => [z.zone, board.rows.find((r) => r.zone === z.zone)]))
  const alive = board.rows.filter((r) => r.status === 'active')
  const stats = board.revealed
    ? [['Surviving crewmates', alive.filter((r) => r.role !== 'impostor').length, 'shield'], ['Surviving impostors', alive.filter((r) => r.role === 'impostor').length, 'mask'], ['Teams ejected', board.rows.length - alive.length, 'alert'], ['Teams', board.rows.length, 'users']]
    : [['Teams alive', alive.length, 'shield'], ['Teams ejected', board.rows.length - alive.length, 'alert'], ['Teams', board.rows.length, 'users'], ['Round', `${board.event.round || 0} / ${board.event.total_rounds}`, 'flag']]
  return (
    <>
      {board.revealed ? <PodiumScene /> : <Scene variant="deck" blur />}
      {finished && <Confetti />}
      <div className="relative mx-auto flex w-full max-w-6xl flex-col gap-5">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-center gap-3"><Laurel size={92} /><div><div className="kicker">Screen 12 · Championship standings &amp; ₹10,000 prize allocation</div><h1 className="title mt-1 text-[clamp(2.6rem,7vw,4.6rem)]"><span className="skew">VICTORY PODIUM &amp; LEADERBOARD</span></h1></div></div>
          <div className="flex gap-2"><Chip tone="amber"><Icon name="trophy" size={13} />{finished ? 'Victory fanfare' : 'Live standings'}</Chip><Chip tone="cyan"><i className="size-1.5 rounded-full bg-current" />Round {board.event.round || 0} / {board.event.total_rounds}</Chip></div>
        </header>

        <Podium board={board} me={me} />

        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map(([label, value, icon]) => <div key={label} className="hull flex items-center justify-between gap-2 p-4"><div><div className="text-[.62rem] font-extrabold uppercase tracking-[.14em] text-muted">{label}</div><div className="mt-1 font-title text-4xl leading-none">{value}</div></div><Icon name={icon} size={22} className="text-cyan" /></div>)}
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
          {board.zones.map((z) => (
            <div key={z.zone} className={`hull p-4 ${String(z.zone) === String(state.team.zone) ? 'hull-cyan' : ''}`}>
              <div className="flex items-center justify-between text-[.64rem] font-extrabold uppercase tracking-[.14em]"><span className="text-cyan">Zone {z.zone}</span><span className="text-muted">{z.alive}/{z.teams} alive</span></div>
              <div className="mt-2 truncate font-display text-lg font-bold">{leaders[z.zone]?.name || '—'}</div>
              <div className="text-xs font-bold text-muted">#1 · {leaders[z.zone]?.total ?? 0} pts</div>
            </div>
          ))}
        </div>

        <section className="hull flex flex-col gap-3 p-4 sm:p-5" aria-label="Score breakdown">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="m-0 font-display text-sm font-extrabold uppercase tracking-[.16em]">Score breakdown <span className="text-muted">({rows.length} teams)</span></h2>
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by zone">
              {['all', ...board.zones.map((z) => String(z.zone))].map((z) => <button key={z} type="button" aria-pressed={zone === z} onClick={() => { setZone(z); audio.play('blip') }} className={`btn !min-h-8 !px-3 !text-[.64rem] ${zone === z ? 'btn-primary' : 'btn-ghost'}`}>{z === 'all' ? 'All zones' : `Zone ${z}`}</button>)}
            </div>
          </div>
          <div className="max-h-[32rem] overflow-auto rounded-lg border border-white/10">
            <table className="w-full min-w-[640px] border-collapse text-sm">
              <thead className="sticky top-0 bg-[#08111f] text-left text-[.62rem] uppercase tracking-[.14em] text-muted"><tr><th className="p-2.5">Rank</th><th className="p-2.5">Team</th><th className="p-2.5">Zone</th>{board.revealed && <><th className="p-2.5">Role</th><th className="p-2.5">Fixes</th><th className="p-2.5">Sabotage</th><th className="p-2.5">Votes</th></>}<th className="p-2.5 text-right">Score</th><th className="p-2.5">Status</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} className={`border-t border-white/[.06] ${r.id === me ? 'bg-cyan/10' : ''}`}>
                    <td className="p-2.5 font-mono font-bold text-muted">#{r.rank}</td>
                    <td className="p-2.5"><span className="flex items-center gap-2"><Crew id={r.id} size={26} out={r.status !== 'active'} /><span><Mono className="mr-1.5 text-xs text-cyan">{r.id}</Mono><span className="font-bold">{r.name}</span></span></span></td>
                    <td className="p-2.5 text-muted">Zone {r.zone}</td>
                    {board.revealed && <><td className="p-2.5"><Chip tone={r.role === 'impostor' ? 'coral' : r.role === 'detective' ? 'violet' : 'cyan'}>{r.role}</Chip></td><td className="p-2.5 font-mono">{r.fixes}</td><td className="p-2.5 font-mono">{r.sabotage}</td><td className="p-2.5 font-mono">{r.votes}</td></>}
                    <td className="p-2.5 text-right font-mono font-bold">{r.total}</td>
                    <td className="p-2.5"><Chip tone={r.status === 'active' ? 'mint' : 'coral'}>{r.status === 'active' ? 'Active' : 'Ejected'}</Chip></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </>
  )
})
