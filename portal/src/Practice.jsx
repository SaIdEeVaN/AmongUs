import { Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from './router.jsx'
import { Btn, Card, Chip, Icon, Mono } from './ui.jsx'
import { Crew } from './crew.jsx'
import { runTests, warm } from './mission/runner.js'
import { PATCHED, PATH, START, bundle, sabotage } from './practice.js'

const Editor = lazy(() => import('./mission/Editor.jsx'))
const STEPS = ['Fix one bug', 'Survive a sabotage', 'Cast a test vote']
const SUSPECTS = [['T02', 'Blue Team'], ['T03', 'Green Team']]

/** A safe first try at the editor, the test runner, a patch landing and the vote, before the real clock starts. */
export default function Practice({ state }) {
  const [text, setText] = useState(START)
  const [step, setStep] = useState(0)
  const [run, setRun] = useState(null)
  const [busy, setBusy] = useState(false)
  const [vote, setVote] = useState(null)
  const latest = useRef(text)
  latest.current = text
  const open = state.event.status === 'setup'
  useEffect(() => { if (open) warm() }, [open])
  const patched = useMemo(() => {
    const line = text.split('\n').findIndex((l) => l.trim() === PATCHED)
    return step >= 1 && line >= 0 ? [line + 1] : []
  }, [text, step])

  if (!open) {
    return (
      <Card title="Practice is over">
        <p className="m-0 text-muted">The event has started. Your real code is on the Mission screen.</p>
        <Link to="/mission" className="btn btn-primary self-start no-underline">Go to the Mission screen</Link>
      </Card>
    )
  }
  async function runCode() {
    if (busy) return
    setBusy(true)
    const code = latest.current
    try {
      const raw = await runTests(bundle(code))
      if (raw.timedOut) setRun({ error: 'Your code ran for too long. Look for a loop that never ends.' })
      else {
        setRun({ rows: raw.rows })
        if (raw.rows.length === 3 && raw.rows.every((r) => r.outcome === 'passed')) {
          if (step === 0) {
            setStep(1)
            setRun(null)  // those passes were for the file before the patch
            setText(sabotage(code))
          } else if (step === 1) setStep(2)
        }
      }
    } catch (e) {
      setRun({ error: e.message })
    } finally {
      setBusy(false)
    }
  }
  const restart = () => { setText(START); setStep(0); setRun(null); setVote(null) }

  return (
    <>
      <Card title="Practice round" tone="cyan" aside={<Chip tone="mint">Not scored</Chip>}>
        <ol className="m-0 flex list-none flex-wrap gap-2 p-0">
          {STEPS.map((label, i) => <li key={label}><Chip tone={i < step || (i === 2 && vote) ? 'mint' : i === step ? 'cyan' : 'plain'}>{i + 1}. {label}</Chip></li>)}
        </ol>
        <p role="status" className="m-0 text-sm">
          {step === 0 && <>One line in <Mono>{PATH}</Mono> is wrong. Read the failing test, fix the code, then press <strong>Run code</strong>.</>}
          {step === 1 && <span className="text-coral"><strong>A patch just landed in your file.</strong> The line marked PATCH was changed by someone else. Run the tests, find what broke and put it right.</span>}
          {step === 2 && (vote ? <span className="text-mint">Done. You have used everything you need. Wait for the MC to start round 1.</span> : 'Both fixed. In a real round you would now discuss the clue and vote. Try it: who looks suspicious?')}
        </p>
      </Card>
      {step === 2 && (
        <Card title="Test vote">
          <div className="flex flex-wrap gap-3">
            {SUSPECTS.map(([id, name]) => (
              <button key={id} type="button" aria-pressed={vote === id} onClick={() => setVote(id)} className={`hull flex min-w-36 flex-col items-center gap-2 p-3 ${vote === id ? 'hull-alarm' : ''}`}>
                <Crew id={id} size={56} /><span className="font-bold">{name}</span>
              </button>
            ))}
            <button type="button" aria-pressed={vote === 'skip'} onClick={() => setVote('skip')} className={`hull min-w-36 p-3 font-bold ${vote === 'skip' ? 'hull-alarm' : ''}`}>Skip</button>
          </div>
          {vote && <p role="status" className="m-0 text-sm text-muted">Practice vote noted. In the game a team needs a third of the votes to be ejected.</p>}
        </Card>
      )}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <section aria-label="Practice code" className="hull overflow-hidden p-0">
          <div className="flex items-center justify-between gap-2 border-b border-line px-3 py-2"><Mono className="text-cyan">{PATH}</Mono><button type="button" className="min-h-11 text-xs font-bold text-muted underline" onClick={restart}>Start again</button></div>
          <div className="code-surface h-[26rem]">
            <Suspense fallback={<div className="grid h-full place-items-center text-muted">Opening the editor…</div>}>
              <Editor path={PATH} value={text} label="Practice code editor" patchedLines={patched} onChange={setText} onRun={runCode} />
            </Suspense>
          </div>
        </section>
        <Card title="Tests" aside={<Btn onClick={runCode} disabled={busy}><Icon name="play" size={14} />{busy ? 'Running…' : 'Run code'}</Btn>}>
          {!run && <p className="m-0 text-sm text-muted">{busy ? 'Starting Python. The first run takes longer.' : 'Three tests check your file. Ctrl or ⌘ + Enter also runs them.'}</p>}
          {run?.error && <p role="alert" className="m-0 text-sm text-coral">{run.error}</p>}
          <ul className="m-0 list-none p-0 text-sm [overflow-wrap:anywhere]">
            {run?.rows?.map((r) => (
              <li key={r.id} className="flex items-start gap-2 border-b border-line py-2">
                <Chip tone={r.outcome === 'passed' ? 'mint' : 'coral'}>{r.outcome === 'passed' ? 'pass' : 'fail'}</Chip>
                <span className="min-w-0"><Mono className="text-xs">{r.id.split('::')[1] || r.id}</Mono>{r.outcome !== 'passed' && <span className="block text-muted">{r.message}</span>}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}
