declare module '@/mission/runner.js' {
  export type RunnerPhase = 'idle' | 'starting' | 'ready';
  export interface RawTestRow {
    id: string;
    outcome: string;
    message?: string;
    where?: string;
    ms?: number;
  }
  export interface RawRunResult {
    exit?: number;
    rows: RawTestRow[];
    seconds?: number;
    summary?: string;
    timedOut?: boolean;
    superseded?: boolean;
    compile?: { file: string; line: number; message: string }[];
  }
  export function warm(): void;
  export function runnerPhase(): RunnerPhase;
  export function onRunnerPhase(listener: (phase: RunnerPhase) => void): () => void;
  export function runTests(bundle: { files: Record<string, string> }, limit?: number): Promise<RawRunResult>;
}

declare module '@/mission/results.js' {
  export interface SummarizedTest {
    id: string;
    file: string;
    name: string;
    module: string | null;
    outcome: 'passed' | 'failed' | 'skipped' | 'error';
    message: string;
    where: string;
    ms: number;
    blocked: boolean;
  }
  export interface TestSummary {
    tests: SummarizedTest[];
    modules: Record<string, { passed: number; failed: number }>;
    passed: number;
    failed: number;
    total: number;
  }
  export function summarize(
    rows: import('@/mission/runner.js').RawTestRow[],
    kit: { visible_ids: string[]; module_map?: Record<string, string> },
  ): TestSummary;
  export function sortTests(tests: SummarizedTest[]): SummarizedTest[];
}

declare module '@/mission/drafts.js' {
  export interface StoredDraft {
    content: string;
    version: number;
    updated_at: number;
  }
  export function getDraftStorage(): Storage | null;
  export function readDrafts(storage: Storage | null, scope: string): Record<string, StoredDraft>;
  export function writeDrafts(
    storage: Storage | null,
    scope: string | undefined,
    files: Record<string, StoredDraft>,
  ): boolean;
  export function clearWorkspaceDrafts(storage?: Storage | null): void;
  export function readAside(
    storage: Storage | null,
    scope: string | undefined,
  ): { path: string; content: string } | null;
  export function writeAside(
    storage: Storage | null,
    scope: string | undefined,
    next: { path: string; content: string } | null,
  ): void;
  export function noteSent(scope: string | undefined, path: string, content: string): void;
  export function forgetSent(scope: string | undefined, path: string): void;
  export function sentByUs(scope: string | undefined, path: string, content: string): boolean;
  export function checkDraft(
    file: { content: string; version: number; updated_at: number },
    draft: StoredDraft | null,
    ours?: boolean,
  ): 'saved' | 'dirty' | 'ours' | 'conflict';
}

declare module '@/mission/diff.js' {
  export function lineChanges(
    before: string,
    after: string,
  ): { from: number; to: number; insert: string }[];
}

declare module '@/mission/queue.js' {
  export function runCompiled(
    request: (path: string, opts?: Record<string, unknown>) => Promise<Record<string, unknown>>,
    snapshot: Record<string, unknown>,
    signal: AbortSignal,
    progress: (info: { stage: string; ahead?: number; retryAt?: number }) => void,
  ): Promise<import('@/mission/runner.js').RawRunResult>;
}
