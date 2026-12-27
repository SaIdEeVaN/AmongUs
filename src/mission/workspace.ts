import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { api, ApiError, session } from '@/services/liveApi';
import { onRunnerPhase, runTests, runnerPhase, warm } from './runner';
import { runCompiled } from './queue';
import { KitData, ModuleSummary, SummarizedTest, summarize } from './results';

const AUTOSAVE_MS = 1600;
const POLL_SCORING_MS = 2000;

export interface WorkspaceFile {
  path: string;
  module?: string;
  content: string;
  version: number;
  origin?: string;
  changed?: boolean;
  dirty?: boolean;
}

export interface PatchRecord {
  event: number;
  status: string;
  files: string[];
  diff: string;
  window: number;
}

export interface WorkspaceSubmission {
  id: number;
  status: string;
  received_at: number;
  summary?: {
    hidden_passed: number;
    visible_green?: boolean;
  } | null;
}

export interface LanguageOption {
  id: string;
  label: string;
}

export interface WorkspaceView {
  round: number;
  open: boolean;
  locked?: boolean;
  rev: number;
  language?: string;
  languages?: LanguageOption[];
  can_switch?: boolean;
  runs_on?: 'browser' | 'server';
  code_runs?: boolean;
  uploads?: boolean;
  files: WorkspaceFile[];
  patches?: PatchRecord[];
  submission?: WorkspaceSubmission | null;
}

export type SaveState = {
  state: 'saved' | 'saving' | 'dirty' | 'error' | 'conflict' | 'locked';
  at: number;
  message?: string;
};

export type RunState =
  | { state: 'idle' }
  | { state: 'stale'; message?: string }
  | { state: 'running'; stage?: string; ahead?: number; retryAt?: number }
  | { state: 'timeout'; at: number }
  | { state: 'error'; message: string }
  | {
      state: 'done';
      tests: SummarizedTest[];
      modules: Record<string, ModuleSummary>;
      passed: number;
      failed: number;
      total: number;
      seconds: number;
      line?: string;
      compile?: { file?: string; line?: number; message?: string }[];
      at: number;
      stale?: boolean;
    };

function omit(object: Record<string, string>, key: string): Record<string, string> {
  const { [key]: _gone, ...rest } = object;
  return rest;
}

function sumVersions(versions: Record<string, number>): number {
  return Object.values(versions).reduce((a, b) => a + b, 0);
}

export function patchedLinesOf(path: string, content: string, patches: PatchRecord[] = []): number[] {
  const added = new Set<string>();
  for (const patch of patches) {
    if (patch.status !== 'applied' || !patch.files.includes(path)) continue;
    let inside = false;
    for (const line of patch.diff.split('\n')) {
      if (line.startsWith('+++ b/')) inside = line.slice(6).trim() === path;
      else if (inside && line.startsWith('+') && !line.startsWith('+++')) {
        added.add(line.slice(1).replace(/\s+$/, ''));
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

export function useWarmRunner(enabled: boolean) {
  useEffect(() => {
    if (enabled) warm();
  }, [enabled]);
}

export function useWorkspace({
  enabled,
  running,
  round,
  rev,
  rt,
  hardStop,
  toast,
}: {
  enabled: boolean;
  running: boolean;
  round: number;
  rev?: number;
  rt: number;
  hardStop: number;
  toast: (msg: string, tone?: 'ok' | 'err', title?: string) => void;
}) {
  const [view, setView] = useState<WorkspaceView | null>(null);
  const [loadError, setLoadError] = useState('');
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [save, setSave] = useState<SaveState>({ state: 'saved', at: 0 });
  const [conflict, setConflict] = useState<{ path: string; server: WorkspaceFile } | null>(null);
  const [run, setRun] = useState<RunState>({ state: 'idle' });
  const [submitting, setSubmitting] = useState(false);
  const [acked, setAcked] = useState<Set<number>>(() => {
    try {
      return new Set(JSON.parse(sessionStorage.getItem(`ws.ack.${round}`) || '[]'));
    } catch {
      return new Set();
    }
  });

  const draftsRef = useRef<Record<string, string>>({});
  const commitDrafts = useCallback((next: Record<string, string>) => {
    draftsRef.current = next;
    setDrafts(next);
  }, []);
  const conflictRef = useRef<{ path: string; server: WorkspaceFile } | null>(null);
  conflictRef.current = conflict;
  const versions = useRef<Record<string, number>>({});
  const revSeen = useRef(0);
  const timer = useRef<number>(0);
  const saving = useRef<Promise<void> | null>(null);
  const activeRun = useRef<AbortController | null>(null);
  const currentLanguage = useRef<string | null>(null);
  const loading = useRef(0);
  const seenPatches = useRef(new Set<number>());
  const toldScored = useRef<number | null>(null);
  const kit = useRef<KitData | null>(null);
  const lastReport = useRef(0);
  const [total, setTotal] = useState(0);

  const invalidateRun = useCallback(() => {
    if (activeRun.current) {
      activeRun.current.abort();
      activeRun.current = null;
      setRun({ state: 'stale' });
    } else {
      setRun((old) => (old.state === 'done' && !old.stale ? { ...old, stale: true } : old));
    }
  }, []);

  useEffect(() => () => activeRun.current?.abort(), []);
  const locked = !running || !enabled || rt >= hardStop || Boolean(view?.locked);
  useEffect(() => {
    if (locked && activeRun.current) invalidateRun();
  }, [locked, invalidateRun]);

  const apply = useCallback(
    (next: WorkspaceView) => {
      if (next.round !== round) return;
      const changedLanguage = currentLanguage.current !== next.language;
      if (changedLanguage || next.rev !== revSeen.current) invalidateRun();
      if (changedLanguage) {
        versions.current = {};
        currentLanguage.current = next.language || 'python';
        kit.current = null;
        setTotal(0);
        setRun({ state: 'idle' });
      }
      setView(next);
      if (!next.open) return;
      for (const file of next.files) {
        const typed = draftsRef.current[file.path];
        if (typed === undefined) versions.current[file.path] = file.version;
        else if (versions.current[file.path] !== file.version && typed !== file.content) {
          setConflict((old) => old || { path: file.path, server: file });
        }
      }
      revSeen.current = next.rev;
    },
    [round, invalidateRun],
  );

  const reload = useCallback(async () => {
    if (!enabled) return null;
    const request = ++loading.current;
    try {
      const next = await api<WorkspaceView>('/api/workspace');
      if (request !== loading.current) return null;
      apply(next);
      setLoadError('');
      return next;
    } catch (error) {
      if (request === loading.current) setLoadError((error as Error).message);
      return null;
    }
  }, [enabled, apply]);

  const openWorkspace = useCallback(
    async (language?: string) => {
      if (Object.keys(draftsRef.current).length || saving.current || activeRun.current) return;
      try {
        const next = await api<WorkspaceView>('/api/workspace/open', {
          method: 'POST',
          body: typeof language === 'string' ? { language } : {},
        });
        ++loading.current;
        apply(next);
        setLoadError('');
        setRun({ state: 'idle' });
      } catch (error) {
        toast((error as Error).message, 'err');
      }
    },
    [apply, toast],
  );

  useEffect(() => {
    if (enabled && running) void reload();
  }, [enabled, running, round, reload]);

  const language = view?.language || 'python';
  const kitPath = `/api/workspace/kit?round=${round}&language=${encodeURIComponent(language)}`;
  const kitFresh = (k: KitData | null) => Boolean(k && k.round === round && (k.language || 'python') === language);

  useEffect(() => {
    if (!view?.open || kitFresh(kit.current)) return;
    const controller = new AbortController();
    api<KitData>(kitPath, { signal: controller.signal })
      .then((k) => {
        if (kitFresh(k) && !controller.signal.aborted) {
          kit.current = k;
          setTotal(k.visible_ids.length);
        }
      })
      .catch(() => {});
    return () => controller.abort();
  }, [view?.open, round, language, kitPath]);

  useEffect(() => {
    if (view?.open && rev && rev !== revSeen.current) void reload();
  }, [rev, view?.open, reload]);

  useEffect(() => {
    for (const patch of view?.patches || []) {
      if (seenPatches.current.has(patch.event)) continue;
      seenPatches.current.add(patch.event);
      if (!view?.open) continue;
      const where = patch.files.map((f) => f.split('/').pop()).join(', ');
      if (patch.status === 'applied') {
        toast(`A patch landed in ${where}. Read the diff before you trust it.`, 'err', 'PATCH LANDED');
      } else if (patch.status === 'conflict') {
        toast(
          `A patch could not merge with your edits in ${where}. A moderator will apply it by hand.`,
          'err',
          'PATCH CONFLICT',
        );
      }
    }
  }, [view?.patches, view?.open, toast]);

  const flushRef = useRef<() => Promise<boolean>>(async () => true);

  const saveDrafts = useCallback(async () => {
    const paths = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p);
    if (!paths.length) return;
    setSave((s) => ({ ...s, state: 'saving' }));
    let state: SaveState['state'] = 'saved';
    try {
      for (const path of paths) {
        const sent = draftsRef.current[path];
        if (sent === undefined) continue;
        try {
          const reply = await api<{ version: number }>('/api/workspace/file', {
            method: 'PUT',
            body: {
              round,
              language: currentLanguage.current,
              path,
              content: sent,
              base_version: versions.current[path],
            },
          });
          ++loading.current;
          versions.current[path] = reply.version;
          setView((v) =>
            v
              ? {
                  ...v,
                  can_switch: false,
                  files: v.files.map((f) =>
                    f.path === path ? { ...f, content: sent, version: reply.version, origin: 'edit', changed: true } : f,
                  ),
                }
              : v,
          );
          if (draftsRef.current[path] === sent) commitDrafts(omit(draftsRef.current, path));
        } catch (err) {
          const error = err as ApiError;
          if (error.status === 409 && error.data?.current) {
            conflictRef.current = { path, server: error.data.current as WorkspaceFile };
            setConflict(conflictRef.current);
          } else if (error.status === 423) {
            state = 'locked';
            break;
          } else {
            throw error;
          }
        }
      }
      revSeen.current = sumVersions(versions.current);
      const left = Object.keys(draftsRef.current).filter((p) => conflictRef.current?.path !== p).length;
      if (left && state === 'saved') {
        state = 'dirty';
        timer.current = window.setTimeout(() => void flushRef.current(), AUTOSAVE_MS);
      }
      setSave({ state: conflictRef.current ? 'conflict' : state, at: Date.now() });
    } catch (error) {
      setSave({ state: 'error', at: Date.now(), message: (error as Error).message });
      timer.current = window.setTimeout(() => void flushRef.current(), 4000);
    }
  }, [round, commitDrafts]);

  const flush = useCallback(async () => {
    if (saving.current) await saving.current;
    window.clearTimeout(timer.current);
    if (!saving.current && Object.keys(draftsRef.current).length) {
      saving.current = saveDrafts().finally(() => {
        saving.current = null;
      });
    }
    await saving.current;
    return !conflictRef.current && Object.keys(draftsRef.current).length === 0;
  }, [saveDrafts]);
  flushRef.current = flush;

  const edit = useCallback(
    (path: string, content: string) => {
      invalidateRun();
      commitDrafts({ ...draftsRef.current, [path]: content });
      setSave((s) => ({ ...s, state: 'dirty' }));
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void flush(), AUTOSAVE_MS);
    },
    [flush, commitDrafts, invalidateRun],
  );

  useEffect(() => {
    const send = () => {
      const who = session.get('team');
      for (const [path, content] of Object.entries(draftsRef.current)) {
        if (conflictRef.current?.path === path) continue;
        try {
          void fetch('/api/workspace/file', {
            method: 'PUT',
            keepalive: true,
            headers: {
              'Content-Type': 'application/json',
              Authorization: `Bearer ${who?.token || ''}`,
            },
            body: JSON.stringify({
              round,
              language: currentLanguage.current,
              path,
              content,
              base_version: versions.current[path],
            }),
          });
        } catch {
          /* ignore */
        }
      }
    };
    const hide = () => {
      if (document.visibilityState === 'hidden') send();
    };
    document.addEventListener('visibilitychange', hide);
    window.addEventListener('pagehide', send);
    return () => {
      document.removeEventListener('visibilitychange', hide);
      window.removeEventListener('pagehide', send);
      window.clearTimeout(timer.current);
      send();
    };
  }, [round]);

  const nearStop = running && rt >= hardStop - 2;
  useEffect(() => {
    if (nearStop && Object.keys(draftsRef.current).length) void flush();
  }, [nearStop, flush]);

  const resolveConflict = useCallback(
    (choice: 'server' | 'mine') => {
      const current = conflictRef.current;
      if (!current) return;
      const { path, server } = current;
      versions.current[path] = server.version;
      if (choice === 'server') {
        commitDrafts(omit(draftsRef.current, path));
        setView((v) =>
          v
            ? {
                ...v,
                files: v.files.map((f) => (f.path === path ? { ...f, ...server } : f)),
              }
            : v,
        );
      }
      setConflict(null);
      conflictRef.current = null;
      if (choice === 'mine') void flush();
      else void reload();
    },
    [flush, reload, commitDrafts],
  );

  const files: WorkspaceFile[] = useMemo(
    () =>
      (view?.files || []).map((f) => ({
        ...f,
        content: drafts[f.path] ?? f.content,
        dirty: drafts[f.path] !== undefined,
      })),
    [view?.files, drafts],
  );

  const onServer = view?.runs_on === 'server';
  const runCode = useCallback(
    async (options?: { report?: boolean }) => {
      if (activeRun.current || !running || !view?.open || (onServer && (!view.code_runs || locked))) return;
      const controller = new AbortController();
      activeRun.current = controller;
      const { signal } = controller;
      const progress = (next: any) => {
        if (!signal.aborted) setRun({ state: 'running', ...next });
      };
      progress({ stage: 'preparing' });
      try {
        const tests = kitFresh(kit.current) ? kit.current! : await api<KitData>(kitPath, { signal });
        if (signal.aborted) throw signal.reason;
        if (!kitFresh(tests)) throw new Error('The round changed. Wait for the next release.');
        kit.current = tests;
        let raw: any;
        if (onServer) {
          if (!(await flush())) throw new Error('Save your changes and resolve any conflicts before running tests.');
          if (signal.aborted) throw signal.reason;
          const snapshot = { round, rev: revSeen.current, language };
          raw = await runCompiled(api, snapshot, signal, progress);
        } else {
          const bundle: Record<string, string> = { ...tests.files };
          for (const f of files) bundle[f.path] = f.content;
          raw = await runTests({ files: bundle });
        }
        if (signal.aborted) throw signal.reason;
        if (raw.timedOut) {
          setRun({ state: 'timeout', at: Date.now() });
          return;
        }
        const summary = summarize(raw.rows, tests);
        setRun({
          state: 'done',
          ...summary,
          seconds: raw.seconds,
          line: raw.summary,
          compile: raw.compile || [],
          at: Date.now(),
        });
        if (options?.report !== false && Date.now() - lastReport.current > 3000) {
          lastReport.current = Date.now();
          api('/api/workspace/test-report', { method: 'POST', body: { modules: summary.modules } }).catch(() => {});
        }
      } catch (err) {
        if (signal.aborted) return;
        const error = err as ApiError;
        if (error.status === 409 || error.status === 423) {
          setRun({ state: 'stale', message: error.message });
          void reload();
        } else {
          setRun({ state: 'error', message: error.message });
        }
      } finally {
        if (activeRun.current === controller) activeRun.current = null;
      }
    },
    [running, view, onServer, locked, round, language, files, kitPath, flush, reload],
  );

  const submit = useCallback(async () => {
    setSubmitting(true);
    try {
      if (!(await flush())) throw new Error('Save your changes and resolve any conflicts before submitting.');
      const reply = await api<{ repeated?: boolean }>('/api/workspace/submit', {
        method: 'POST',
        body: { round, language },
      });
      toast(
        reply.repeated
          ? 'Nothing changed since your last upload, so it was not sent again.'
          : 'Uploaded. The sandbox is scoring your code…',
        'ok',
        reply.repeated ? 'ALREADY SENT' : 'SUBMITTED',
      );
      await reload();
    } catch (err) {
      const error = err as ApiError;
      toast(error.message, 'err', error.status === 429 ? 'EASY' : 'NOT SENT');
    } finally {
      setSubmitting(false);
    }
  }, [flush, reload, toast, round, language]);

  const pending = Boolean(view?.submission && ['queued', 'running'].includes(view.submission.status));
  useEffect(() => {
    if (!pending) return undefined;
    const id = window.setInterval(() => void reload(), POLL_SCORING_MS);
    return () => window.clearInterval(id);
  }, [pending, reload]);

  useEffect(() => {
    if (!view) return;
    const sub = view.submission;
    if (toldScored.current === null) {
      toldScored.current = sub?.status === 'scored' ? sub.id : 0;
      return;
    }
    if (sub?.status === 'scored' && sub.id !== toldScored.current) {
      toldScored.current = sub.id;
      toast(
        sub.summary
          ? `${sub.summary.hidden_passed} hidden checks passed${sub.summary.visible_green ? ', visible tests green' : ''}.`
          : 'Scored.',
        'ok',
        'TASK COMPLETED',
      );
    }
  }, [view, toast]);

  const ack = useCallback(
    (id: number) => {
      setAcked((old) => {
        const next = new Set(old).add(id);
        try {
          sessionStorage.setItem(`ws.ack.${round}`, JSON.stringify([...next]));
        } catch {
          /* ignore */
        }
        return next;
      });
    },
    [round],
  );

  const newPatches = (view?.patches || []).filter((p) => !acked.has(p.event)).reverse();

  return {
    enabled,
    open: Boolean(view?.open),
    loaded: view !== null,
    loadError,
    files,
    patches: view?.patches || [],
    newPatches,
    ack,
    locked: Boolean(view?.locked),
    submission: view?.submission || null,
    uploads: view ? view.uploads !== false : true,
    save,
    drafts,
    conflict,
    resolveConflict,
    edit,
    flush,
    openWorkspace,
    reload,
    run,
    runCode,
    submit,
    submitting,
    total: run.state === 'done' ? run.total : total,
    language,
    languages: view?.languages || [{ id: 'python', label: 'Python' }],
    canSwitch: Boolean(view?.can_switch) && !Object.keys(drafts).length && run.state !== 'running',
    onServer,
    codeRuns: view ? view.code_runs !== false : true,
  };
}
