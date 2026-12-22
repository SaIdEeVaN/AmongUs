import { useLive } from './api.js'
import { Link } from './router.jsx'
import { Btn, Card, Chip, Mono } from './ui.jsx'
import { Crew } from './crew.jsx'

const points = (n) => `${n > 0 ? '+' : ''}${n}`

/** A team's own story of the event, opened by the finale: what it fixed, who hit it, who voted for it. */
export default function Report() {
  const { data, error } = useLive('/api/report', { interval: 30000 })
  if (!data) {
    return (
      <Card title="Your team report">
        <p role="status" className="m-0 text-muted">{error ? error.message : 'Writing your report…'}</p>
        <Link to="/leaderboard" className="btn btn-ghost self-start no-underline">Back to the board</Link>
      </Card>
    )
  }
  const { team } = data
  return (
    <>
      <Card title="Your team report" tone="gold" aside={<Btn tone="ghost" onClick={() => window.print()}>Print or save</Btn>}>
        <div className="flex flex-wrap items-center gap-4">
          <Crew id={team.id} size={72} out={team.status !== 'active'} />
          <div className="min-w-0">
            <h1 className="m-0 font-title text-4xl tracking-wide [overflow-wrap:anywhere]">{team.name}</h1>
            <p className="m-0 text-sm text-muted"><Mono className="text-cyan">{team.id}</Mono> · Zone {team.zone} · <span className="capitalize">{team.role}</span>
              {team.ejected_round ? ` · ejected in round ${team.ejected_round}` : ' · never ejected'}</p>
          </div>
          <p className="m-0 ml-auto text-right"><span className="block font-mono text-3xl font-bold text-amber">{data.total} pts</span>
            <span className="text-sm text-muted">Rank {data.rank} of {data.teams}</span></p>
        </div>
      </Card>
      {data.rounds.map((r) => (
        <Card key={r.round} title={`Round ${r.round}${r.title ? ` · ${r.title}` : ''}`} aside={<Chip tone={r.points < 0 ? 'coral' : 'mint'}>{points(r.points)} pts</Chip>}>
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 md:grid-cols-2">
            <Block heading="Where the points came from" empty="No points this round.">
              {r.lines.map((l) => <li key={l.category} className="flex justify-between gap-3 border-b border-line py-1"><span>{l.label}{l.count > 1 ? ` × ${l.count}` : ''}</span><Mono>{points(l.points)}</Mono></li>)}
            </Block>
            <Block heading={`Bugs you fixed: ${r.fixed.length} of ${r.bugs}`} empty="None of this round's bugs.">
              {r.fixed.map((b) => <li key={b.title} className="py-1"><Mono className="mr-2 text-xs text-cyan">{b.module}</Mono>{b.title}</li>)}
            </Block>
            {team.role !== 'impostor' && (
              <Block heading="Sabotage that hit you" empty="Nothing reached you.">
                {r.hit_by.map((h, i) => (
                  <li key={i} className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-1">
                    <span className="min-w-0">{h.title} <span className="text-muted">from <Mono>{h.by}</Mono> {h.by_name}</span></span>
                    <Chip tone={h.repaired ? 'mint' : 'coral'}>{h.repaired ? 'repaired' : 'not repaired'}</Chip>
                  </li>
                ))}
              </Block>
            )}
            {(team.role === 'impostor' || r.sent.length > 0) && (
              <Block heading="Sabotage you sent" empty="You sent none.">
                {r.sent.map((s, i) => <li key={i} className="border-b border-line py-1">{s.title} <span className="text-muted">· repaired by {s.repaired_by} {s.repaired_by === 1 ? 'team' : 'teams'}</span></li>)}
              </Block>
            )}
            <Block heading="The vote" empty="">
              <li className="py-1">{r.voted ? <>You voted for <strong>{r.voted.name}</strong>{r.voted.id ? (r.voted.was_impostor ? ', an Impostor.' : ', not an Impostor.') : '.'}</> : 'You did not vote.'}</li>
              <li className="py-1">{r.votes_against.length ? <>Voted for you: {r.votes_against.map((v) => v.name).join(', ')}.</> : 'Nobody voted for you.'}</li>
              {r.ejected && <li className="py-1 font-bold text-coral">Your zone ejected you this round.</li>}
            </Block>
          </div>
        </Card>
      ))}
    </>
  )
}

function Block({ heading, empty, children }) {
  const rows = [children].flat().filter(Boolean)
  return (
    <section className="min-w-0 text-sm">
      <h2 className="kicker m-0 mb-1">{heading}</h2>
      {rows.length ? <ul className="m-0 list-none p-0 [overflow-wrap:anywhere]">{rows}</ul> : <p className="m-0 text-muted">{empty}</p>}
    </section>
  )
}
