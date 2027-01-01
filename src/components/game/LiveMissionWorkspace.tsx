import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Clock,
  Eye,
  FileCode2,
  GitCompare,
  Lightbulb,
  Loader2,
  Play,
  RotateCcw,
  Save,
  Search,
  Send,
  Shield,
  Undo2,
  Vote,
  Wrench,
  XCircle,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CodeEditor } from '@/components/editor/CodeEditor';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import {
  patchedLinesOf,
  useMissionWorkspace,
  useRunnerPhase,
} from '@/hooks/useMissionWorkspace';
import { sortTests, type SummarizedTest } from '@/mission/results.js';
import { formatMmSs, liveApi } from '@/services/liveClient';

interface ScanBar {
  module: string;
  share: number | null;
  green: number;
  teams: number;
}

interface ScanResult {
  bars: ScanBar[];
  teams_reporting: number;
}

function humanTestName(name: string): string {
  const [base, ...rest] = String(name).split('[');
  const text = base.replace(/^test_/, '').replace(/_/g, ' ').trim();
  return (text.charAt(0).toUpperCase() + text.slice(1)) + (rest.length ? `[${rest.join('[')}` : '');
}

const DiffPreview: React.FC<{ diff: string }> = ({ diff }) => {
  const lines = diff
    .split('\n')
    .filter(
      (l) =>
        !l.startsWith('diff --git') &&
        !l.startsWith('index ') &&
        !l.startsWith('--- ') &&
        !l.startsWith('+++ '),
    );
  return (
    <pre className="max-h-40 overflow-auto rounded-lg border border-[#FF3B3B]/35 bg-[#05080F] p-2 font-mono text-[11px] leading-relaxed">
      {lines.map((line, i) => (
        <div
          key={`${i}-${line.slice(0, 12)}`}
          className={
            line.startsWith('-')
              ? 'bg-[#FF3B3B]/15 text-[#FF9B9B]'
              : line.startsWith('+')
                ? 'bg-emerald-500/15 text-[#86EFAC]'
                : 'text-[#94A3B8]'
          }
        >
          {line || ' '}
        </div>
      ))}
    </pre>
  );
};

export const LiveMissionWorkspace: React.FC = () => {
  const navigate = useNavigate();
  const { teamState, rt, reloadTeamState } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const ev = teamState?.event;
  const round = ev?.round || 0;
  const running = ev?.status === 'running';

  const ws = useMissionWorkspace({
    teamId: teamState?.team.id,
    enabled: Boolean(teamState?.team.id),
    running,
    round,
    rev: teamState?.workspace?.rev,
    teamLanguage: teamState?.workspace?.language,
    rt,
    hardStop: ev?.hard_stop || 1320,
    onToast: pushToast,
    onTaskSound: () => playSfx('taskComplete'),
  });
  const runnerState = useRunnerPhase();

  const [activePath, setActivePath] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [scan, setScan] = useState<ScanResult | null>(null);
  const [hintModule, setHintModule] = useState<string | null>(null);
  const [disputeText, setDisputeText] = useState('');
  const [revertFile, setRevertFile] = useState('');
  const [jumpTarget, setJumpTarget] = useState<{ line: number; token: number } | null>(null);
  const [showConflictDiff, setShowConflictDiff] = useState(true);

  const files = ws.files;
  const activeFile = files.find((f) => f.path === activePath) || files[0];

  useEffect(() => {
    if (files.length && (!activePath || !files.some((f) => f.path === activePath))) {
      setActivePath(files[0].path);
      setRevertFile(files[0].path);
    }
  }, [files, activePath]);

  const patchedLines = useMemo(
    () => (activeFile ? patchedLinesOf(activeFile.path, activeFile.content, ws.patches) : []),
    [activeFile, ws.patches],
  );

  const jumpToTest = (t: SummarizedTest) => {
    const targetFile = t.where ? t.where.split(':')[0] : '';
    const lineNum = t.where && t.where.includes(':') ? Number(t.where.split(':')[1]) : 1;
    const match = files.find((f) => f.path === targetFile || f.path.endsWith(`/${targetFile}`));
    if (match) {
      setActivePath(match.path);
      if (Number.isFinite(lineNum) && lineNum > 0) {
        setJumpTarget({ line: lineNum, token: Date.now() });
      }
    }
  };

  const runReactorCheck = async () => {
    setBusy('reactor');
    try {
      if (!(await ws.flush())) {
        pushToast('REACTOR CHECK', 'Save edits and resolve conflicts first.', 'gold');
        return;
      }
      const res = await liveApi<{ fixed?: boolean; message?: string }>('/api/workspace/reactor', {
        method: 'POST',
      });
      pushToast(
        res.fixed ? 'REACTOR FIXED' : 'REACTOR CHECK',
        res.message || 'Checked.',
        res.fixed ? 'success' : 'gold',
      );
      reloadTeamState();
    } catch (e) {
      pushToast('REACTOR CHECK', (e as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const runScan = async () => {
    setBusy('scan');
    try {
      const res = await liveApi<ScanResult>('/api/tools/scan');
      setScan(res);
      reloadTeamState();
    } catch (e) {
      pushToast('SHIP SCAN', (e as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const useHint = async () => {
    setBusy('hint');
    try {
      const res = await liveApi<{ module: string; cost: number }>('/api/tools/hint', {
        method: 'POST',
      });
      setHintModule(res.module);
      pushToast('HINT UNLOCKED', `Check module: ${res.module} (-${res.cost} pts)`, 'gold');
      reloadTeamState();
    } catch (e) {
      pushToast('HINT TOKEN', (e as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const useRevert = async () => {
    const target = revertFile || activeFile?.path;
    if (!target) return;
    if (!window.confirm(`Spend your ONE Revert Token to restore ${target} to round-start state?`)) {
      return;
    }
    setBusy('revert');
    try {
      const res = await liveApi<{ file: string; restored?: boolean }>('/api/tools/revert', {
        method: 'POST',
        body: { file: target },
      });
      pushToast(
        'REVERT TOKEN SPENT',
        res.restored ? `${res.file} restored to round start.` : `Run: ship revert ${res.file}`,
        'cyan',
      );
      await ws.reload();
      ws.resetToSaved(target);
      reloadTeamState();
    } catch (e) {
      pushToast('REVERT FAILED', (e as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const pressBuzzer = async () => {
    setBusy('buzzer');
    try {
      await liveApi('/api/tools/buzzer', { method: 'POST' });
      playSfx('emergency');
      pushToast('EMERGENCY BUZZER', '60-second zone huddle called!', 'danger');
      reloadTeamState();
    } catch (e) {
      pushToast('BUZZER', (e as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const sendDispute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!disputeText.trim()) return;
    setBusy('dispute');
    try {
      await liveApi('/api/dispute', { method: 'POST', body: { text: disputeText.trim() } });
      setDisputeText('');
      pushToast('DISPUTE LOGGED', 'Sent to moderators and judges.', 'cyan');
    } catch (e2) {
      pushToast('DISPUTE FAILED', (e2 as Error).message, 'danger');
    } finally {
      setBusy(null);
    }
  };

  const isGhost = Boolean(teamState?.team.ghost);
  const myZoneReactor = teamState?.reactor.some((r) => r.zone === teamState.team.zone);
  const saveLabel =
    ws.save.state === 'saving'
      ? 'Saving...'
      : ws.save.state === 'dirty'
        ? ws.backedUp
          ? 'Unsaved (draft cached)'
          : 'Unsaved changes'
        : ws.save.state === 'conflict'
          ? 'Conflict — review patch'
          : ws.save.state === 'locked'
            ? 'Round locked'
            : ws.save.state === 'error'
              ? ws.save.retry
                ? 'Offline — will auto-sync'
                : 'Save error'
              : 'All changes saved';

  const saveTone =
    ws.save.state === 'saved'
      ? 'text-emerald-300'
      : ws.save.state === 'saving'
        ? 'text-[#00E5FF]'
        : ws.save.state === 'dirty'
          ? 'text-amber-300'
          : 'text-[#FF8A8A]';

  const latestPatch = ws.newPatches[0];
  const sortedTests = ws.run.tests ? sortTests(ws.run.tests) : [];
  const conflictDiffText = useMemo(() => {
    if (!ws.conflict) return '';
    const mine = ws.drafts[ws.conflict.path] ?? '';
    const theirs = ws.conflict.server.content;
    const a = mine.split('\n');
    const b = theirs.split('\n');
    const lines: string[] = [];
    const maxLen = Math.max(a.length, b.length);
    for (let i = 0; i < maxLen; i++) {
      if (a[i] === b[i]) continue;
      if (a[i] !== undefined) lines.push(`-L${i + 1}: ${a[i]}`);
      if (b[i] !== undefined) lines.push(`+L${i + 1}: ${b[i]}`);
    }
    return lines.length ? lines.join('\n') : '(whitespace difference only)';
  }, [ws.conflict, ws.drafts]);

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="crewmate" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 px-4 py-5 sm:px-6">
        <LiveAlertsBanner />

        {isGhost && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-violet-400/55 bg-violet-950/60 px-4 py-2.5 text-xs text-violet-200">
            <span className="flex items-center gap-2 font-bold">
              <Eye className="h-4 w-4" />
              Ghost Status — You were ejected. You still earn 50% points for organic fixes and can send 10-word ghost whispers during voting.
            </span>
            <Link to="/voting" className="font-bold underline hover:text-white">
              Ghost Whisper →
            </Link>
          </div>
        )}

        <HudPanel tone="default" className="mb-4 px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="font-heading text-[10px] font-bold uppercase tracking-[0.22em] text-[#22D3EE]">
                In-Browser Mission Workspace · {teamState?.team.id || '—'} · Zone {teamState?.team.zone ?? '—'}
              </span>
              <h1 className="font-display text-2xl uppercase tracking-wider text-[#E2E8F0] sm:text-3xl">
                {ev?.round ? `Round ${ev.round} — ${ev.title}` : 'Awaiting Round Start'}
              </h1>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              {!ws.onServer && ws.open && (
                <StatusBadge
                  label={
                    runnerState === 'ready'
                      ? 'Python Ready (Offline)'
                      : runnerState === 'starting'
                        ? 'Loading Python...'
                        : 'Python Standby'
                  }
                  tone={runnerState === 'ready' ? 'ready' : 'waiting'}
                />
              )}
              <StatusBadge
                label={ev?.phase?.toUpperCase() || 'SETUP'}
                tone={ev?.status === 'running' ? 'ready' : 'waiting'}
              />
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3 py-1.5 ring-1 ring-inset ring-[#FF3B3B]/60">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-extrabold text-[#E2E8F0]">
                  {ev?.status === 'running' ? formatMmSs(rt) : '--:--'}
                </span>
              </div>
              <Link to="/role">
                <TacticalButton variant="ghost" size="sm">
                  <Shield className="h-3.5 w-3.5" />
                  Role Gate
                </TacticalButton>
              </Link>
            </div>
          </div>
        </HudPanel>

        {/* Conflict Banner: protects unsaved edits when a sabotage patch or remote save lands */}
        {ws.conflict && (
          <HudPanel tone="red" className="mb-4 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#FF8A8A]">
                <GitCompare className="h-4 w-4 text-[#FF3B3B]" />
                <span>
                  Sync Conflict in <code className="text-white">{ws.conflict.path}</code> (
                  {ws.conflict.server.origin === 'patch' ? 'incoming sabotage patch' : 'remote save'})
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowConflictDiff((v) => !v)}
                className="text-[11px] font-bold text-[#22D3EE] underline"
              >
                {showConflictDiff ? 'Hide diff' : 'Show diff'}
              </button>
            </div>
            <p className="mt-1 text-xs text-[#E2E8F0]">
              Your unsaved edit was preserved locally and was not overwritten. Choose which copy to keep (the other copy is held aside so you can restore it).
            </p>
            {showConflictDiff && <div className="mt-2"><DiffPreview diff={conflictDiffText} /></div>}
            <div className="mt-3 flex flex-wrap gap-2">
              <TacticalButton variant="primary" size="sm" onClick={() => ws.resolveConflict('server')}>
                Accept Server / Patch Copy
              </TacticalButton>
              <TacticalButton variant="accent" size="sm" onClick={() => ws.resolveConflict('mine')}>
                Keep My Edit
              </TacticalButton>
            </div>
          </HudPanel>
        )}

        {/* Set-Aside Restore Bar */}
        {ws.setAside && !ws.conflict && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#22D3EE]/40 bg-[#081926]/90 px-4 py-2 text-xs text-[#CBD5E1]">
            <span>
              Previous copy of <code className="text-[#22D3EE]">{ws.setAside.path}</code> was set aside safely.
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={ws.restoreSetAside}
                className="font-bold text-[#22D3EE] hover:underline"
              >
                Swap Back
              </button>
              <button
                type="button"
                onClick={ws.forgetSetAside}
                className="text-[#94A3B8] hover:text-white"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {/* Incoming Landed Patch Alert */}
        {latestPatch && !ws.conflict && (
          <HudPanel tone="red" className="mb-4 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#FF8A8A]">
                <AlertTriangle className="h-4 w-4 text-[#FF3B3B]" />
                <span>
                  Incoming Patch #{latestPatch.event} (Drop Window {latestPatch.window}) · {latestPatch.status}
                </span>
              </div>
              <div className="flex gap-2">
                {latestPatch.status === 'applied' && latestPatch.files[0] && (
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    onClick={() => setActivePath(latestPatch.files[0])}
                  >
                    Show in Editor
                  </TacticalButton>
                )}
                <TacticalButton
                  variant="accent"
                  size="sm"
                  onClick={() => ws.ackPatch(latestPatch.event)}
                >
                  Understood
                </TacticalButton>
              </div>
            </div>
            {latestPatch.status === 'applied' ? (
              <div className="mt-2">
                <DiffPreview diff={latestPatch.diff} />
              </div>
            ) : (
              <p className="mt-1 text-xs text-[#FCA5A5]">
                Patch could not auto-merge with your edits — your code is untouched. A moderator will apply it manually.
              </p>
            )}
          </HudPanel>
        )}

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left: Brief + Files + Incoming Patches */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="cyan" className="p-4">
              <h2 className="font-heading text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                Mission Brief
              </h2>
              <ul className="mt-2 space-y-1.5 text-xs text-[#E2E8F0]">
                {(teamState?.mission?.brief?.length
                  ? teamState.mission.brief
                  : ['Waiting for round brief from game server.']
                ).map((line) => (
                  <li key={line} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#00E5FF]" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 border-t border-[#243047] pt-2 text-[10px] text-[#94A3B8]">
                Code directly inside this browser — no external VS Code or terminal required. Python tests run offline in a background WebWorker; hidden tests and scoring remain server-side.
              </p>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <h3 className="font-heading mb-2 text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                Workspace Files
              </h3>
              {!ws.open ? (
                <p className="text-xs text-[#94A3B8]">
                  Open the workspace when a round is live to load editable files.
                </p>
              ) : (
                <div className="space-y-1.5">
                  {files.map((f) => {
                    const mod = ws.run.modules?.[f.module];
                    const dotColor = mod
                      ? mod.failed > 0
                        ? 'bg-[#FF3B3B]'
                        : 'bg-emerald-400'
                      : f.origin === 'patch'
                        ? 'bg-amber-400'
                        : 'bg-[#475569]';
                    return (
                      <button
                        key={f.path}
                        type="button"
                        onClick={() => setActivePath(f.path)}
                        className={`flex w-full items-center justify-between rounded-lg border px-2.5 py-2 text-left font-mono text-[11px] transition ${
                          activeFile?.path === f.path
                            ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-white'
                            : 'border-[#243047] bg-[#0B0F1A]/80 text-[#94A3B8] hover:text-white'
                        }`}
                      >
                        <span className="flex min-w-0 items-center gap-1.5 truncate">
                          <span className={`h-2 w-2 shrink-0 rounded-full ${dotColor}`} />
                          <FileCode2 className="h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                          <span className="truncate">{f.path}</span>
                          {f.dirty && <span className="text-amber-300" title="Unsaved">●</span>}
                        </span>
                        <span className="ml-1 shrink-0 text-[10px] text-[#64748B]">v{f.version}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <h3 className="font-heading mb-2 text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                Incoming Patches ({ws.patches.length})
              </h3>
              {ws.patches.length === 0 ? (
                <p className="text-xs text-[#64748B]">No patches landed in this round yet.</p>
              ) : (
                <ul className="space-y-1.5 text-[11px]">
                  {ws.patches.map((p) => (
                    <li
                      key={p.event}
                      className="rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-2.5 py-1.5"
                    >
                      <div className="flex justify-between font-mono text-[#22D3EE]">
                        <span>Patch #{p.event}</span>
                        <span>
                          W{p.window} · {p.status}
                        </span>
                      </div>
                      <div className="truncate text-[#94A3B8]">{p.files.join(', ')}</div>
                    </li>
                  ))}
                </ul>
              )}
            </HudPanel>
          </div>

          {/* Center: CodeMirror 6 + Offline Pyodide Runner + Visible Test Results */}
          <div className="space-y-4 lg:col-span-6">
            <HudPanel tone="default" className="flex flex-col overflow-hidden">
              {!ws.loaded ? (
                <div className="flex min-h-[420px] flex-col items-center justify-center gap-2 text-[#94A3B8]">
                  {ws.loadError ? (
                    <p className="text-xs text-[#FF8A8A]">{ws.loadError}</p>
                  ) : (
                    <>
                      <Loader2 className="h-6 w-6 animate-spin text-[#00E5FF]" />
                      <p className="text-xs">Loading server workspace...</p>
                    </>
                  )}
                </div>
              ) : !ws.open ? (
                <div className="flex min-h-[420px] flex-col items-center justify-center gap-4 p-8 text-center">
                  <FileCode2 className="h-12 w-12 text-[#00E5FF]" />
                  <h2 className="font-display text-2xl uppercase tracking-wider text-white">
                    {ws.locked ? 'Round Locked — Hands Off' : 'Browser Workspace Closed'}
                  </h2>
                  <p className="max-w-md text-xs text-[#94A3B8]">
                    {ws.view?.available
                      ? 'Open your in-browser codebase to edit, autosave, run offline Python tests, and submit directly here.'
                      : 'Wait for the round to start so your team codebase can be opened.'}
                  </p>
                  {ws.view?.available && (
                    <div className="flex flex-wrap justify-center gap-2">
                      {ws.languages.map((lang) => (
                        <TacticalButton
                          key={lang.id}
                          variant="accent"
                          size="sm"
                          onClick={() => void ws.openWorkspace(lang.id)}
                        >
                          Open in {lang.label}
                        </TacticalButton>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#243047] bg-[#0E1424] px-4 py-2.5 text-xs">
                    <div className="flex items-center gap-2 font-mono text-[#E2E8F0]">
                      <FileCode2 className="h-4 w-4 text-[#00E5FF]" />
                      <span>{activeFile?.path}</span>
                      <span className={`text-[10px] font-bold ${saveTone}`}>{saveLabel}</span>
                    </div>
                    <span className="font-mono text-[10px] text-[#94A3B8]">
                      {ws.language} ·{' '}
                      {ws.submission ? `last: ${ws.submission.status}` : 'no upload yet'}
                    </span>
                  </div>
                  <div className="h-[380px] w-full bg-[#1e1e1e]">
                    {activeFile && (
                      <CodeEditor
                        key={`${round}-${activeFile.path}`}
                        label={activeFile.path}
                        value={activeFile.content}
                        readOnly={ws.locked}
                        patchedLines={patchedLines}
                        jumpTo={jumpTarget}
                        onChange={(val) => ws.edit(activeFile.path, val)}
                      />
                    )}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#243047] bg-[#0E1424] px-4 py-3">
                    <div className="flex flex-wrap gap-2">
                      <TacticalButton
                        variant="accent"
                        size="sm"
                        disabled={ws.run.state === 'running' || (ws.onServer && (!ws.codeRuns || ws.locked))}
                        onClick={() => void ws.runCode()}
                      >
                        {ws.run.state === 'running' ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Play className="h-3.5 w-3.5" />
                        )}
                        Run Tests
                      </TacticalButton>
                      <TacticalButton
                        variant="ghost"
                        size="sm"
                        disabled={!activeFile?.dirty || ws.locked}
                        onClick={() => activeFile && ws.resetToSaved(activeFile.path)}
                      >
                        <Undo2 className="h-3.5 w-3.5" />
                        Reset Code
                      </TacticalButton>
                      <TacticalButton
                        variant="ghost"
                        size="sm"
                        disabled={!activeFile?.dirty || ws.locked}
                        onClick={() => void ws.flush()}
                      >
                        <Save className="h-3.5 w-3.5" />
                        Save Now
                      </TacticalButton>
                      {myZoneReactor && (
                        <TacticalButton
                          variant="primary"
                          size="sm"
                          disabled={Boolean(busy)}
                          onClick={() => void runReactorCheck()}
                        >
                          <AlertTriangle className="h-3.5 w-3.5" />
                          Check Reactor
                        </TacticalButton>
                      )}
                    </div>
                    <TacticalButton
                      variant="primary"
                      size="sm"
                      disabled={ws.submitting || ws.locked || !ws.uploads}
                      onClick={() => void ws.submit()}
                    >
                      <Send className="h-3.5 w-3.5" />
                      {ws.submitting ? 'Submitting...' : 'Submit'}
                    </TacticalButton>
                  </div>
                  {!ws.uploads && (
                    <div className="border-t border-amber-500/30 bg-amber-950/35 px-4 py-1.5 text-[10px] text-amber-200">
                      Hidden-test server scoring is disabled in Lite mode. You can still edit, autosave, and run visible tests offline in this browser.
                    </div>
                  )}
                </>
              )}
            </HudPanel>

            {/* Visible Test Results Panel */}
            {ws.open && (
              <HudPanel tone={ws.run.failed ? 'red' : ws.run.state === 'done' ? 'cyan' : 'default'} className="p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-heading text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                    Visible Test Results {ws.total ? `(${ws.total} checks)` : ''}
                  </h3>
                  <span className="font-mono text-[10px] text-[#94A3B8]">
                    {ws.run.state === 'done' && ws.run.seconds != null
                      ? `${ws.run.passed}/${ws.run.total} passed · ${ws.run.seconds}s${ws.run.stale ? ' (stale)' : ''}`
                      : ws.run.state === 'running'
                        ? ws.onServer
                          ? ws.run.stage || 'queued'
                          : runnerState === 'ready'
                            ? 'running pytest...'
                            : 'booting offline Python...'
                        : ws.run.state}
                  </span>
                </div>

                {ws.run.state === 'idle' && (
                  <p className="text-xs text-[#94A3B8]">
                    Click <strong className="text-white">Run Tests</strong> to execute visible pytest checks offline in a WebWorker. Hidden tests and official scores run strictly on the backend.
                  </p>
                )}

                {ws.run.state === 'running' && (
                  <div className="flex items-center gap-2 text-xs text-amber-300">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>
                      {ws.onServer
                        ? 'Running visible tests on server sandbox...'
                        : runnerState === 'ready'
                          ? `Executing ${ws.total || ''} visible pytest checks without blocking editor...`
                          : 'Loading local Python WebAssembly runtime (first run only, zero CDN)...'}
                    </span>
                  </div>
                )}

                {ws.run.state === 'timeout' && (
                  <p className="text-xs text-[#FF8A8A]">
                    Test execution exceeded the time limit and was stopped cleanly (check for infinite loops). The Python worker will restart automatically on your next run.
                  </p>
                )}

                {(ws.run.state === 'error' || ws.run.state === 'stale') && (
                  <p className="text-xs text-amber-300">
                    {ws.run.message || 'Workspace changed. Run tests again to check your latest edits.'}
                  </p>
                )}

                {ws.run.state === 'done' && (
                  <div className="space-y-2">
                    <div className="flex flex-wrap gap-2 text-[11px] font-bold">
                      <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                        {ws.run.passed} Passed
                      </span>
                      <span className="rounded bg-[#FF3B3B]/15 px-2 py-0.5 text-[#FF8A8A]">
                        {ws.run.failed} Failed
                      </span>
                    </div>
                    <ul className="max-h-56 divide-y divide-[#243047]/80 overflow-y-auto pr-1 text-xs">
                      {sortedTests.map((t) => {
                        const ok = t.outcome === 'passed';
                        return (
                          <li key={t.id} className="py-1.5">
                            <button
                              type="button"
                              disabled={ok}
                              onClick={() => jumpToTest(t)}
                              className={`flex w-full items-start gap-2 rounded px-1.5 py-1 text-left ${
                                ok ? 'cursor-default' : 'hover:bg-[#FF3B3B]/10'
                              }`}
                            >
                              {ok ? (
                                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                              ) : (
                                <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF4B4B]" />
                              )}
                              <div className="min-w-0 flex-1">
                                <div className="font-semibold text-[#E2E8F0]">
                                  {humanTestName(t.name)}
                                </div>
                                <div className="font-mono text-[10px] text-[#94A3B8]">
                                  {t.module || 'smoke'}
                                  {t.where ? ` · ${t.where}` : ''}
                                  {!ok && t.message ? (
                                    <span className="block break-words text-[#FF9B9B]">{t.message}</span>
                                  ) : null}
                                </div>
                              </div>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
              </HudPanel>
            )}
          </div>

          {/* Right: Crewmate Tools + Phase Links + Disputes */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="cyan" className="p-4">
              <div className="font-heading mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Wrench className="h-4 w-4" />
                Ship Tools
              </div>
              <div className="space-y-2">
                <TacticalButton
                  variant="accent"
                  size="sm"
                  className="w-full"
                  disabled={busy === 'scan'}
                  onClick={() => void runScan()}
                >
                  <Activity className="h-3.5 w-3.5" />
                  {teamState?.tools.scan ? 'Show Ship Scan' : 'Ship Scan (1/round)'}
                </TacticalButton>
                {scan && (
                  <div className="space-y-1.5 rounded-lg border border-[#243047] bg-[#070B14] p-2.5 text-[11px]">
                    {scan.bars.map((b) => (
                      <div key={b.module} className="flex items-center gap-2">
                        <span className="w-16 truncate text-[#94A3B8]">{b.module}</span>
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-[#1E2A3F]">
                          <div
                            className={
                              b.share != null && b.share < 0.7
                                ? 'h-full bg-[#FF3B3B]'
                                : 'h-full bg-emerald-400'
                            }
                            style={{ width: `${Math.round((b.share || 0) * 100)}%` }}
                          />
                        </div>
                        <span className="font-mono text-[10px] text-[#CBD5E1]">
                          {b.share == null ? '—' : `${b.green}/${b.teams}`}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                <TacticalButton
                  variant="ghost"
                  size="sm"
                  className="w-full"
                  disabled={teamState?.tools.hint || busy === 'hint'}
                  onClick={() => void useHint()}
                >
                  <Lightbulb className="h-3.5 w-3.5 text-amber-300" />
                  {teamState?.tools.hint ? 'Hint Used This Round' : 'Hint Token (-5 pts)'}
                </TacticalButton>
                {hintModule && (
                  <p className="rounded bg-amber-500/15 px-2.5 py-1 text-[11px] font-bold text-amber-300">
                    Organic bug in: <span className="font-mono">{hintModule}</span>
                  </p>
                )}

                <div className="space-y-1.5 rounded-lg border border-[#243047] bg-[#070B14] p-2">
                  <select
                    value={revertFile}
                    onChange={(e) => setRevertFile(e.target.value)}
                    aria-label="File to revert"
                    className="w-full rounded border border-[#324261] bg-[#0B0F1A] px-2 py-1 text-[11px] text-white"
                  >
                    {(files.length
                      ? files.map((f) => f.path)
                      : [
                          'orbitmart/billing.py',
                          'orbitmart/inventory.py',
                          'orbitmart/accounts.py',
                          'orbitmart/shipping.py',
                          'orbitmart/reports.py',
                        ]
                    ).map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    className="w-full"
                    disabled={teamState?.tools.revert || busy === 'revert'}
                    onClick={() => void useRevert()}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    {teamState?.tools.revert ? 'Revert Token Spent' : 'Revert to Round Start (1/game)'}
                  </TacticalButton>
                </div>

                <TacticalButton
                  variant="primary"
                  size="sm"
                  className="w-full"
                  disabled={teamState?.tools.buzzer || busy === 'buzzer'}
                  onClick={() => void pressBuzzer()}
                >
                  <Bell className="h-3.5 w-3.5" />
                  {teamState?.tools.buzzer ? 'Buzzer Used' : 'Emergency Buzzer (60s)'}
                </TacticalButton>
              </div>
            </HudPanel>

            <HudPanel tone="red" className="p-4">
              <div className="font-heading mb-2 text-xs font-bold uppercase tracking-wider text-[#FF6B6B]">
                Round Screens
              </div>
              <div className="space-y-2">
                <TacticalButton
                  variant="accent"
                  size="sm"
                  className="w-full"
                  onClick={() => navigate('/clue-reveal')}
                >
                  <Search className="h-3.5 w-3.5" />
                  Clue Reveal
                </TacticalButton>
                <TacticalButton
                  variant="primary"
                  size="sm"
                  className="w-full"
                  onClick={() => navigate('/voting')}
                >
                  <Vote className="h-3.5 w-3.5" />
                  Emergency Voting
                </TacticalButton>
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <h3 className="font-heading mb-2 text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                Raise Dispute
              </h3>
              <form className="space-y-2" onSubmit={(e) => void sendDispute(e)}>
                <input
                  type="text"
                  value={disputeText}
                  onChange={(e) => setDisputeText(e.target.value)}
                  placeholder="Describe an issue..."
                  className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white outline-none focus:border-[#22D3EE]"
                />
                <TacticalButton
                  variant="ghost"
                  size="sm"
                  className="w-full"
                  type="submit"
                  disabled={busy === 'dispute' || !disputeText.trim()}
                >
                  Log Dispute
                </TacticalButton>
              </form>
            </HudPanel>
          </div>
        </div>
      </main>
    </div>
  );
};
