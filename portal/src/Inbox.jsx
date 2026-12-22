import { useLive } from './api.js'
import { Card, Mono } from './ui.jsx'

const LABEL = { hint: 'Hint', detective: 'Detective', dispute: 'Dispute' }

/** What the server told this team once: a teammate who was looking away reads it here. */
export default function Inbox() {
  const { data } = useLive('/api/inbox', { interval: 8000 })
  if (!data?.rows.length) return null
  return (
    <Card title="Team inbox">
      <ul className="m-0 max-h-72 list-none overflow-y-auto p-0 text-sm">
        {data.rows.map((m, i) => (
          <li key={i} className="flex gap-3 border-b border-line py-2">
            <Mono className="text-cyan">R{m.round}</Mono>
            <span className="min-w-0 [overflow-wrap:anywhere]"><strong className="mr-2">{LABEL[m.kind]}</strong>{m.text}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}
