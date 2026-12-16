import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { api, session } from '../api.js'
import { onRunnerPhase, runTests, runnerPhase, warm } from './runner.js'
import { runCompiled } from './queue.js'
import { summarize } from './results.js'

// Everything the Mission console does with a team's code, in one hook: the server's copy of the files, what has been typed but not yet saved,
// the autosave (with the version rule that stops a save from overwriting a patch), the patches that land, Run code, and Submit.
// Python runs in the browser and the server never runs it; it stores the files, applies sabotage and hands the zip to the scorer, exactly as
// for a laptop. Java cannot run in a browser, so its Run code saves first and asks the server to run the visible tests in its sandbox.

const AUTOSAVE_MS = 1600
const POLL_SCORING_MS = 2000

const omit = (object, key) => { const { [key]: _gone, ...rest } = object; return rest }
const sumVersions = (versions) => Object.values(versions).reduce((a, b) => a + b, 0)

/** Which lines of `content` a landed patch added: the added lines whose exact text is still there. Fix the line and its mark goes away. */
export function patchedLinesOf(path, content, patches) {
  const added = new Set()
  for (const patch of patches || []) {
    if (patch.status !== 'applied' || !patch.files.includes(path)) continue
    let inside = false
    for (const line of patch.diff.split('\n')) {
      if (line.startsWith('+++ b/')) inside = line.slice(6).trim() === path
      else if (inside && line.startsWith('+') && !line.startsWith('+++')) added.add(line.slice(1).replace(/\s+$/, ''))
    }
  }
  if (!added.size) return []
  const out = []
  content.split('\n').forEach((text, index) => { if (added.has(text.replace(/\s+$/, ''))) out.push(index + 1) })
  return out
}

export const useRunnerPhase = () => useSyncExternalStore(onRunnerPhase, runnerPhase, () => 'idle')

/** Start downloading and booting the in-browser Python as soon as the team could need it. */
export function useWarmRunner(enabled) {
  useEffect(() => { if (enabled) warm() }, [enabled])
}

export function useWorkspace({ enabled, running, round, rev, rt, hardStop, toast }) {
  const [view, setView] = useState(null)          // the server's last answer for GET /api/workspace
  const [loadError, setLoadError] = useState('')
  const [drafts, setDrafts] = useState({})        // path -> text typed and not yet confirmed saved
  const [save, setSave] = useState({ state: 'saved', at: 0 })
  const [conflict, setConflict] = useState(null)  // { path, server: file } when the server's copy moved under unsaved typing
  const [run, setRun] = useState({ state: 'idle' })
  const [submitting, setSubmitting] = useState(false)
  const [acked, setAcked] = useState(() => { try { return new Set(JSON.parse(sessionStorage.getItem(`ws.ack.${round}`) || '[]')) } catch { return new Set() } })

  const draftsRef = useRef({})
  const commitDrafts = useCallback((next) => { draftsRef.current = next; setDrafts(next) }, [])  // the ref and the state change together
  const conflictRef = useRef(null); conflictRef.current = conflict
  const versions = useRef({})                      // path -> the version the server last confirmed to this screen
  const revSeen = useRef(0)                        // the workspace revision this screen already knows, so its own saves do not trigger a refetch
  const timer = useRef(0)
  const saving = useRef(null)
  const activeRun = useRef(null)
  const currentLanguage = useRef(null)
  const loading = useRef(0)
  const seenPatches = useRef(new Set())
  const toldScored = useRef(null)                  // the submission already announced; null until the first answer arrives
  const kit = useRef(null)
  const lastReport = useRef(0)
  const [total, setTotal] = useState(0)             // how many visible tests this round has

  const invalidateRun = useCallback(() => {
    if (activeRun.current) {
      activeRun.current.abort()
      activeRun.current = null
      setRun({ state: 'stale' })
    } else setRun((old) => old.state === 'done' && !old.stale ? { ...old, stale: true } : old)
  }, [])
  useEffect(() => () => activeRun.current?.abort(), [])
  const locked = !running || !enabled || rt >= hardStop || !!view?.locked
  useEffect(() => { if (locked && activeRun.current) invalidateRun() }, [locked, invalidateRun])

  // ----------------------------------------------------------------------------------------------- loading
  const apply = useCallback((next) => {
    if (next.round !== round) return
    const changedLanguage = currentLanguage.current !== next.language
    if (changedLanguage || next.rev !== revSeen.current) invalidateRun()
    if (changedLanguage) {
      versions.current = {}
      currentLanguage.current = next.language
      kit.current = null
      setTotal(0)
      setRun({ state: 'idle' })
    }
    setView(next)
    if (!next.open) return
    for (const file of next.files) {
      const typed = draftsRef.current[file.path]
      if (typed === undefined) versions.current[file.path] = file.version  // nothing unsaved: the server's copy wins, and a patch just shows up
      else if (versions.current[file.path] !== file.version && typed !== file.content) setConflict((old) => old || { path: file.path, server: file })
    }
    revSeen.current = next.rev
  }, [round, invalidateRun])

  const reload = useCallback(async () => {
    if (!enabled) return null
    const request = ++loading.current
    try {
      const next = await api('/api/workspace')
      if (request !== loading.current) return null
      apply(next)
      setLoadError('')
      return next
    } catch (error) {
      if (request === loading.current) setLoadError(error.message)
      return null
    }
  }, [enabled, apply])

  const open = useCallback(async (language) => {
    if (Object.keys(draftsRef.current).length || saving.current || activeRun.current) return
    try {
      const next = await api('/api/workspace/open', { method: 'POST', body: typeof language === 'string' ? { language } : {} })
      ++loading.current
      apply(next)
      setLoadError('')
      setRun({ state: 'idle' })
    } catch (error) { toast(error.message, 'err') }
  }, [apply, toast])

  useEffect(() => { if (enabled && running) reload() }, [enabled, running, round, reload])
  // the kit (the visible tests, conftest and pytest.ini) is the same for every team: fetch it once the workspace is open
  const language = view?.language || 'python'
  const kitPath = `/api/workspace/kit?round=${round}&language=${encodeURIComponent(language)}`
  const kitFresh = (k) => k && k.round === round && (k.language || 'python') === language
  useEffect(() => {
    if (!view?.open || kitFresh(kit.current)) return
    const controller = new AbortController()
    api(kitPath, { signal: controller.signal }).then((k) => {
      if (kitFresh(k) && !controller.signal.aborted) { kit.current = k; setTotal(k.visible_ids.length) }
    }).catch(() => {})
    return () => controller.abort()
  }, [view?.open, round, language])
  // the team state carries a revision number: a patch landed (or a teammate saved) when it is not the one this screen knows
  useEffect(() => { if (view?.open && rev && rev !== revSeen.current) reload() }, [rev, view?.open, reload])

  // a patch that landed: say so once, loudly
  useEffect(() => {
    for (const patch of view?.patches || []) {
      if (seenPatches.current.has(patch.event)) continue
      seenPatches.current.add(patch.event)
      if (!view.open) continue
      const where = patch.files.map((f) => f.split('/').pop()).join(', ')
      if (patch.status === 'applied') toast(`A patch landed in ${where}. Read the diff before you trust it.`, 'err', 'PATCH LANDED')
      else if (patch.status === 'conflict') toast(`A patch could not merge with your edits in ${where}. A moderator will apply it by hand.`, 'err', 'PATCH CONFLICT')
    }
  }, [view?.patches, view?.open, toast])

  // ----------------------------------------------------------------------------------------------- saving
  const saveDrafts = useCallback(async () => {
    const paths = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p)
    if (!paths.length) return
    setSave((s) => ({ ...s, state: 'saving' }))
    let state = 'saved'
    try {
      for (const path of paths) {
        const sent = draftsRef.current[path]
        if (sent === undefined) continue
        try {
          const reply = await api('/api/workspace/file', { method: 'PUT', body: { round, language: currentLanguage.current, path, content: sent, base_version: versions.current[path] } })
          ++loading.current  // a GET started before this save cannot replace it
          versions.current[path] = reply.version
          setView((v) => v && ({ ...v, can_switch: false, files: v.files.map((f) => (f.path === path ? { ...f, content: sent, version: reply.version, origin: 'edit', changed: true } : f)) }))
          if (draftsRef.current[path] === sent) commitDrafts(omit(draftsRef.current, path))  // typed more meanwhile? it stays a draft
        } catch (error) {
          if (error.status === 409 && error.data?.current) {
            conflictRef.current = { path, server: error.data.current }
            setConflict(conflictRef.current)
          } else if (error.status === 423) { state = 'locked'; break }
          else throw error
        }
      }
      revSeen.current = sumVersions(versions.current)
      const left = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p).length
      if (left && state === 'saved') { state = 'dirty'; timer.current = setTimeout(flush, AUTOSAVE_MS) }  // typed while the save was on its way
      setSave({ state: conflictRef.current ? 'conflict' : state, at: Date.now() })
    } catch (error) {
      setSave({ state: 'error', at: Date.now(), message: error.message })
      timer.current = setTimeout(flush, 4000)  // the network blinked: try again, the draft is still here
    }
  }, [round, commitDrafts])

  // Run and Submit must wait for an in-flight autosave before they can use the saved revision.
  const flush = useCallback(async () => {
    if (saving.current) await saving.current
    clearTimeout(timer.current)
    if (!saving.current && Object.keys(draftsRef.current).length) {
      saving.current = saveDrafts().finally(() => { saving.current = null })
    }
    await saving.current
    return !conflictRef.current && Object.keys(draftsRef.current).length === 0
  }, [saveDrafts])

  const edit = useCallback((path, content) => {
    invalidateRun()
    commitDrafts({ ...draftsRef.current, [path]: content })
    setSave((s) => ({ ...s, state: 'dirty' }))
    clearTimeout(timer.current)
    timer.current = setTimeout(flush, AUTOSAVE_MS)
  }, [flush, commitDrafts, invalidateRun])

  // leaving the screen, the tab or the page with unsaved typing: send it now, and let it finish after the page is gone
  useEffect(() => {
    const send = () => {
      const who = session.get('team')
      for (const [path, content] of Object.entries(draftsRef.current)) {
        if (conflictRef.current?.path === path) continue
        try { fetch('/api/workspace/file', { method: 'PUT', keepalive: true, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${who?.token || ''}` }, body: JSON.stringify({ round, language: currentLanguage.current, path, content, base_version: versions.current[path] }) }) } catch { /* nothing more to do */ }
      }
    }
    const hide = () => { if (document.visibilityState === 'hidden') send() }
    document.addEventListener('visibilitychange', hide)
    window.addEventListener('pagehide', send)
    return () => { document.removeEventListener('visibilitychange', hide); window.removeEventListener('pagehide', send); clearTimeout(timer.current); send() }
  }, [])

  // the buzzer: whatever is typed goes to the server before the hard stop
  const nearStop = running && rt >= hardStop - 2
  useEffect(() => { if (nearStop && Object.keys(draftsRef.current).length) flush() }, [nearStop, flush])

  const resolveConflict = useCallback((choice) => {
    const current = conflictRef.current
    if (!current) return
    const { path, server } = current
    versions.current[path] = server.version
    if (choice === 'server') {
      commitDrafts(omit(draftsRef.current, path))
      setView((v) => v && ({ ...v, files: v.files.map((f) => (f.path === path ? { ...f, ...server } : f)) }))
    }
    setConflict(null)
    conflictRef.current = null
    if (choice === 'mine') flush()
    else reload()
  }, [flush, reload, commitDrafts])

  // ----------------------------------------------------------------------------------------------- run, submit
  const files = useMemo(() => (view?.files || []).map((f) => ({ ...f, content: drafts[f.path] ?? f.content, dirty: drafts[f.path] !== undefined })), [view?.files, drafts])

  const onServer = view?.runs_on === 'server'
  const runCode = useCallback(async (options) => {
    if (activeRun.current || !running || !view?.open || (onServer && (!view.code_runs || locked))) return
    const controller = new AbortController()
    activeRun.current = controller
    const { signal } = controller
    const progress = (next) => { if (!signal.aborted) setRun({ state: 'running', ...next }) }
    progress({ stage: 'preparing' })
    try {
      const tests = kitFresh(kit.current) ? kit.current : await api(kitPath, { signal })
      signal.throwIfAborted()
      if (!kitFresh(tests)) throw new Error('The round changed. Wait for the next release.')
      kit.current = tests
      let raw
      if (onServer) {
        if (!await flush()) throw new Error('Save your changes and resolve any conflicts before running tests.')
        signal.throwIfAborted()
        const snapshot = { round, rev: revSeen.current, language }
        raw = await runCompiled(api, snapshot, signal, progress)
      } else {
        const bundle = { ...tests.files }
        for (const f of files) bundle[f.path] = f.content
        raw = await runTests({ files: bundle })
      }
      signal.throwIfAborted()
      if (raw.timedOut) return setRun({ state: 'timeout', at: Date.now() })
      const summary = summarize(raw.rows, tests)
      setRun({ state: 'done', ...summary, seconds: raw.seconds, line: raw.summary, compile: raw.compile || [], at: Date.now() })
      if (options?.report !== false && Date.now() - lastReport.current > 3000) {
        lastReport.current = Date.now()
        api('/api/workspace/test-report', { method: 'POST', body: { modules: summary.modules } }).catch(() => {})
      }
    } catch (error) {
      if (signal.aborted) return
      if (error.status === 409 || error.status === 423) {
        setRun({ state: 'stale', message: error.message })
        reload()
      } else setRun({ state: 'error', message: error.message })
    } finally {
      if (activeRun.current === controller) activeRun.current = null
    }
  }, [running, view, onServer, locked, round, language, files, kitPath, flush, reload])

  const submit = useCallback(async () => {
    setSubmitting(true)
    try {
      if (!await flush()) throw new Error('Save your changes and resolve any conflicts before submitting.')
      const reply = await api('/api/workspace/submit', { method: 'POST', body: { round, language } })
      toast(reply.repeated ? 'Nothing changed since your last upload, so it was not sent again.' : 'Uploaded. The sandbox is scoring your code…', 'ok', reply.repeated ? 'ALREADY SENT' : 'SUBMITTED')
      await reload()
    } catch (error) { toast(error.message, 'err', error.status === 429 ? 'EASY' : 'NOT SENT') } finally { setSubmitting(false) }
  }, [flush, reload, toast, round, language])

  // after an upload: ask until the sandbox has scored it, then say so once
  const pending = view?.submission && ['queued', 'running'].includes(view.submission.status)
  useEffect(() => {
    if (!pending) return undefined
    const id = setInterval(reload, POLL_SCORING_MS)
    return () => clearInterval(id)
  }, [pending, reload])
  useEffect(() => {
    if (!view) return
    const sub = view.submission
    if (toldScored.current === null) { toldScored.current = sub?.status === 'scored' ? sub.id : 0; return }  // the first answer is history: never announce it
    if (sub?.status === 'scored' && sub.id !== toldScored.current) {
      toldScored.current = sub.id
      toast(sub.summary ? `${sub.summary.hidden_passed} hidden checks passed${sub.summary.visible_green ? ', visible tests green' : ''}.` : 'Scored.', 'ok', 'TASK COMPLETED')
    }
  }, [view, toast])

  const ack = useCallback((id) => {
    setAcked((old) => {
      const next = new Set(old).add(id)
      try { sessionStorage.setItem(`ws.ack.${round}`, JSON.stringify([...next])) } catch { /* private mode */ }
      return next
    })
  }, [round])

  const newPatches = (view?.patches || []).filter((p) => !acked.has(p.event)).reverse()

  return {
    enabled, open: !!view?.open, loaded: view !== null, loadError, files, patches: view?.patches || [], newPatches, ack,
    locked: !!view?.locked, submission: view?.submission || null, uploads: view ? view.uploads !== false : true,
    save, drafts, conflict, resolveConflict, edit, flush, openWorkspace: open, reload,
    run, runCode, submit, submitting, total: run.total || total,
    language, languages: view?.languages || [{ id: 'python', label: 'Python' }], canSwitch: !!view?.can_switch && !Object.keys(drafts).length && run.state !== 'running',
    onServer, codeRuns: view ? view.code_runs !== false : true,
  }
}
