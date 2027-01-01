// The Mission screen's handle on the in-browser test runner. One worker per page; it boots on warm() or on the first run, is reused for
// every run after that, and is thrown away (and quietly rebuilt next time) if a team's code runs past the limit.
const LIMIT_MS = 25000

let worker = null
let phase = 'idle'
let counter = 0
let latest = 0
const GRACE_MS = 3000
const waiting = new Map()
const listeners = new Set()

function setPhase(next) {
  phase = next
  listeners.forEach((listener) => listener(next))
}

function start() {
  if (worker) return worker
  worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' })
  setPhase('starting')
  worker.onmessage = ({ data }) => {
    if (data.type === 'status') return setPhase(data.phase === 'ready' ? 'ready' : 'starting')
    const booting = data.type === 'error' && phase !== 'ready'
    const failed = booting && new Error('Python did not load in this browser. Check the connection, then press Run code again.')
    const job = waiting.get(data.id)
    if (job) {
      waiting.delete(data.id)
      clearTimeout(job.timer)
      if (data.type === 'result') job.resolve(data.result)
      else job.reject(failed || new Error(data.message))
    }
    if (booting) stop(failed)  // a failed import stays failed inside this worker: the next try needs a fresh one
  }
  worker.onerror = (event) => {
    const error = new Error(event.message || 'The test runner stopped.')
    for (const [id, job] of waiting) { clearTimeout(job.timer); job.reject(error); waiting.delete(id) }
    worker = null
    setPhase('idle')
  }
  return worker
}

/** Throw the worker away, with whatever it was still doing: out of date, or failed with `error`. */
function stop(error) {
  worker?.terminate()
  worker = null
  for (const [id, job] of waiting) { clearTimeout(job.timer); waiting.delete(id); error ? job.reject(error) : job.resolve({ superseded: true, rows: [] }) }
  setPhase('idle')
}

/** Start downloading and booting Python now, so the first Run code is quick. Safe to call again and again. */
export function warm() {
  start().postMessage({ type: 'warm' })
}

export const runnerPhase = () => phase
export function onRunnerPhase(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** Run the visible tests. bundle = { files: { path: text } }. Resolves with the raw result, or { timedOut: true } when the team's code
 *  did not finish in time (the worker is stopped; the next run boots a fresh one). */
export async function runTests(bundle, limit = LIMIT_MS) {
  // A run still in flight is out of date (the code changed). Give it a moment, then stop it: a loop that never ends must not hold up
  // the fixed code, or time it out in its place.
  const superseded = ++counter
  latest = superseded
  if (waiting.size) {
    await Promise.race([Promise.all([...waiting.values()].map((job) => job.done)), new Promise((resolve) => setTimeout(resolve, GRACE_MS))])
    if (latest !== superseded) return { superseded: true, rows: [] }
    if (waiting.size) stop()
  }
  const target = start()
  let finished
  const done = new Promise((resolve) => { finished = resolve })
  return new Promise((resolve, reject) => {
    const id = superseded
    const timer = setTimeout(() => {
      finished()
      waiting.delete(id)
      stop()
      start().postMessage({ type: 'warm' })  // the next run should not pay for the boot
      resolve({ timedOut: true, rows: [], seconds: limit / 1000 })
    }, phase === 'ready' ? limit : limit + 30000)  // the first run also pays for the download and the boot
    waiting.set(id, { done, timer, resolve: (value) => { finished(); resolve(value) }, reject: (error) => { finished(); reject(error) } })
    target.postMessage({ type: 'run', id, bundle })
  })
}
