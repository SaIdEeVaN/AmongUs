import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { api, serverNow, session } from '../api.js'
import { getPreview } from '../preview.js'
import { checkDraft, forgetSent, noteSent, readDrafts, sentByUs, writeDrafts } from './drafts.js'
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

export function useWorkspace({ team, enabled, running, round, rev, teamLanguage, rt, hardStop, commsDown = false, toast }) {
  const [view, setView] = useState(null)          // the server's last answer for GET /api/workspace
  const [loadError, setLoadError] = useState('')
  const [drafts, setDrafts] = useState({})        // path -> text typed and not yet confirmed saved
  const [save, setSave] = useState({ state: 'saved', at: 0 })
  const [conflict, setConflict] = useState(null)  // { path, server: file } when the server's copy moved under unsaved typing
  const [run, setRun] = useState({ state: 'idle' })
  const [submitting, setSubmitting] = useState(false)
  const [acked, setAcked] = useState(() => { try { return new Set(JSON.parse(sessionStorage.getItem(`ws.ack.${round}`) || '[]')) } catch { return new Set() } })

  const [setAside, setSetAside] = useState(null)  // { path, content }: the copy a conflict choice dropped, until the team is sure
  // it outlives a reload and a visit to another screen, like the drafts do
  const keepAside = useCallback((next) => {
    setSetAside(next)
    try {
      if (next) tabStorage()?.setItem('ws.aside', JSON.stringify({ ...next, scope: workspace.current?.scope }))
      else tabStorage()?.removeItem('ws.aside')
    } catch { /* private mode or full: it stays on this screen */ }
  }, [])
  const draftsRef = useRef({})
  const conflictRef = useRef(null)
  const versions = useRef({})                      // path -> the version the server last confirmed to this screen
  const timestamps = useRef({})
  const workspace = useRef(null)
  const bearer = useRef(null)
  const alive = useRef(false)
  const [backedUp, setBackedUp] = useState(false)
  const [recovered, setRecovered] = useState(false)

  function tabStorage() {
    try { return getPreview() ? null : window.sessionStorage } catch { return null }
  }

  const commitDrafts = useCallback((next) => {
    draftsRef.current = next
    setDrafts(next)
    const files = Object.fromEntries(Object.entries(next).map(([path, content]) =>
      [path, { content, version: versions.current[path], updated_at: timestamps.current[path] }]))
    setBackedUp(writeDrafts(tabStorage(), workspace.current?.scope, files))
  }, [])
  const setDecision = useCallback((next) => {
    conflictRef.current = next
    setConflict(next)
  }, [])
  const stillSignedIn = () => !getPreview() && bearer.current && session.get('team')?.token === bearer.current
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
    const current = next.open && Number.isFinite(next.opened_at)
      ? { scope: JSON.stringify([team, round, next.language, next.opened_at]), openedAt: next.opened_at }
      : null
    const workspaceChanged = workspace.current?.scope !== current?.scope
    const changedLanguage = currentLanguage.current !== next.language
    if (workspaceChanged || changedLanguage || next.rev !== revSeen.current) invalidateRun()
    let pending = draftsRef.current
    if (changedLanguage && currentLanguage.current && Object.keys(pending).length) toast('A teammate changed the language. What you had typed but not saved in the old one was not kept.', 'err', 'NEW LANGUAGE')
    let restored = {}
    if (workspaceChanged || changedLanguage) {
      pending = {}
      versions.current = {}
      timestamps.current = {}
      workspace.current = current
      const who = session.get('team')
      bearer.current = who?.team?.id === team ? who.token : null
      if (bearer.current && current) restored = readDrafts(tabStorage(), current.scope)
      currentLanguage.current = next.language
      kit.current = null
      setTotal(0)
      setRun({ state: 'idle' })
      setRecovered(false)
      let kept = null
      try { kept = JSON.parse(tabStorage()?.getItem('ws.aside')) } catch { /* nothing kept */ }
      setSetAside(kept && kept.scope === current?.scope ? { path: kept.path, content: kept.content } : null)
    }
    setView(next)
    if (!next.open) {
      if (draftsRef.current !== pending) commitDrafts(pending)
      setDecision(null)
      return
    }

    let decision = null
    let recoveredCount = 0
    const hadDrafts = Object.keys(draftsRef.current).length > 0
    for (const file of next.files) {
      const stored = Object.hasOwn(restored, file.path) ? restored[file.path] : null
      const draft = stored || (Object.hasOwn(pending, file.path)
        ? { content: pending[file.path], version: versions.current[file.path], updated_at: timestamps.current[file.path] }
        : null)
      const state = checkDraft(file, draft, sentByUs(current.scope, file.path, file.content))
      if (state === 'ours') {
        versions.current[file.path] = file.version
        timestamps.current[file.path] = file.updated_at
        pending = { ...pending, [file.path]: draft.content }
      } else if (state === 'saved') {
        versions.current[file.path] = file.version
        timestamps.current[file.path] = file.updated_at
        if (Object.hasOwn(pending, file.path)) pending = omit(pending, file.path)
      } else {
        versions.current[file.path] = draft.version
        timestamps.current[file.path] = draft.updated_at
        if (stored) {
          pending = { ...pending, [file.path]: draft.content }
          recoveredCount++
        }
        if (state === 'conflict' && !decision) decision = { path: file.path, server: file }
      }
    }
    revSeen.current = next.rev
    if (pending !== draftsRef.current || Object.keys(restored).length) commitDrafts(pending)
    setDecision(decision)
    if (recoveredCount) setRecovered(true)
    if (Object.keys(pending).length) {
      setSave({ state: decision ? 'conflict' : next.locked ? 'locked' : 'dirty', at: 0 })
    } else if (workspaceChanged || hadDrafts || Object.keys(restored).length) {
      setSave({ state: 'saved', at: serverNow() * 1000 })
    }
  }, [team, round, invalidateRun, commitDrafts, setDecision, toast])

  const reload = useCallback(async () => {
    if (!enabled) return null
    const request = ++loading.current
    try {
      const next = await api('/api/workspace')
      if (request !== loading.current || (!getPreview() && session.get('team')?.team?.id !== team)) return null
      apply(next)
      setLoadError('')
      return next
    } catch (error) {
      if (request === loading.current) setLoadError(error.message)
      return null
    }
  }, [enabled, apply, team])

  const open = useCallback(async (language) => {
    if (Object.keys(draftsRef.current).length || saving.current || activeRun.current) return
    try {
      const next = await api('/api/workspace/open', { method: 'POST', body: typeof language === 'string' ? { language } : {} })
      if (!getPreview() && session.get('team')?.team?.id !== team) return
      ++loading.current
      apply(next)
      setLoadError('')
      setRun({ state: 'idle' })
    } catch (error) { toast(error.message, 'err') }
  }, [apply, toast, team])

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
  useEffect(() => { if (view?.open && teamLanguage && teamLanguage !== view.language) reload() }, [teamLanguage, view?.open, reload])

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
    if (!paths.length || !alive.current || !stillSignedIn()) return
    const savingWorkspace = workspace.current
    const savingBearer = bearer.current
    const current = () => alive.current && stillSignedIn() && bearer.current === savingBearer && workspace.current === savingWorkspace
    setSave((s) => ({ ...s, state: 'saving' }))
    let state = 'saved'
    try {
      for (const path of paths) {
        const sent = draftsRef.current[path]
        if (!current()) return
        if (sent === undefined || conflictRef.current?.path === path) continue
        try {
          noteSent(savingWorkspace?.scope, path, sent)
          const reply = await api('/api/workspace/file', { method: 'PUT', body: { round, language: currentLanguage.current, path, content: sent, base_version: versions.current[path],
            opened_at: savingWorkspace?.openedAt, base_updated_at: timestamps.current[path] } })
          if (!current()) return
          forgetSent(savingWorkspace?.scope, path)
          ++loading.current  // a GET started before this save cannot replace it
          versions.current[path] = reply.version
          timestamps.current[path] = reply.updated_at ?? reply.saved_at
          setView((v) => v && ({ ...v, can_switch: false, files: v.files.map((f) => (f.path === path ? { ...f, content: sent, version: reply.version, updated_at: timestamps.current[path], origin: 'edit', changed: true } : f)) }))
          if (draftsRef.current[path] === sent) commitDrafts(omit(draftsRef.current, path))  // typed more meanwhile? it stays a draft
        } catch (error) {
          if (!current()) return
          const theirs = error.status === 409 && error.data?.current
          if (theirs && (theirs.content === draftsRef.current[path] || sentByUs(savingWorkspace?.scope, path, theirs.content))) {
            // the server holds a copy this screen sent without hearing back: not a teammate, not a patch. Carry on from it.
            forgetSent(savingWorkspace?.scope, path)
            versions.current[path] = theirs.version
            timestamps.current[path] = theirs.updated_at
            setView((v) => v && ({ ...v, can_switch: false, files: v.files.map((f) => (f.path === path ? { ...f, ...theirs, changed: true } : f)) }))
            commitDrafts(theirs.content === draftsRef.current[path] ? omit(draftsRef.current, path) : draftsRef.current)  // anything newer goes on the next pass
          } else if (theirs) {
            setDecision({ path, server: error.data.current })
            break
          } else if (error.status === 423) { state = 'locked'; break }
          else {
            if (error.status === 409) reload()  // the round or the language moved on under this screen
            throw error
          }
        }
      }
      revSeen.current = sumVersions(versions.current)
      const left = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p).length
      if (left && state === 'saved') { state = 'dirty'; timer.current = setTimeout(flush, AUTOSAVE_MS) }  // typed while the save was on its way
      setSave({ state: conflictRef.current ? 'conflict' : state, at: serverNow() * 1000 })
    } catch (error) {
      if (!current()) return
      const retry = !error.status || error.status >= 500 || error.status === 429
      setSave({ state: 'error', at: serverNow() * 1000, message: error.message, retry })
      if (retry) timer.current = setTimeout(flush, Math.max(4000, (error.data?.retry_in || 0) * 1000))
    }
  }, [round, commitDrafts, setDecision, reload])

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
    setSave((s) => ({ ...s, state: conflictRef.current ? 'conflict' : 'dirty' }))
    clearTimeout(timer.current)
    timer.current = setTimeout(flush, AUTOSAVE_MS)
  }, [flush, commitDrafts, invalidateRun])

  // Write before navigation and attempt one last version-checked save. A failed
  // keepalive can be reconciled with the server on the next load of this tab.
  useEffect(() => {
    alive.current = true
    const send = () => {
      if (!stillSignedIn()) return
      for (const [path, content] of Object.entries(draftsRef.current)) {
        if (conflictRef.current?.path === path) continue
        noteSent(workspace.current?.scope, path, content)
        fetch('/api/workspace/file', {
          method: 'PUT', keepalive: true,
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${bearer.current}` },
          body: JSON.stringify({ round, language: currentLanguage.current, path, content, base_version: versions.current[path],
            opened_at: workspace.current?.openedAt, base_updated_at: timestamps.current[path] }),
        }).catch(() => {})
      }
    }
    const hide = () => { if (document.visibilityState === 'hidden') send() }
    document.addEventListener('visibilitychange', hide)
    window.addEventListener('pagehide', send)
    return () => {
      alive.current = false
      document.removeEventListener('visibilitychange', hide)
      window.removeEventListener('pagehide', send)
      clearTimeout(timer.current)
      send()
    }
  }, [round])

  useEffect(() => {
    if (!view?.open || !running || locked) return
    const retry = () => {
      if (Object.keys(draftsRef.current).length && !conflictRef.current) flush()
    }
    // Wait for the fresh version check before uploading anything from a reconnect.
    const online = async () => { if (await reload()) retry() }
    if (recovered) retry()
    window.addEventListener('online', online)
    return () => window.removeEventListener('online', online)
  }, [view?.open, view?.opened_at, language, running, locked, recovered, flush, reload])

  // the buzzer: whatever is typed goes to the server before the hard stop
  const nearStop = running && rt >= hardStop - 2
  useEffect(() => { if (nearStop && Object.keys(draftsRef.current).length) flush() }, [nearStop, flush])

  const resolveConflict = useCallback((choice) => {
    const current = conflictRef.current
    if (!current) return
    const { path, server } = current
    const mine = draftsRef.current[path]
    if (mine !== undefined && mine !== server.content) keepAside({ path, content: choice === 'server' ? mine : server.content })
    versions.current[path] = server.version
    timestamps.current[path] = server.updated_at
    if (choice === 'server') {
      commitDrafts(omit(draftsRef.current, path))
      setView((v) => v && ({ ...v, files: v.files.map((f) => (f.path === path ? { ...f, ...server } : f)) }))
      if (!Object.keys(draftsRef.current).length) setSave({ state: 'saved', at: serverNow() * 1000 })
    }
    setDecision(null)
    if (choice === 'mine') {
      commitDrafts(draftsRef.current)  // persist the user's explicit choice of the new base
      flush()
    } else reload().then((next) => { if (next && !conflictRef.current) flush() })
  }, [flush, reload, commitDrafts, setDecision])

  // A conflict nobody answered by the hard stop: upload what is on the team's screen. Not when the other side is a patch,
  // or waiting out the clock would be a way to drop a sabotage.
  useEffect(() => {
    if (nearStop && conflictRef.current && conflictRef.current.server.origin !== 'patch') resolveConflict('mine')
  }, [nearStop, conflict, resolveConflict])

  const restoreSetAside = useCallback(() => {
    if (!setAside) return
    const { path, content } = setAside
    const now = draftsRef.current[path] ?? view?.files.find((f) => f.path === path)?.content
    keepAside(now === undefined ? null : { path, content: now })  // a swap: what was on screen can be brought back the same way
    edit(path, content)
  }, [setAside, view?.files, edit, keepAside])

  // ----------------------------------------------------------------------------------------------- run, submit
  const files = useMemo(() => (view?.files || []).map((f) => ({ ...f, content: drafts[f.path] ?? f.content, dirty: drafts[f.path] !== undefined })), [view?.files, drafts])

  const onServer = view?.runs_on === 'server'
  const runCode = useCallback(async (options) => {
    if (activeRun.current || !running || !view?.open || commsDown || (onServer && (!view.code_runs || locked))) return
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
      if (raw.superseded) return
      if (raw.timedOut) return setRun({ state: 'timeout', at: serverNow() * 1000 })
      const summary = summarize(raw.rows, tests)
      setRun({ state: 'done', ...summary, seconds: raw.seconds, line: raw.summary, compile: raw.compile || [], at: serverNow() * 1000 })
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
  }, [running, view, commsDown, onServer, locked, round, language, files, kitPath, flush, reload])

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
    if (sub?.status === 'error' && sub.id !== toldScored.current) {
      toldScored.current = sub.id
      toast('Your upload could not be scored. Press Submit fix again, and tell your moderator if it keeps happening.', 'err', 'NOT SCORED')
    } else if (sub?.status === 'scored' && sub.id !== toldScored.current) {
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
    save, drafts, backedUp, recovered, conflict, resolveConflict, setAside, restoreSetAside, forgetSetAside: () => keepAside(null), edit, flush, openWorkspace: open, reload,
    run, runCode, submit, submitting, total: run.total || total,
    language, languages: view?.languages || [{ id: 'python', label: 'Python' }], canSwitch: !!view?.can_switch && !Object.keys(drafts).length && run.state !== 'running',
    onServer, codeRuns: view ? view.code_runs !== false : true,
  }
}
