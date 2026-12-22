import { useState } from 'react'
import { api, useLive } from './api.js'
import { Btn, Card, Chip } from './ui.jsx'

const LOOK = { ok: ['mint', 'ready'], warn: ['amber', 'check'], fail: ['coral', 'stop'] }

/** The organizer's last look before the doors open: every check says what to do, and the sandbox proves itself on demand. */
export default function Preflight() {
  const { data, error } = useLive('/api/admin/preflight', { kind: 'staff', interval: 5000, safetyPoll: 5000 })
  const [test, setTest] = useState(null)
  const [busy, setBusy] = useState(false)
  if (!data) return error ? <p role="status" className="text-sm text-amber">Pre-flight check unavailable: {error.message}</p> : null
  const run = async () => {
    setBusy(true)
    setTest(null)
    try {
      setTest(await api('/api/admin/preflight/selftest', { method: 'POST', body: {}, kind: 'staff' }))
    } catch (e) {
      setTest({ ok: false, detail: e.message })
    } finally {
      setBusy(false)
    }
  }
  const [tone, word] = LOOK[data.overall]
  return (
    <Card aria-label="Pre-flight check" title="Pre-flight check" aside={<Chip tone={tone}>{data.overall === 'ok' ? 'good to start' : data.overall === 'warn' ? 'look before starting' : 'do not start yet'}</Chip>}>
      <ul className="m-0 grid list-none gap-x-6 p-0 md:grid-cols-2">
        {data.checks.map((c) => (
          <li key={c.key} className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-start gap-3 border-b border-line py-2 text-sm">
            <Chip tone={LOOK[c.state][0]}>{LOOK[c.state][1]}</Chip>
            <span><strong className="block">{c.label}</strong><span className="text-muted">{c.detail}</span></span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-3">
        <Btn tone="ghost" onClick={run} disabled={busy}>{busy ? 'Scoring a test upload…' : 'Test the scoring sandbox'}</Btn>
        <span role="status" className={`text-sm ${test && !test.ok ? 'text-coral' : 'text-mint'}`}>{test?.detail}</span>
      </div>
    </Card>
  )
}
