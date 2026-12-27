export type RunnerPhase = 'idle' | 'starting' | 'ready';

const LIMIT_MS = 25000;

let worker: Worker | null = null;
let phase: RunnerPhase = 'idle';
let counter = 0;

interface Job {
  resolve: (result: any) => void;
  reject: (err: Error) => void;
  timer: number;
}

const waiting = new Map<number, Job>();
const listeners = new Set<(next: RunnerPhase) => void>();

function setPhase(next: RunnerPhase) {
  phase = next;
  listeners.forEach((listener) => listener(next));
}

function start(): Worker {
  if (worker) return worker;
  worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
  setPhase('starting');
  worker.onmessage = ({ data }) => {
    if (data.type === 'status') {
      setPhase(data.phase === 'ready' ? 'ready' : 'starting');
      return;
    }
    const job = waiting.get(data.id);
    if (!job) return;
    waiting.delete(data.id);
    window.clearTimeout(job.timer);
    if (data.type === 'result') job.resolve(data.result);
    else job.reject(new Error(data.message));
  };
  worker.onerror = (event) => {
    const error = new Error(event.message || 'The test runner stopped.');
    for (const [id, job] of waiting) {
      window.clearTimeout(job.timer);
      job.reject(error);
      waiting.delete(id);
    }
    worker = null;
    setPhase('idle');
  };
  return worker;
}

export function warm() {
  start().postMessage({ type: 'warm' });
}

export const runnerPhase = () => phase;

export function onRunnerPhase(listener: (next: RunnerPhase) => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function runTests(bundle: { files: Record<string, string> }, limit = LIMIT_MS): Promise<any> {
  const target = start();
  return new Promise((resolve, reject) => {
    const id = ++counter;
    const timer = window.setTimeout(
      () => {
        waiting.delete(id);
        target.terminate();
        worker = null;
        setPhase('idle');
        resolve({ timedOut: true, rows: [], seconds: limit / 1000 });
      },
      phase === 'ready' ? limit : limit + 30000,
    );
    waiting.set(id, { resolve, reject, timer });
    target.postMessage({ type: 'run', id, bundle });
  });
}
