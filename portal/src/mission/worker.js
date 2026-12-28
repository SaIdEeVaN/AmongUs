// The test runner's home: a module Web Worker that boots Pyodide from files the game server serves (no CDN, no internet), unpacks pytest,
// and answers { type: 'run', id, bundle } with real pytest results. It is terminated from outside if a team's code never returns.
import runnerSource from './runner.py?raw'

const BASE = import.meta.env.BASE_URL
const RUNTIME = 'pyodide-314.0.8'
const WHEELS = ['iniconfig-2.3.0', 'packaging-26.1', 'pluggy-1.6.0', 'pygments-2.20.0', 'pytest-9.0.2']

let booting = null
let python = null

const say = (message) => self.postMessage(message)

async function boot() {
  say({ type: 'status', phase: 'download' })
  const root = `${BASE}runtime/`
  const { loadPyodide } = await import(/* @vite-ignore */ `${root}${RUNTIME}/pyodide.mjs`)
  const py = await loadPyodide({ indexURL: `${root}${RUNTIME}/` })
  say({ type: 'status', phase: 'unpack' })
  const site = py.runPython("import sysconfig; sysconfig.get_paths()['purelib']")
  const archives = await Promise.all(WHEELS.map(async (name) => {
    const reply = await fetch(`${root}wheels/${name}-py3-none-any.whl`)
    if (!reply.ok) throw new Error(`Could not load ${name} (${reply.status}).`)
    return reply.arrayBuffer()
  }))
  for (const buffer of archives) await py.unpackArchive(buffer, 'wheel', { extractDir: site })
  py.runPython(runnerSource)
  python = py
  say({ type: 'status', phase: 'ready' })
}

self.onmessage = async ({ data }) => {
  try {
    booting ||= boot()
    await booting
    if (data.type === 'run') {
      const run = python.globals.get('run')
      const result = JSON.parse(run(JSON.stringify(data.bundle)))
      run.destroy?.()
      say({ type: 'result', id: data.id, result })
    }
  } catch (error) {
    booting = null
    say({ type: 'error', id: data.id, message: String(error?.message || error).split('\n').filter(Boolean).slice(-2).join(' ') })
  }
}
