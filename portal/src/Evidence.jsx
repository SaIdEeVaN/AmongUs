import { useLive } from './api.js'
import { MODULES } from './mission/parts.jsx'
import ShipMap from './ShipMap.jsx'
import { Card, Chip, Mono } from './ui.jsx'

/** Beside the ballot: when patches reached this team's code and where, the zone's clues, and how the team voted before. */
export default function Evidence() {
  const { data } = useLive('/api/evidence', { interval: 8000 })
  if (!data) return null
  const rooms = Object.fromEntries(MODULES.map((m) => {
    const hits = data.patches.filter((p) => p.modules.includes(m))
    return [m, { label: hits.length ? `${hits.length} patch${hits.length > 1 ? 'es' : ''}` : 'quiet', pins: [...new Set(hits.map((p) => `R${p.round}`))].reverse() }]
  }))
  return (
    <Card title="Your evidence">
      {data.patches.length > 0 && <ShipMap name="Where patches landed" rooms={rooms} className="mx-auto max-w-sm" />}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 md:grid-cols-3">
        <Column heading="Patches that reached your code" empty="None so far.">
          {data.patches.map((p, i) => (
            <li key={i} className="flex flex-wrap items-center gap-2 border-b border-line py-2">
              <Mono className="text-cyan">R{p.round}</Mono><strong>{p.modules.join(' + ')}</strong>
              <span className="text-muted">{p.when}</span>{!p.merged && <Chip tone="amber">did not merge</Chip>}
            </li>
          ))}
        </Column>
        <Column heading="Your zone's clues" empty="No clue yet.">
          {data.clues.map((c) => <li key={c.round} className="border-b border-line py-2"><Mono className="mr-2 text-cyan">R{c.round}</Mono>{c.text}</li>)}
        </Column>
        <Column heading="How you voted" empty="No votes yet.">
          {data.votes.map((v) => <li key={v.round} className="border-b border-line py-2"><Mono className="mr-2 text-cyan">R{v.round}</Mono>{v.name}</li>)}
        </Column>
      </div>
    </Card>
  )
}

function Column({ heading, empty, children }) {
  return (
    <section className="min-w-0 text-sm [overflow-wrap:anywhere]">
      <h2 className="kicker m-0 mb-1">{heading}</h2>
      {children.length ? <ul className="m-0 list-none p-0">{children}</ul> : <p className="m-0 text-muted">{empty}</p>}
    </section>
  )
}
