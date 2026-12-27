export interface CompileSnapshot {
  round: number;
  rev: number;
  language: string;
}

export interface CompileProgress {
  stage: 'preparing' | 'queued' | 'running' | 'retry' | 'reconnect';
  ahead?: number;
  retryAt?: number;
}

type RequestFn = (
  path: string,
  opts?: { method?: string; body?: unknown; signal?: AbortSignal },
) => Promise<any>;

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const stop = () => {
      clearTimeout(timer);
      reject(signal.reason);
    };
    const timer = globalThis.setTimeout(() => {
      signal.removeEventListener('abort', stop);
      resolve();
    }, ms);
    signal.addEventListener('abort', stop, { once: true });
  });
}

export async function runCompiled(
  request: RequestFn,
  snapshot: CompileSnapshot,
  signal: AbortSignal,
  progress: (next: CompileProgress) => void,
  wait = pause,
) {
  let ticket: string | undefined;
  let failures = 0;

  while (true) {
    if (signal.aborted) throw signal.reason;
    let reply: any;
    try {
      reply = ticket
        ? await request('/api/workspace/run/' + encodeURIComponent(ticket), { signal })
        : await request('/api/workspace/run?queue=true', { method: 'POST', body: snapshot, signal });
      failures = 0;
    } catch (error: any) {
      if (signal.aborted) throw signal.reason;
      const seconds = Number(error?.data?.retry_in);
      const refused = [429, 503].includes(error?.status) && seconds > 0 && Number.isFinite(seconds);
      const disconnected =
        Boolean(ticket) && (!error?.status || [502, 503, 504].includes(error.status));
      if (!refused && (!disconnected || ++failures > 5)) throw error;
      const delay =
        (refused ? Math.max(seconds, 1) : Math.min(2 ** failures, 12)) * 1000 +
        Math.random() * 500;
      progress({ stage: refused ? 'retry' : 'reconnect', retryAt: Date.now() + delay });
      await wait(delay, signal);
      continue;
    }

    if (signal.aborted) throw signal.reason;
    if (reply?.status === 'ready' && reply.result) return reply.result;
    if (Array.isArray(reply?.rows)) return reply;
    if (!reply?.ticket || !['queued', 'running'].includes(reply.status)) {
      throw new Error('The compiler returned an unknown status.');
    }
    ticket = reply.ticket;
    progress({ stage: reply.status, ahead: reply.ahead });
    await wait(Math.max(500, Number(reply.poll_ms) || 1500) + Math.random() * 250, signal);
  }
}
