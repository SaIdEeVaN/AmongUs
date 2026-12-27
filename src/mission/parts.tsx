import React, { useEffect, useRef, useState } from 'react';
import { CheckCircle2, XCircle, Terminal, AlertTriangle, Lock, Check, FileCode2 } from 'lucide-react';
import { mmss, serverNow, EventClock } from '@/services/liveApi';
import { ModuleSummary, sortTests, SummarizedTest } from './results';
import { PatchRecord, RunState, SaveState, WorkspaceFile } from './workspace';

export const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports'];

function humanTest(name: string) {
  const [base, ...rest] = String(name).split('[');
  const text = base.replace(/^test_/, '').replace(/_/g, ' ').trim();
  return text.charAt(0).toUpperCase() + text.slice(1) + (rest.length ? '[' + rest.join('[') : '');
}

export function ago(ts?: number) {
  if (!ts) return '';
  const s = Math.max(0, Math.round(serverNow() - ts));
  return s < 10 ? 'just now' : s < 90 ? `${s}s ago` : `${Math.round(s / 60)} min ago`;
}

function Dot({ tone = 'muted', className = '' }: { tone?: 'mint' | 'coral' | 'amber' | 'muted' | 'cyan'; className?: string }) {
  const colors = {
    mint: 'bg-emerald-400',
    coral: 'bg-[#FF3B3B]',
    amber: 'bg-amber-400',
    muted: 'bg-[#64748B]',
    cyan: 'bg-[#00E5FF]',
  };
  return <span aria-hidden="true" className={`inline-block h-2 w-2 shrink-0 rounded-full ${colors[tone]} ${className}`} />;
}

export function Spinner({ className = '' }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-3.5 w-3.5 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}

export function ModuleBar({ modules }: { modules?: Record<string, ModuleSummary> | null }) {
  return (
    <div
      className="grid grid-cols-5 gap-1"
      role="img"
      aria-label={MODULES.map(
        (m) => `${m}: ${modules?.[m] ? (modules[m].failed ? 'failing' : 'passing') : 'not run'}`,
      ).join(', ')}
    >
      {MODULES.map((m) => {
        const r = modules?.[m];
        return (
          <span
            key={m}
            title={m}
            className={`h-2 rounded-sm border ${
              !r
                ? 'border-[#324261] bg-[#0B0F1A]'
                : r.failed
                  ? 'border-[#FF3B3B] bg-[#FF3B3B]'
                  : 'border-emerald-400 bg-emerald-400'
            }`}
          />
        );
      })}
    </div>
  );
}

export function SaveBadge({ save }: { save: SaveState }) {
  const [, tick] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => tick((n) => n + 1), 5000);
    return () => window.clearInterval(id);
  }, []);

  const map: Record<SaveState['state'], ['mint' | 'cyan' | 'amber' | 'coral', string]> = {
    saved: ['mint', save.at ? `Saved ${ago(save.at / 1000)}` : 'Saved'],
    saving: ['cyan', 'Saving…'],
    dirty: ['amber', 'Unsaved changes'],
    error: ['coral', 'Offline: will retry'],
    conflict: ['coral', 'Needs your decision'],
    locked: ['coral', 'Locked'],
  };
  const [tone, text] = map[save.state] || map.saved;
  return (
    <span className="flex items-center gap-2 whitespace-nowrap font-mono text-[11px] font-bold text-[#94A3B8]" role="status">
      <Dot tone={tone} className={save.state === 'saving' ? 'animate-pulse' : ''} />
      {text}
    </span>
  );
}

export function FileTabs({
  files,
  active,
  onPick,
  status,
}: {
  files: WorkspaceFile[];
  active?: string;
  onPick: (path: string) => void;
  status: (f: WorkspaceFile) => 'amber' | 'coral' | 'mint' | 'muted';
}) {
  const strip = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = strip.current;
    if (!el) return;
    const tab = el.querySelector<HTMLElement>('[aria-selected=true]');
    if (!tab) return;
    const box = el.getBoundingClientRect();
    const selected = tab.getBoundingClientRect();
    if (selected.left < box.left) el.scrollLeft += selected.left - box.left;
    if (selected.right > box.right) el.scrollLeft += selected.right - box.right;
  }, [active]);

  return (
    <div ref={strip} role="tablist" aria-label="Orbit Mart files" className="flex min-w-0 flex-1 overflow-x-auto [scrollbar-width:none]">
      {files.map((f) => {
        const on = f.path === active;
        return (
          <button
            key={f.path}
            role="tab"
            aria-selected={on}
            tabIndex={on ? 0 : -1}
            type="button"
            onClick={() => onPick(f.path)}
            className={`flex shrink-0 items-center gap-2 border-r border-[#243047] px-3.5 py-2.5 font-mono text-xs font-bold transition-colors ${
              on
                ? 'bg-[#00E5FF]/15 text-[#00E5FF] shadow-[inset_0_2px_0_#00E5FF]'
                : 'text-[#94A3B8] hover:bg-[#151C2B] hover:text-[#E2E8F0]'
            }`}
          >
            <Dot tone={status(f)} />
            {f.path.split('/').pop()}
            {f.dirty && (
              <span className="text-amber-400" title="Not saved yet" aria-label="not saved yet">
                ●
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function FileList({
  files,
  active,
  onPick,
  status,
}: {
  files: WorkspaceFile[];
  active?: string;
  onPick: (path: string) => void;
  status: (f: WorkspaceFile) => 'amber' | 'coral' | 'mint' | 'muted';
}) {
  return (
    <div className="space-y-1.5">
      {files.map((f) => {
        const tone = status(f);
        return (
          <button
            key={f.path}
            type="button"
            onClick={() => onPick(f.path)}
            aria-current={f.path === active}
            className={`flex w-full items-center gap-2 rounded-lg border-2 px-3 py-2 text-left font-mono text-xs transition ${
              f.path === active
                ? 'border-[#070A12] bg-[#00E5FF]/15 text-[#00E5FF] ring-1 ring-inset ring-[#00E5FF]/50'
                : 'border-[#070A12] bg-[#0B0F1A]/85 text-[#94A3B8] hover:text-[#E2E8F0]'
            }`}
          >
            <FileCode2 className="h-3.5 w-3.5 shrink-0 opacity-80" />
            <span className="min-w-0 flex-1 truncate">{f.path.split('/').pop()}</span>
            {(tone === 'amber' || f.changed) && (
              <span
                className={`rounded px-1.5 py-px font-sans text-[10px] font-bold uppercase ${
                  tone === 'amber' ? 'bg-amber-500/20 text-amber-300' : 'bg-white/10 text-[#E2E8F0]'
                }`}
              >
                {tone === 'amber' ? 'patched' : 'edited'}
              </span>
            )}
            <Dot tone={tone} />
          </button>
        );
      })}
      <div className="mt-2 flex flex-wrap gap-3 border-t border-[#243047] pt-2 text-[11px] font-semibold text-[#94A3B8]">
        <span className="flex items-center gap-1.5"><Dot tone="coral" /> failing</span>
        <span className="flex items-center gap-1.5"><Dot tone="mint" /> passing</span>
        <span className="flex items-center gap-1.5"><Dot tone="amber" /> patched</span>
      </div>
    </div>
  );
}

export function TestList({ tests, onJump }: { tests: SummarizedTest[]; onJump: (t: SummarizedTest) => void }) {
  const rows = sortTests(tests);
  return (
    <ul className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
      {rows.map((t) => {
        const ok = t.outcome === 'passed';
        return (
          <li key={t.id}>
            <button
              type="button"
              disabled={ok}
              onClick={() => onJump(t)}
              aria-label={`${humanTest(t.name)}: ${ok ? 'passing' : 'failing'}${ok ? '' : '. Go to the code.'}`}
              className={`flex w-full items-start gap-2 rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                ok
                  ? 'cursor-default border-[#243047] bg-[#0B0F1A]/80 text-[#E2E8F0]'
                  : 'border-[#FF3B3B]/35 bg-[#FF3B3B]/10 text-[#E2E8F0] hover:border-[#00E5FF]'
              }`}
            >
              {ok ? (
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
              ) : (
                <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
              )}
              <span className="min-w-0 flex-1">
                <span className="line-clamp-2 block font-semibold">{humanTest(t.name)}</span>
                <span className="mt-0.5 block font-mono text-[11px] text-[#94A3B8]">
                  {t.module || 'smoke'}
                  {!ok && <span className="ml-1 text-[#FF8A8A]">· {t.message || 'failed'}</span>}
                </span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function OutputPanel({
  run,
  phase,
  total,
  limitSeconds = 25,
  onServer = false,
  unavailable = false,
  command = '$ pytest tests',
}: {
  run: RunState;
  phase: string;
  total: number;
  limitSeconds?: number;
  onServer?: boolean;
  unavailable?: boolean;
  command?: string;
}) {
  const statusTag =
    run.state === 'running' && onServer
      ? run.stage
      : run.state === 'done'
        ? `finished ${ago(run.at / 1000)}`
        : run.state;

  let body: React.ReactNode;
  if (run.state === 'running') {
    if (onServer) {
      const waiting = run.stage === 'queued';
      const retrying = run.stage === 'retry' || run.stage === 'reconnect';
      const seconds = run.retryAt ? Math.max(1, Math.ceil((run.retryAt - Date.now()) / 1000)) : 0;
      const title =
        {
          preparing: 'Preparing your files',
          queued: 'Waiting for a compiler',
          retry: 'Compiler busy',
          reconnect: 'Restoring connection',
          running: 'Compiling and testing',
        }[run.stage || 'preparing'] || 'Running';
      body = (
        <div className="space-y-1 text-[#00E5FF]">
          <div className="flex flex-wrap items-center gap-2 font-bold">
            <Spinner />
            <span>{title}</span>
            {waiting && <span className="rounded border border-amber-400/60 px-2 py-0.5 text-[11px] text-amber-300">{run.ahead ? `${run.ahead} builds ahead` : 'Next in line'}</span>}
            {retrying && <span className="rounded border border-amber-400/60 px-2 py-0.5 text-[11px] text-amber-300">Retry in {seconds}s</span>}
          </div>
          <p className="text-[11px] text-[#94A3B8]">
            {retrying ? 'Retrying automatically.' : `Checking ${total} visible tests on server sandbox.`}
          </p>
        </div>
      );
    } else {
      body = (
        <div className="flex items-center gap-2.5 text-amber-300">
          <Spinner />
          {phase === 'ready'
            ? `Running ${total} tests in browser sandbox…`
            : 'Booting offline Python WebAssembly runtime (first run takes a few seconds)…'}
        </div>
      );
    }
  } else if (run.state === 'timeout') {
    body = <div className="text-[#FF8A8A]">Stopped after {limitSeconds}s: execution timed out.</div>;
  } else if (unavailable) {
    body = <div className="text-amber-300">Server compilation is disabled here. Switch to Python to run tests locally.</div>;
  } else if (run.state === 'stale') {
    body = <div className="text-amber-300">{run.message || 'Workspace changed. Run tests again to check latest code.'}</div>;
  } else if (run.state === 'error') {
    body = <div className="text-[#FF8A8A]">{run.message}</div>;
  } else if (run.state === 'done') {
    const bad = run.tests.filter((t) => t.outcome !== 'passed');
    body = (
      <div className="space-y-1">
        {run.stale && <div className="text-amber-300">Earlier snapshot · run again to verify latest edits.</div>}
        <div className={run.failed ? 'font-bold text-[#FF8A8A]' : 'font-bold text-emerald-400'}>
          {run.failed ? `${run.failed} failed, ${run.passed} passed` : `All ${run.passed} visible tests pass`} in {run.seconds}s
        </div>
        {(run.compile || []).slice(0, 2).map((e, idx) => (
          <div key={idx} className="text-amber-300">
            does not compile · {String(e.file).split('/').pop()}:{e.line} {e.message}
          </div>
        ))}
        {bad.slice(0, 4).map((t) => (
          <div key={t.id} className="truncate text-[#94A3B8]">
            <span className="text-[#FF3B3B]">✗</span> {t.module || 'smoke'} · {humanTest(t.name)}
            {t.where ? <span className="text-[#E2E8F0]/70"> → {t.where}</span> : null}
          </div>
        ))}
        {bad.length > 4 && <div className="text-[#94A3B8]">… and {bad.length - 4} more in Test Cases.</div>}
      </div>
    );
  } else {
    body = (
      <div className="text-[#94A3B8]">
        Press <strong className="text-[#E2E8F0]">Run Code</strong> to run the {total} visible tests{' '}
        {onServer ? 'on the game server' : 'locally in your browser'}.
      </div>
    );
  }

  return (
    <section className="rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/95 ring-1 ring-inset ring-[#243047]" aria-label="Test output" aria-live="polite">
      <div className="flex items-center justify-between gap-2 border-b border-[#243047] px-3.5 py-2 font-mono text-xs text-[#94A3B8]">
        <div className="flex items-center gap-2 truncate">
          <Terminal className="h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
          <span className="truncate">{command}</span>
        </div>
        <span className="shrink-0 text-[10px] font-bold uppercase tracking-wider">{statusTag}</span>
      </div>
      <div className="min-h-[4.5rem] px-3.5 py-2.5 font-mono text-xs leading-relaxed">{body}</div>
    </section>
  );
}

export function PatchAlert({
  patch,
  more,
  onShow,
  onAck,
}: {
  patch: PatchRecord;
  more: number;
  onShow: () => void;
  onAck: () => void;
}) {
  const landed = patch.status === 'applied';
  const where = patch.files.map((f) => f.split('/').pop()).join(', ');
  const diffLines = patch.diff
    .split('\n')
    .filter((l) => !l.startsWith('diff --git') && !l.startsWith('index ') && !l.startsWith('--- ') && !l.startsWith('+++ '));

  return (
    <section className="hud-panel-red rounded-xl p-4" aria-label="Incoming patch" role="alert">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-heading flex items-center gap-1.5 text-sm font-bold uppercase text-[#FF6B6B]">
          <AlertTriangle className="h-4 w-4" />
          Incoming Patch
        </h3>
        <span className="rounded bg-[#FF3B3B]/20 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#FF8A8A]">
          {landed ? 'applied' : 'conflict'}
        </span>
      </div>
      <div className="mt-1.5 flex items-center justify-between font-mono text-[11px] text-[#94A3B8]">
        <strong className="text-[#E2E8F0]">{where}</strong>
        <span>window {patch.window}{more ? ` · +${more} more` : ''}</span>
      </div>
      {landed ? (
        <pre className="mt-2 max-h-40 overflow-auto rounded-lg border border-[#FF3B3B]/30 bg-black/50 p-2 font-mono text-[11px] leading-relaxed">
          {diffLines.map((l, i) => (
            <div
              key={i}
              className={
                l.startsWith('-')
                  ? 'bg-[#FF3B3B]/15 text-[#FF9B9B]'
                  : l.startsWith('+')
                    ? 'bg-emerald-500/15 text-emerald-300'
                    : 'text-[#94A3B8]'
              }
            >
              {l || ' '}
            </div>
          ))}
        </pre>
      ) : (
        <p className="mt-2 text-xs text-[#FF9B9B]">
          Patch conflicted with your local edits; a moderator will apply it manually.
        </p>
      )}
      <div className="mt-3 grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={onShow}
          disabled={!landed}
          className="font-heading rounded-lg border border-[#FF3B3B]/70 bg-[#2A0A10] px-2.5 py-2 text-[11px] font-bold uppercase text-[#FF8A8A] disabled:opacity-50"
        >
          Show in Editor
        </button>
        <button
          type="button"
          onClick={onAck}
          className="font-heading rounded-lg border border-[#324261] bg-[#151C2B] px-2.5 py-2 text-[11px] font-bold uppercase text-[#E2E8F0]"
        >
          Understood
        </button>
      </div>
    </section>
  );
}

export function DropTimeline({ ev, rt }: { ev: EventClock; rt: number }) {
  const windows = ev.windows || [240, 540, 840];
  const next = windows.find((w) => w > rt);
  return (
    <ol className="space-y-2 text-xs" aria-label="Patch drop windows">
      {windows.map((w, i) => {
        const done = rt >= w;
        const isNext = w === next;
        return (
          <li key={w} className="flex items-center justify-between gap-2 rounded-lg border border-[#243047] bg-[#0B0F1A]/80 px-3 py-2">
            <span className="flex items-center gap-2">
              {done ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Dot tone={isNext ? 'amber' : 'muted'} />}
              <span className="font-mono font-bold text-[#E2E8F0]">{mmss(w)}</span>
              <span className="text-[#94A3B8]">Drop {i + 1}</span>
            </span>
            <span className={`font-mono text-[10px] font-bold uppercase ${done ? 'text-emerald-400' : isNext ? 'text-amber-300' : 'text-[#64748B]'}`}>
              {done ? 'passed' : isNext ? `in ${mmss(w - rt)}` : 'later'}
            </span>
          </li>
        );
      })}
      <li className="flex items-center justify-between gap-2 rounded-lg border border-dashed border-[#FF3B3B]/45 bg-[#2A0A10]/50 px-3 py-2">
        <span className="flex items-center gap-2">
          <Lock className="h-3.5 w-3.5 text-[#FF3B3B]" />
          <span className="font-mono font-bold text-[#FF6B6B]">{mmss(ev.hard_stop)}</span>
          <span className="text-[#E2E8F0]">Hard Stop</span>
        </span>
        <span className="font-mono text-[10px] font-bold uppercase text-[#FF6B6B]">
          {rt >= ev.hard_stop ? 'locked' : `in ${mmss(ev.hard_stop - rt)}`}
        </span>
      </li>
    </ol>
  );
}
