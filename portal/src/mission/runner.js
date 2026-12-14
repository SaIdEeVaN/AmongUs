// The Mission screen's handle on the in-browser test runner. One worker per page; it boots on warm() or on the first run, is reused for
// every run after that, and is thrown away (and quietly rebuilt next time) if a team's code runs past the limit.
const LIMIT_MS = 25000

let worker = null
let phase = 'idle'
let counter = 0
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
    const job = waiting.get(data.id)
    if (!job) return
    waiting.delete(data.id)
    clearTimeout(job.timer)
    data.type === 'result' ? job.resolve(data.result) : job.reject(new Error(data.message))
  }
  worker.onerror = (event) => {
    const error = new Error(event.message || 'The test runner stopped.')
    for (const [id, job] of waiting) { clearTimeout(job.timer); job.reject(error); waiting.delete(id) }
    worker = null
    setPhase('idle')
  }
  return worker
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
export function runTests(bundle, limit = LIMIT_MS) {
  const target = start()
  return new Promise((resolve, reject) => {
    const id = ++counter
    const timer = setTimeout(() => {
      waiting.delete(id)
      target.terminate()
      worker = null
      setPhase('idle')
      resolve({ timedOut: true, rows: [], seconds: limit / 1000 })
    }, phase === 'ready' ? limit : limit + 30000)  // the first run also pays for the download and the boot
    waiting.set(id, { resolve, reject, timer })
    target.postMessage({ type: 'run', id, bundle })
  })
}
