import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { apiUrl, liveApi, liveSession, serverNow, type ApiError } from '@/services/liveClient';
import {
  checkDraft,
  forgetSent,
  getDraftStorage,
  noteSent,
  readAside,
  readDrafts,
  sentByUs,
  writeAside,
  writeDrafts,
} from '@/mission/drafts.js';
import { onRunnerPhase, runTests, runnerPhase, warm } from '@/mission/runner.js';
import { runCompiled } from '@/mission/queue.js';
import { summarize, type SummarizedTest } from '@/mission/results.js';

export interface WorkspaceFile {
  path: string;
  module: string;
  content: string;
  version: number;
  origin: string;
  changed: boolean;
  updated_at: number;
}

export interface WorkspacePatch {
  event: number;
  window: number;
  status: string;
  detail?: string;
  at?: number;
  files: string[];
  diff: string;
}

export interface WorkspaceSubmission {
  id: number;
  status: string;
  late?: boolean;
  summary?: { hidden_passed?: number; visible_green?: boolean };
  passed?: number;
  total?: number;
}

export interface WorkspaceResponse {
  enabled: boolean;
  open: boolean;
  locked?: boolean;
  available?: boolean;
  status: string;
  round: number;
  language: string;
  languages: { id: string; label: string; compiled: boolean }[];
  rev: number;
  opened_at?: number;
  can_switch?: boolean;
  files?: WorkspaceFile[];
  patches?: WorkspacePatch[];
  submission?: WorkspaceSubmission | null;
  uploads?: boolean;
  hard_stop?: number;
  runs_on?: 'server' | 'browser';
  code_runs?: boolean;
}

interface WorkspaceKit {
  round: number;
  etag: string;
  files: Record<string, string>;
  module_map?: Record<string, string>;
  editable?: string[];
  visible_ids: string[];
  language?: string;
}

export interface SaveStatus {
  state: 'saved' | 'saving' | 'dirty' | 'error' | 'conflict' | 'locked';
  at: number;
  message?: string;
  retry?: boolean;
}

export interface RunStatus {
  state: 'idle' | 'running' | 'done' | 'timeout' | 'stale' | 'error';
  stage?: string;
  ahead?: number;
  retryAt?: number;
  tests?: SummarizedTest[];
  modules?: Record<string, { passed: number; failed: number }>;
  passed?: number;
  failed?: number;
  total?: number;
  seconds?: number;
  line?: string;
  compile?: { file: string; line: number; message: string }[];
  at?: number;
  stale?: boolean;
  message?: string;
}

export interface ConflictState {
  path: string;
  server: WorkspaceFile;
}

const AUTOSAVE_MS = 1200;
const POLL_SCORING_MS = 2000;

const omitKey = <T,>(obj: Record<string, T>, key: string): Record<string, T> => {
  const { [key]: _gone, ...rest } = obj;
  return rest;
};

const sumVersions = (versions: Record<string, number>): number =>
  Object.values(versions).reduce((a, b) => a + b, 0);

/** Lines currently present in `content` that were added by an applied sabotage patch. */
export function patchedLinesOf(path: string, content: string, patches: WorkspacePatch[] | undefined): number[] {
  const added = new Set<string>();
  for (const patch of patches || []) {
    if (patch.status !== 'applied' || !patch.files.includes(path)) continue;
    let inside = false;
    for (const line of patch.diff.split('\n')) {
      if (line.startsWith('+++ b/')) inside = line.slice(6).trim() === path;
      else if (inside && line.startsWith('+') && !line.startsWith('+++')) {
        const trimmed = line.slice(1).replace(/\s+$/, '');
        if (trimmed) added.add(trimmed);
      }
    }
  }
  if (!added.size) return [];
  const out: number[] = [];
  content.split('\n').forEach((text, index) => {
    if (added.has(text.replace(/\s+$/, ''))) out.push(index + 1);
  });
  return out;
}

export const useRunnerPhase = () => useSyncExternalStore(onRunnerPhase, runnerPhase, () => 'idle');

export interface UseMissionWorkspaceArgs {
  teamId?: string;
  enabled: boolean;
  running: boolean;
  round: number;
  rev?: number;
  teamLanguage?: string | null;
  rt: number;
  hardStop: number;
  onToast: (title: string, message: string, tone: 'success' | 'danger' | 'cyan' | 'gold') => void;
  onTaskSound?: () => void;
}

export function useMissionWorkspace({
  teamId,
  enabled,
  running,
  round,
  rev,
  teamLanguage,
  rt,
  hardStop,
  onToast,
  onTaskSound,
}: UseMissionWorkspaceArgs) {
  const [view, setView] = useState<WorkspaceResponse | null>(null);
  const [loadError, setLoadError] = useState('');
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [save, setSave] = useState<SaveStatus>({ state: 'saved', at: 0 });
  const [conflict, setConflict] = useState<ConflictState | null>(null);
  const [run, setRun] = useState<RunStatus>({ state: 'idle' });
  const [submitting, setSubmitting] = useState(false);
  const [recovered, setRecovered] = useState(false);
  const [backedUp, setBackedUp] = useState(false);
  const [setAside, setSetAside] = useState<{ path: string; content: string } | null>(null);
  const [total, setTotal] = useState(0);
  const [acked, setAcked] = useState<Set<number>>(() => {
    try {
      const raw = window.sessionStorage.getItem(`ws.ack.${round}`);
      return new Set(raw ? (JSON.parse(raw) as number[]) : []);
    } catch {
      return new Set();
    }
  });

  const draftsRef = useRef<Record<string, string>>({});
  const conflictRef = useRef<ConflictState | null>(null);
  const versionsRef = useRef<Record<string, number>>({});
  const timestampsRef = useRef<Record<string, number>>({});
  const workspaceRef = useRef<{ scope: string; openedAt: number } | null>(null);
  const bearerRef = useRef<string | null>(null);
  const currentLangRef = useRef<string | null>(null);
  const aliveRef = useRef(true);
  const revSeenRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const savingRef = useRef<Promise<void> | null>(null);
  const activeRunRef = useRef<AbortController | null>(null);
  const loadingRef = useRef(0);
  const seenPatchesRef = useRef<Set<number>>(new Set());
  const toldScoredRef = useRef<number | null>(null);
  const kitRef = useRef<WorkspaceKit | null>(null);
  const lastReportRef = useRef(0);

  const storage = getDraftStorage();

  const keepAside = useCallback(
    (next: { path: string; content: string } | null) => {
      setSetAside(next);
      writeAside(storage, workspaceRef.current?.scope, next);
    },
    [storage],
  );

  const commitDrafts = useCallback(
    (next: Record<string, string>) => {
      draftsRef.current = next;
      setDrafts(next);
      const serialized = Object.fromEntries(
        Object.entries(next).map(([path, content]) => [
          path,
          {
            content,
            version: versionsRef.current[path] ?? 1,
            updated_at: timestampsRef.current[path] ?? 0,
          },
        ]),
      );
      setBackedUp(writeDrafts(storage, workspaceRef.current?.scope, serialized));
    },
    [storage],
  );

  const setDecision = useCallback((next: ConflictState | null) => {
    conflictRef.current = next;
    setConflict(next);
  }, []);

  const stillSignedIn = useCallback(
    () => Boolean(bearerRef.current && liveSession.getTeam()?.token === bearerRef.current),
    [],
  );

  const invalidateRun = useCallback(() => {
    if (activeRunRef.current) {
      activeRunRef.current.abort();
      activeRunRef.current = null;
      setRun({ state: 'stale' });
    } else {
      setRun((old) => (old.state === 'done' && !old.stale ? { ...old, stale: true } : old));
    }
  }, []);

  useEffect(() => () => activeRunRef.current?.abort(), []);

  const locked = !running || !enabled || rt >= hardStop || Boolean(view?.locked);
  useEffect(() => {
    if (locked && activeRunRef.current) invalidateRun();
  }, [locked, invalidateRun]);

  // Warm the offline Pyodide WebWorker once a Python browser workspace opens.
  useEffect(() => {
    if (view?.open && view.runs_on !== 'server') {
      warm();
    }
  }, [view?.open, view?.runs_on]);

  const apply = useCallback(
    (next: WorkspaceResponse) => {
      if (next.round !== round) return;
      const current =
        next.open && Number.isFinite(next.opened_at)
          ? {
              scope: JSON.stringify([teamId, round, next.language, next.opened_at]),
              openedAt: next.opened_at as number,
            }
          : null;
      const workspaceChanged = workspaceRef.current?.scope !== current?.scope;
      const changedLanguage = Boolean(currentLangRef.current && currentLangRef.current !== next.language);
      if (workspaceChanged || changedLanguage || next.rev !== revSeenRef.current) {
        invalidateRun();
      }

      let pending = draftsRef.current;
      if (changedLanguage && Object.keys(pending).length) {
        onToast(
          'LANGUAGE CHANGED',
          'Unsaved edits from the previous language were cleared.',
          'gold',
        );
      }

      let restored: Record<string, { content: string; version: number; updated_at: number }> = {};
      if (workspaceChanged || changedLanguage) {
        pending = {};
        versionsRef.current = {};
        timestampsRef.current = {};
        workspaceRef.current = current;
        const who = liveSession.getTeam();
        bearerRef.current = who && who.team?.id === teamId ? who.token : null;
        if (bearerRef.current && current) {
          restored = readDrafts(storage, current.scope);
        }
        currentLangRef.current = next.language;
        kitRef.current = null;
        setTotal(0);
        setRun({ state: 'idle' });
        setRecovered(false);
        setSetAside(readAside(storage, current?.scope));
      }

      setView(next);
      if (!next.open || !next.files) {
        if (draftsRef.current !== pending) commitDrafts(pending);
        setDecision(null);
        return;
      }

      let decision: ConflictState | null = null;
      let recoveredCount = 0;
      const hadDrafts = Object.keys(draftsRef.current).length > 0;
      const hasKey = (obj: object, key: string) => Object.prototype.hasOwnProperty.call(obj, key);
      for (const file of next.files) {
        const stored = hasKey(restored, file.path) ? restored[file.path] : null;
        const draft =
          stored ||
          (hasKey(pending, file.path)
            ? {
                content: pending[file.path],
                version: versionsRef.current[file.path] ?? file.version,
                updated_at: timestampsRef.current[file.path] ?? file.updated_at,
              }
            : null);
        const state = checkDraft(
          file,
          draft,
          sentByUs(current?.scope, file.path, file.content),
        );
        if (state === 'ours' && draft) {
          versionsRef.current[file.path] = file.version;
          timestampsRef.current[file.path] = file.updated_at;
          pending = { ...pending, [file.path]: draft.content };
        } else if (state === 'saved') {
          versionsRef.current[file.path] = file.version;
          timestampsRef.current[file.path] = file.updated_at;
          if (hasKey(pending, file.path)) pending = omitKey(pending, file.path);
        } else if (draft) {
          versionsRef.current[file.path] = draft.version;
          timestampsRef.current[file.path] = draft.updated_at;
          if (stored) {
            pending = { ...pending, [file.path]: draft.content };
            recoveredCount += 1;
          }
          if (state === 'conflict' && !decision) {
            decision = { path: file.path, server: file };
          }
        }
      }

      revSeenRef.current = next.rev;
      if (pending !== draftsRef.current || Object.keys(restored).length) {
        commitDrafts(pending);
      }
      setDecision(decision);
      if (recoveredCount) {
        setRecovered(true);
        onToast(
          'DRAFT RECOVERED',
          `Restored ${recoveredCount} unsaved file${recoveredCount === 1 ? '' : 's'} after refresh/reconnect.`,
          'cyan',
        );
      }
      if (Object.keys(pending).length) {
        setSave({ state: decision ? 'conflict' : next.locked ? 'locked' : 'dirty', at: 0 });
      } else if (workspaceChanged || hadDrafts || Object.keys(restored).length) {
        setSave({ state: 'saved', at: serverNow() * 1000 });
      }
    },
    [teamId, round, storage, invalidateRun, commitDrafts, setDecision, onToast],
  );

  const reload = useCallback(async (): Promise<WorkspaceResponse | null> => {
    if (!enabled) return null;
    const reqId = ++loadingRef.current;
    try {
      const next = await liveApi<WorkspaceResponse>('/api/workspace');
      if (reqId !== loadingRef.current || liveSession.getTeam()?.team?.id !== teamId) return null;
      apply(next);
      setLoadError('');
      return next;
    } catch (e) {
      if (reqId === loadingRef.current) setLoadError((e as Error).message);
      return null;
    }
  }, [enabled, apply, teamId]);

  const openWorkspace = useCallback(
    async (language?: string) => {
      if (Object.keys(draftsRef.current).length || savingRef.current || activeRunRef.current) return;
      try {
        const next = await liveApi<WorkspaceResponse>('/api/workspace/open', {
          method: 'POST',
          body: typeof language === 'string' ? { language } : {},
        });
        if (liveSession.getTeam()?.team?.id !== teamId) return;
        ++loadingRef.current;
        apply(next);
        setLoadError('');
        setRun({ state: 'idle' });
        onToast('WORKSPACE READY', 'Round codebase loaded for in-browser coding.', 'success');
      } catch (e) {
        onToast('WORKSPACE ERROR', (e as Error).message, 'danger');
      }
    },
    [apply, onToast, teamId],
  );

  useEffect(() => {
    if (enabled) void reload();
  }, [enabled, running, round, reload]);

  const language = view?.language || 'python';
  const kitPath = `/api/workspace/kit?round=${round}&language=${encodeURIComponent(language)}`;
  const kitFresh = (k: WorkspaceKit | null) =>
    Boolean(k && k.round === round && (k.language || 'python') === language);

  useEffect(() => {
    if (!view?.open || kitFresh(kitRef.current)) return;
    const ctrl = new AbortController();
    liveApi<WorkspaceKit>(kitPath, { signal: ctrl.signal })
      .then((k) => {
        if (kitFresh(k) && !ctrl.signal.aborted) {
          kitRef.current = k;
          setTotal(k.visible_ids.length);
        }
      })
      .catch(() => {
        // retry lazily when Run Tests is clicked
      });
    return () => ctrl.abort();
  }, [view?.open, round, language, kitPath]);

  useEffect(() => {
    if (view?.open && rev && rev !== revSeenRef.current) {
      void reload();
    }
  }, [rev, view?.open, reload]);

  useEffect(() => {
    if (view?.open && teamLanguage && teamLanguage !== view.language) {
      void reload();
    }
  }, [teamLanguage, view?.open, view?.language, reload]);

  useEffect(() => {
    for (const patch of view?.patches || []) {
      if (seenPatchesRef.current.has(patch.event)) continue;
      seenPatchesRef.current.add(patch.event);
      if (!view?.open) continue;
      const where = patch.files.map((f) => f.split('/').pop()).join(', ');
      if (patch.status === 'applied') {
        onToast(
          'PATCH LANDED',
          `Incoming patch updated ${where}. Review the diff carefully.`,
          'danger',
        );
      } else if (patch.status === 'conflict') {
        onToast(
          'PATCH CONFLICT',
          `A patch could not merge cleanly into ${where}. Your edit was kept.`,
          'gold',
        );
      }
    }
  }, [view?.patches, view?.open, onToast]);

  const flushRef = useRef<() => Promise<boolean>>(async () => true);

  const saveDrafts = useCallback(async () => {
    const paths = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p);
    if (!paths.length || !aliveRef.current || !stillSignedIn()) return;
    const savingWorkspace = workspaceRef.current;
    const savingBearer = bearerRef.current;
    const isCurrent = () =>
      aliveRef.current &&
      stillSignedIn() &&
      bearerRef.current === savingBearer &&
      workspaceRef.current === savingWorkspace;

    setSave((s) => ({ ...s, state: 'saving' }));
    let state: SaveStatus['state'] = 'saved';
    try {
      for (const path of paths) {
        const sent = draftsRef.current[path];
        if (!isCurrent()) return;
        if (sent === undefined || conflictRef.current?.path === path) continue;
        try {
          noteSent(savingWorkspace?.scope, path, sent);
          const reply = await liveApi<{ version: number; updated_at?: number; saved_at: number }>(
            '/api/workspace/file',
            {
              method: 'PUT',
              body: {
                round,
                language: currentLangRef.current,
                path,
                content: sent,
                base_version: versionsRef.current[path],
                opened_at: savingWorkspace?.openedAt,
                base_updated_at: timestampsRef.current[path],
              },
            },
          );
          if (!isCurrent()) return;
          forgetSent(savingWorkspace?.scope, path);
          ++loadingRef.current;
          versionsRef.current[path] = reply.version;
          timestampsRef.current[path] = reply.updated_at ?? reply.saved_at;
          setView((v) =>
            v && v.files
              ? {
                  ...v,
                  can_switch: false,
                  files: v.files.map((f) =>
                    f.path === path
                      ? {
                          ...f,
                          content: sent,
                          version: reply.version,
                          updated_at: timestampsRef.current[path],
                          origin: 'edit',
                          changed: true,
                        }
                      : f,
                  ),
                }
              : v,
          );
          if (draftsRef.current[path] === sent) {
            commitDrafts(omitKey(draftsRef.current, path));
          }
        } catch (e) {
          if (!isCurrent()) return;
          const err = e as ApiError;
          const theirs =
            err.status === 409 && err.data?.current
              ? (err.data.current as WorkspaceFile)
              : null;
          if (
            theirs &&
            (theirs.content === draftsRef.current[path] ||
              sentByUs(savingWorkspace?.scope, path, theirs.content))
          ) {
            forgetSent(savingWorkspace?.scope, path);
            versionsRef.current[path] = theirs.version;
            timestampsRef.current[path] = theirs.updated_at;
            setView((v) =>
              v && v.files
                ? {
                    ...v,
                    can_switch: false,
                    files: v.files.map((f) => (f.path === path ? { ...f, ...theirs, changed: true } : f)),
                  }
                : v,
            );
            commitDrafts(
              theirs.content === draftsRef.current[path]
                ? omitKey(draftsRef.current, path)
                : draftsRef.current,
            );
          } else if (theirs) {
            setDecision({ path, server: theirs });
            break;
          } else if (err.status === 423) {
            state = 'locked';
            break;
          } else {
            if (err.status === 409) void reload();
            throw err;
          }
        }
      }
      revSeenRef.current = sumVersions(versionsRef.current);
      const left = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p).length;
      if (left && state === 'saved') {
        state = 'dirty';
        timerRef.current = window.setTimeout(() => void flushRef.current(), AUTOSAVE_MS);
      }
      setSave({ state: conflictRef.current ? 'conflict' : state, at: serverNow() * 1000 });
    } catch (e) {
      if (!isCurrent()) return;
      const err = e as ApiError;
      const retry = !err.status || err.status >= 500 || err.status === 429;
      setSave({ state: 'error', at: serverNow() * 1000, message: err.message, retry });
      if (retry) {
        const retryIn = Number(err.data?.retry_in || 0);
        timerRef.current = window.setTimeout(
          () => void flushRef.current(),
          Math.max(4000, retryIn * 1000),
        );
      }
    }
  }, [round, stillSignedIn, commitDrafts, setDecision, reload]);

  const flush = useCallback(async (): Promise<boolean> => {
    if (savingRef.current) await savingRef.current;
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (!savingRef.current && Object.keys(draftsRef.current).length) {
      savingRef.current = saveDrafts().finally(() => {
        savingRef.current = null;
      });
    }
    await savingRef.current;
    return !conflictRef.current && Object.keys(draftsRef.current).length === 0;
  }, [saveDrafts]);

  flushRef.current = flush;

  const edit = useCallback(
    (path: string, content: string) => {
      invalidateRun();
      commitDrafts({ ...draftsRef.current, [path]: content });
      setSave((s) => ({ ...s, state: conflictRef.current ? 'conflict' : 'dirty' }));
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
      timerRef.current = window.setTimeout(() => void flush(), AUTOSAVE_MS);
    },
    [flush, commitDrafts, invalidateRun],
  );

  /** Resets unsaved local typing back to the last saved server copy (never strips applied sabotage patches). */
  const resetToSaved = useCallback(
    (path: string) => {
      if (!view?.files) return;
      const serverFile = view.files.find((f) => f.path === path);
      if (!serverFile) return;
      if (conflictRef.current?.path === path) setDecision(null);
      const next = omitKey(draftsRef.current, path);
      commitDrafts(next);
      invalidateRun();
      if (!Object.keys(next).length) {
        setSave({ state: 'saved', at: serverNow() * 1000 });
      }
      onToast('RESET TO SAVED', `Restored ${path} to the last server-saved revision.`, 'cyan');
    },
    [view?.files, commitDrafts, setDecision, invalidateRun, onToast],
  );

  useEffect(() => {
    aliveRef.current = true;
    const sendKeepalive = () => {
      if (!stillSignedIn() || !bearerRef.current) return;
      for (const [path, content] of Object.entries(draftsRef.current)) {
        if (conflictRef.current?.path === path) continue;
        noteSent(workspaceRef.current?.scope, path, content);
        fetch(apiUrl('/api/workspace/file'), {
          method: 'PUT',
          keepalive: true,
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${bearerRef.current}`,
          },
          body: JSON.stringify({
            round,
            language: currentLangRef.current,
            path,
            content,
            base_version: versionsRef.current[path],
            opened_at: workspaceRef.current?.openedAt,
            base_updated_at: timestampsRef.current[path],
          }),
        }).catch(() => {
          // reconciled on next load via localStorage draft + version check
        });
      }
    };
    const onHide = () => {
      if (document.visibilityState === 'hidden') sendKeepalive();
    };
    document.addEventListener('visibilitychange', onHide);
    window.addEventListener('pagehide', sendKeepalive);
    return () => {
      aliveRef.current = false;
      document.removeEventListener('visibilitychange', onHide);
      window.removeEventListener('pagehide', sendKeepalive);
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
      sendKeepalive();
    };
  }, [round, stillSignedIn]);

  // Recover & flush automatically on reconnect or recovered draft.
  useEffect(() => {
    if (!view?.open || !running || locked) return;
    const retry = () => {
      if (Object.keys(draftsRef.current).length && !conflictRef.current) void flush();
    };
    const onOnline = async () => {
      if (await reload()) retry();
    };
    if (recovered) retry();
    window.addEventListener('online', onOnline);
    return () => window.removeEventListener('online', onOnline);
  }, [view?.open, view?.opened_at, language, running, locked, recovered, flush, reload]);

  const nearStop = running && rt >= hardStop - 2;
  useEffect(() => {
    if (nearStop && Object.keys(draftsRef.current).length) void flush();
  }, [nearStop, flush]);

  const resolveConflict = useCallback(
    (choice: 'mine' | 'server') => {
      const current = conflictRef.current;
      if (!current) return;
      const { path, server } = current;
      const mine = draftsRef.current[path];
      if (mine !== undefined && mine !== server.content) {
        keepAside({ path, content: choice === 'server' ? mine : server.content });
      }
      versionsRef.current[path] = server.version;
      timestampsRef.current[path] = server.updated_at;
      if (choice === 'server') {
        commitDrafts(omitKey(draftsRef.current, path));
        setView((v) =>
          v && v.files
            ? { ...v, files: v.files.map((f) => (f.path === path ? { ...f, ...server } : f)) }
            : v,
        );
        if (!Object.keys(draftsRef.current).length) {
          setSave({ state: 'saved', at: serverNow() * 1000 });
        }
      }
      setDecision(null);
      if (choice === 'mine') {
        commitDrafts(draftsRef.current);
        void flush();
      } else {
        void reload().then((next) => {
          if (next && !conflictRef.current) void flush();
        });
      }
    },
    [keepAside, commitDrafts, setDecision, flush, reload],
  );

  useEffect(() => {
    if (nearStop && conflictRef.current && conflictRef.current.server.origin !== 'patch') {
      resolveConflict('mine');
    }
  }, [nearStop, conflict, resolveConflict]);

  const restoreSetAside = useCallback(() => {
    if (!setAside) return;
    const { path, content } = setAside;
    const current = draftsRef.current[path] ?? view?.files?.find((f) => f.path === path)?.content;
    keepAside(current === undefined ? null : { path, content: current });
    edit(path, content);
  }, [setAside, view?.files, keepAside, edit]);

  const files = useMemo(
    () =>
      (view?.files || []).map((f) => ({
        ...f,
        content: drafts[f.path] ?? f.content,
        dirty: drafts[f.path] !== undefined && drafts[f.path] !== f.content,
      })),
    [view?.files, drafts],
  );

  const onServer = view?.runs_on === 'server';

  const runCode = useCallback(async () => {
    if (activeRunRef.current || !running || !view?.open || (onServer && (!view.code_runs || locked))) {
      return;
    }
    const ctrl = new AbortController();
    activeRunRef.current = ctrl;
    const { signal } = ctrl;
    const progress = (next: Partial<RunStatus>) => {
      if (!signal.aborted) setRun({ state: 'running', ...next });
    };
    progress({ stage: 'preparing' });
    try {
      const tests = kitFresh(kitRef.current)
        ? (kitRef.current as WorkspaceKit)
        : await liveApi<WorkspaceKit>(kitPath, { signal });
      signal.throwIfAborted();
      if (!kitFresh(tests)) throw new Error('The round changed. Reload for the latest tests.');
      kitRef.current = tests;

      let raw;
      if (onServer) {
        if (!(await flush())) {
          throw new Error('Save your changes and resolve conflicts before running tests.');
        }
        signal.throwIfAborted();
        raw = await runCompiled(
          (p, opts) =>
            liveApi(p, {
              method: (opts?.method as string) || 'GET',
              body: opts?.body,
              signal: opts?.signal as AbortSignal | undefined,
            }),
          { round, rev: revSeenRef.current, language },
          signal,
          progress,
        );
      } else {
        // Save pending edit in parallel or before? Run immediately against current buffer, no blocking!
        const bundle: Record<string, string> = { ...tests.files };
        for (const f of files) bundle[f.path] = f.content;
        raw = await runTests({ files: bundle });
      }
      signal.throwIfAborted();
      if (raw.superseded) return;
      if (raw.timedOut) {
        setRun({ state: 'timeout', at: serverNow() * 1000 });
        return;
      }
      const summary = summarize(raw.rows, tests);
      setRun({
        state: 'done',
        ...summary,
        seconds: raw.seconds,
        line: raw.summary,
        compile: raw.compile || [],
        at: serverNow() * 1000,
      });
      if (summary.failed === 0 && summary.total > 0) onTaskSound?.();
      if (Date.now() - lastReportRef.current > 3000) {
        lastReportRef.current = Date.now();
        void liveApi('/api/workspace/test-report', {
          method: 'POST',
          body: { modules: summary.modules },
        }).catch(() => {
          // non-critical telemetry for Ship Scan
        });
      }
    } catch (e) {
      if (signal.aborted) return;
      const err = e as ApiError;
      if (err.status === 409 || err.status === 423) {
        setRun({ state: 'stale', message: err.message });
        void reload();
      } else {
        setRun({ state: 'error', message: err.message });
      }
    } finally {
      if (activeRunRef.current === ctrl) activeRunRef.current = null;
    }
  }, [running, view, onServer, locked, round, language, files, kitPath, flush, reload, onTaskSound]);

  const submit = useCallback(async () => {
    setSubmitting(true);
    try {
      if (!(await flush())) {
        throw new Error('Save your changes and resolve conflicts before submitting.');
      }
      const reply = await liveApi<{ repeated?: boolean }>('/api/workspace/submit', {
        method: 'POST',
        body: { round, language },
      });
      onTaskSound?.();
      onToast(
        reply.repeated ? 'ALREADY SUBMITTED' : 'SUBMITTED',
        reply.repeated
          ? 'No edits since your last upload — not re-queued.'
          : 'Uploaded. Hidden tests are scoring on the server.',
        'success',
      );
      await reload();
    } catch (e) {
      onToast('NOT SENT', (e as Error).message, 'danger');
    } finally {
      setSubmitting(false);
    }
  }, [flush, reload, onToast, onTaskSound, round, language]);

  const pendingScore =
    view?.submission && ['queued', 'running'].includes(view.submission.status);
  useEffect(() => {
    if (!pendingScore) return;
    const id = window.setInterval(() => void reload(), POLL_SCORING_MS);
    return () => window.clearInterval(id);
  }, [pendingScore, reload]);

  useEffect(() => {
    if (!view) return;
    const sub = view.submission;
    if (toldScoredRef.current === null) {
      toldScoredRef.current = sub?.status === 'scored' ? sub.id : 0;
      return;
    }
    if (sub?.status === 'error' && sub.id !== toldScoredRef.current) {
      toldScoredRef.current = sub.id;
      onToast('NOT SCORED', 'Submission could not be scored. Retry or tell a moderator.', 'danger');
    } else if (sub?.status === 'scored' && sub.id !== toldScoredRef.current) {
      toldScoredRef.current = sub.id;
      const msg = sub.summary
        ? `${sub.summary.hidden_passed ?? 0} hidden checks passed${sub.summary.visible_green ? ', visible green' : ''}.`
        : 'Server scoring finished.';
      onToast('SCORED', msg, 'success');
    }
  }, [view, onToast]);

  const ackPatch = useCallback(
    (eventId: number) => {
      setAcked((old) => {
        const next = new Set(old).add(eventId);
        try {
          window.sessionStorage.setItem(`ws.ack.${round}`, JSON.stringify([...next]));
        } catch {
          // ignore
        }
        return next;
      });
    },
    [round],
  );

  const newPatches = (view?.patches || []).filter((p) => !acked.has(p.event)).reverse();

  return {
    view,
    open: Boolean(view?.open),
    loaded: view !== null,
    loadError,
    files,
    patches: view?.patches || [],
    newPatches,
    ackPatch,
    locked: Boolean(view?.locked),
    submission: view?.submission || null,
    uploads: view ? view.uploads !== false : true,
    save,
    drafts,
    backedUp,
    recovered,
    conflict,
    resolveConflict,
    setAside,
    restoreSetAside,
    forgetSetAside: () => keepAside(null),
    edit,
    flush,
    resetToSaved,
    openWorkspace,
    reload,
    run,
    runCode,
    submit,
    submitting,
    total: run.total || total,
    language,
    languages: view?.languages || [{ id: 'python', label: 'Python', compiled: false }],
    onServer,
    codeRuns: view ? view.code_runs !== false : true,
  };
}
