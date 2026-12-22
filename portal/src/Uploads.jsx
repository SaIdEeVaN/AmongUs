import { useState } from 'react'
import { useLive } from './api.js'
import { Card, Chip, Field, Mono, inputClass } from './ui.jsx'

const when = (seconds) => new Date(seconds * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })

function state(u) {
  if (u.counts) return ['mint', 'counts']
  if (u.status === 'late' && !u.accepted) return ['amber', 'late: a judge decides']
  if (u.status === 'error') return ['coral', 'scoring failed']
  if (u.status === 'queued' || u.status === 'running') return ['cyan', 'being scored']
  return ['plain', 'replaced']
}

function List({ rows }) {
  if (!rows.length) return <p className="m-0 text-sm text-muted">Nothing uploaded yet.</p>
  return (
    <ul className="m-0 max-h-72 list-none overflow-y-auto p-0 text-sm">
      {rows.map((u) => {
        const [tone, word] = state(u)
        return (
          <li key={u.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line py-2">
            <Mono className="text-cyan">R{u.round_no}</Mono><Mono>{when(u.received_at)}</Mono>
            <span className="text-muted">{u.kind === 'final' ? 'automatic at the hard stop' : 'sent by hand'} · from the {u.source}</span>
            {u.hidden_passed !== null && <span>{u.hidden_passed} hidden tests passed</span>}
            <Chip tone={tone} className="ml-auto">{word}</Chip>
          </li>
        )
      })}
    </ul>
  )
}

/** A team's uploads, so "which one did you score?" has an answer on screen. */
export default function Uploads() {
  const { data } = useLive('/api/uploads', { interval: 8000 })
  if (!data) return null
  return <Card title="Your uploads"><List rows={data.rows} /></Card>
}

/** The same list for a judge, one team at a time. */
export function TeamUploads() {
  const [team, setTeam] = useState('')
  const code = /^t\d\d$/i.test(team.trim()) ? team.trim().toUpperCase() : ''
  const { data, error } = useLive(`/api/admin/uploads/${code}`, { kind: 'staff', interval: 5000, enabled: !!code })
  return (
    <Card title="Upload history">
      <Field label="Team code"><input className={inputClass} value={team} onChange={(e) => setTeam(e.target.value)} placeholder="T07" /></Field>
      {code && (error && !data ? <p role="alert" className="m-0 text-sm text-coral">{error.message}</p> : data && <List rows={data.rows} />)}
    </Card>
  )
}
