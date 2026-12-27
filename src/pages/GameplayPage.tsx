import React, { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Play,
  Send,
  Clock,
  CheckCircle2,
  Eye,
  Terminal,
  Activity,
  Code2,
  AlertTriangle,
  Lock,
  Check,
  Search,
  Vote,
  Trophy,
  Bug,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { ShipToolsPanel } from '@/components/game/ShipToolsPanel';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api, mmss } from '@/services/liveApi';
import { patchedLinesOf, useRunnerPhase, useWarmRunner, useWorkspace } from '@/mission/workspace';
import type { MonacoEditorHandle } from '@/mission/MonacoEditor';
import {
  DropTimeline,
  FileList,
  FileTabs,
  MODULES,
  ModuleBar,
  OutputPanel,
  PatchAlert,
  SaveBadge,
  Spinner,
  TestList,
  ago,
} from '@/mission/parts';

const MonacoCodeEditor = lazy(() => import('@/mission/MonacoEditor'));

const STANDBY: Record<string, string> = {
  setup: 'The event has not started yet. Take your seat and wait for the MC.',
  break: 'Intermission. The next round release remains locked until the MC resumes the clock.',
  finished: 'The competition has ended. View the final standings on the Leaderboard.',
};

const RUN_COMMANDS: Record<string, string> = {
  java: '$ java testkit.Judge --tests tests',
  cpp: '$ g++ -std=c++20 ... && ./tests',
  c: '$ gcc -std=c11 ... && ./tests',
};

export const GameplayPage: React.FC = () => {
  const { state, rt } = useLiveGame();

  if (!state) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="default" scene="crewmate" scrim="medium" />
        <Navbar />
        <main className="relative z-10 grid flex-1 place-items-center p-6 text-sm font-semibold text-[#94A3B8]">
          Loading mission console…
        </main>
      </div>
    );
  }

  return <RoundWorkspace key={`${state.team.id}.${state.event.round}`} state={state} rt={rt} />;
};

const RoundWorkspace: React.FC<{ state: NonNullable<ReturnType<typeof useLiveGame>['state']>; rt: number }> = ({
  state,
  rt,
}) => {
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const notify = (msg: string, tone: 'ok' | 'err' = 'ok', title?: string) => {
    playSfx(tone === 'err' ? 'err' : 'taskComplete');
    pushToast(title || (tone === 'err' ? 'HOLD ON' : 'DONE'), msg, tone === 'err' ? 'danger' : 'success');
  };

  const ev = state.event;
  const m = state.mission || { brief: [], tests: null, doctor: null, upload: null, attempts: 0, drops: 0 };
  const running = ev.status === 'running';
  const enabled = Boolean(state.workspace?.enabled);

  const ws = useWorkspace({
    enabled,
    running,
    round: ev.round,
    rev: state.workspace?.rev,
    rt,
    hardStop: ev.hard_stop,
    toast: notify,
  });

  const phase = useRunnerPhase();
  useWarmRunner(enabled && running && ws.open && !ws.onServer);

  const [activePath, setActivePath] = useState<string | null>(null);
  const [pickedLanguage, setPickedLanguage] = useState<string | null>(null);
  const [reactorBusy, setReactorBusy] = useState(false);
  const editorRef = useRef<MonacoEditorHandle | null>(null);
  const autoRanRef = useRef(false);

  const files = ws.files;
  useEffect(() => {
    if (ws.open && m.upload) void ws.reload();
  }, [m.upload?.status, m.upload?.at]);

  useEffect(() => {
    if (ws.onServer) autoRanRef.current = false;
    if (ws.open && ws.total && files.length && !autoRanRef.current && !ws.onServer) {
      autoRanRef.current = true;
      void ws.runCode({ report: false });
    }
  }, [ws.open, ws.total, files.length, ws.onServer]);

  const active = files.find((f) => f.path === activePath) || files[0];
  const patchedLines = useMemo(
    () => (active ? patchedLinesOf(active.path, active.content, ws.patches) : []),
    [active?.path, active?.content, ws.patches],
  );

  const browser = enabled && ws.open;
  const locked = ws.locked || rt >= ev.hard_stop;
  const commsDown = state.chaos?.card === 'comms_down' && Boolean(state.chaos.ends_rt) && rt < (state.chaos.ends_rt || 0);
  const meltdown = (state.reactor || []).some((r) => r.zone === state.team.zone);
  const clueReady = Boolean(state.clue);

  const busy = ws.run.state === 'running';
  const unavailable = ws.onServer && !ws.codeRuns;
  const canRun = Boolean(active) && !busy && !commsDown && !unavailable && !(ws.onServer && (locked || ws.conflict));

  const doneRun = ws.run.state === 'done' ? ws.run : null;
  const modules = doneRun ? doneRun.modules : m.tests?.modules;
  const passed = doneRun ? doneRun.passed : m.tests?.passed ?? 0;
  const total = doneRun ? doneRun.total : m.tests ? m.tests.passed + m.tests.failed : 0;
  const pct = total ? Math.round((passed / total) * 100) : 0;

  const fileTone = (f: (typeof files)[number]): 'amber' | 'coral' | 'mint' | 'muted' => {
    if (patchedLinesOf(f.path, f.content, ws.patches).length) return 'amber';
    const r = f.module ? modules?.[f.module] : undefined;
    return r ? (r.failed ? 'coral' : 'mint') : 'muted';
  };

  const jumpToTest = (t: { where: string; module: string | null }) => {
    const hit = /^(.*):(\d+)$/.exec(t.where || '');
    const paths = files.map((f) => f.path);
    const home = files.find((f) => f.module === t.module)?.path;
    const target = hit && paths.includes(hit[1]) ? hit[1] : home || null;
    if (!target) return;
    setActivePath(target);
    window.setTimeout(() => editorRef.current?.goTo(hit && hit[1] === target ? Number(hit[2]) : 1), 80);
  };

  const showPatch = (patch: (typeof ws.patches)[number]) => {
    const path = patch.files[0];
    setActivePath(path);
    window.setTimeout(() => {
      const file = files.find((f) => f.path === path);
      const first = file ? patchedLinesOf(path, file.content, [patch])[0] : 1;
      editorRef.current?.goTo(first || 1);
    }, 80);
  };

  const checkReactor = async () => {
    setReactorBusy(true);
    try {
      const reply = await api<{ fixed: boolean }>('/api/workspace/reactor', { method: 'POST' });
      notify(
        reply.fixed ? 'The reactor is stabilized.' : 'Not fixed yet: one more hidden test must pass.',
        reply.fixed ? 'ok' : 'err',
        reply.fixed ? 'MELTDOWN STOPPED' : 'STILL CRITICAL',
      );
    } catch (e: any) {
      notify(e?.message || 'Reactor check failed', 'err');
    } finally {
      setReactorBusy(false);
    }
  };

  const submitHint =
    !state.uploads || !ws.uploads
      ? 'Uploads are disabled on this showcase host.'
      : locked
        ? 'The round is locked past 22:00.'
        : '';

  const chosenLang = pickedLanguage || ws.language;
  const chosenLangLabel = ws.languages.find((l) => l.id === chosenLang)?.label || 'Python';

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="crewmate" scrim="medium" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-5 sm:px-6">
        {state.team.ghost && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border-2 border-amber-500/60 bg-amber-500/15 px-4 py-2.5 text-xs text-amber-200">
            <span className="flex items-center gap-2 font-bold">
              <Eye className="h-4 w-4" />
              Ejected Ghost Status — Fix points earn 50%. Voting and sabotage are locked; you can still send a Ghost Whisper in Voting.
            </span>
            <Link to="/leaderboard" className="font-bold underline hover:text-white">
              View Standings →
            </Link>
          </div>
        )}

        {/* Top HUD Bar */}
        <HudPanel tone="cyan" className="px-4 py-3.5 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-heading rounded-lg border-2 border-[#070A12] bg-[#00E5FF] px-2.5 py-0.5 text-xs font-bold text-[#070A12]">
                SCREEN 07
              </span>
              <h1 className="font-display text-2xl uppercase tracking-wider text-[#E2E8F0] sm:text-3xl">
                {ev.round ? `Round ${ev.round} — ${ev.title}` : 'Standing By'}
              </h1>
              <StatusBadge
                label={`Zone ${state.team.zone ?? '—'}${state.team.ghost ? ' · Ghost' : ''}`}
                tone={state.team.ghost ? 'danger' : 'cyan'}
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="w-44 sm:w-52">
                <div className="mb-1 flex justify-between text-[11px] font-bold uppercase text-[#94A3B8]">
                  <span>Task Progress</span>
                  <span className="text-[#00E5FF]">{total ? `${passed}/${total} (${pct}%)` : 'no run yet'}</span>
                </div>
                <ModuleBar modules={modules} />
              </div>

              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/15 px-3.5 py-1.5 ring-1 ring-inset ring-[#FF3B3B]/50">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-extrabold text-[#E2E8F0]">
                  {running ? mmss(ev.round_seconds - rt) : '--:--'}
                </span>
              </div>
            </div>
          </div>
        </HudPanel>

        {!running ? (
          <HudPanel tone="default" className="p-6 text-center">
            <h2 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">Standing By</h2>
            <p className="mt-2 text-sm text-[#94A3B8]">{STANDBY[ev.status] || `Event status: ${ev.status}`}</p>
          </HudPanel>
        ) : enabled && !ws.loaded && !ws.loadError ? (
          <HudPanel tone="default" className="flex items-center gap-3 p-6 text-sm text-[#94A3B8]">
            <Spinner />
            Fetching your team&apos;s Orbit Mart workspace from the server…
          </HudPanel>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-12">
            {/* LEFT: Brief, Explorer, Test Cases */}
            <div className="space-y-4 lg:col-span-3">
              <HudPanel tone="cyan" className="p-4">
                <h2 className="font-heading text-xs font-bold uppercase tracking-widest text-[#00E5FF]">
                  Task & Objectives
                </h2>
                <p className="mt-2 text-xs font-semibold leading-relaxed text-[#E2E8F0]">
                  {m.brief[0] || 'Fix the defects in the Orbit Mart release.'}
                </p>
                <ul className="mt-2.5 space-y-1.5 border-t border-[#243047] pt-2.5 text-xs text-[#94A3B8]">
                  {m.brief.slice(1).map((b) => (
                    <li key={b} className="flex gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                      <span>{b}</span>
                    </li>
                  ))}
                </ul>
              </HudPanel>

              {browser ? (
                <>
                  <HudPanel tone="default" className="hidden p-4 lg:block">
                    <div className="font-heading mb-2.5 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                      File Explorer
                    </div>
                    <FileList files={files} active={active?.path} onPick={setActivePath} status={fileTone} />
                  </HudPanel>

                  <HudPanel tone="default" className="p-4">
                    <div className="mb-2.5 flex items-center justify-between">
                      <span className="font-heading text-xs font-bold uppercase tracking-widest text-[#00E5FF]">
                        Test Cases
                      </span>
                      {doneRun && (
                        <StatusBadge
                          label={`${doneRun.passed}/${doneRun.total}`}
                          tone={doneRun.failed ? 'danger' : 'ready'}
                        />
                      )}
                    </div>
                    {doneRun ? (
                      <TestList tests={doneRun.tests} onJump={jumpToTest} />
                    ) : busy ? (
                      <p className="text-xs text-[#94A3B8]">Running test suite…</p>
                    ) : (
                      <p className="text-xs text-[#94A3B8]">
                        Press <strong className="text-[#E2E8F0]">Run Code</strong> to see failing assertions here.
                      </p>
                    )}
                  </HudPanel>
                </>
              ) : (
                <HudPanel tone="default" className="p-4">
                  <div className="font-heading mb-2.5 text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                    Orbit Mart Modules
                  </div>
                  <ul className="space-y-2 text-xs">
                    {MODULES.map((mod) => {
                      const r = m.tests?.modules?.[mod];
                      return (
                        <li
                          key={mod}
                          className="flex items-center justify-between rounded-lg border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2"
                        >
                          <span className="flex items-center gap-2 font-mono font-bold text-[#E2E8F0]">
                            <Code2 className="h-3.5 w-3.5 text-[#00E5FF]" />
                            {mod}.py
                          </span>
                          <StatusBadge
                            label={r ? (r.failed ? `${r.failed} fail` : `${r.passed} pass`) : 'no run'}
                            tone={r ? (r.failed ? 'danger' : 'ready') : 'waiting'}
                          />
                        </li>
                      );
                    })}
                  </ul>
                </HudPanel>
              )}
            </div>

            {/* CENTER: Local Monaco Editor or Launch / Ship CLI */}
            <div className="space-y-4 lg:col-span-6">
              {meltdown && browser && !locked && (
                <HudPanel tone="red" className="alarm flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <span className="flex items-center gap-2 text-xs font-bold text-[#F6D0D4]">
                    <AlertTriangle className="h-4 w-4 text-[#FF3B3B]" />
                    Reactor meltdown active in your zone — fix the bug, run tests, then verify!
                  </span>
                  <TacticalButton variant="primary" size="sm" disabled={reactorBusy} onClick={() => void checkReactor()}>
                    {reactorBusy ? 'Checking…' : 'Check Reactor Fix'}
                  </TacticalButton>
                </HudPanel>
              )}

              {browser ? (
                <>
                  <HudPanel tone="cyan" className="overflow-hidden p-0">
                    <div className="border-b border-[#243047] bg-[#0B0F1A]">
                      <FileTabs files={files} active={active?.path} onPick={setActivePath} status={fileTone} />
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#243047] bg-[#0B0F1A]/90 px-4 py-2 font-mono text-xs text-[#94A3B8]">
                      <div className="flex items-center gap-2">
                        {ws.canSwitch && ws.languages.length > 1 && !locked ? (
                          <select
                            aria-label="Change language"
                            value={ws.language}
                            onChange={(e) => void ws.openWorkspace(e.target.value)}
                            className="rounded border border-[#00E5FF]/40 bg-[#151C2B] px-2 py-0.5 font-mono text-xs font-bold text-[#00E5FF]"
                          >
                            {ws.languages.map((l) => (
                              <option key={l.id} value={l.id}>
                                {l.label}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span className="font-bold text-[#00E5FF]">
                            {ws.languages.find((l) => l.id === ws.language)?.label || 'Python'}
                          </span>
                        )}
                        <span className="hidden truncate sm:inline">{active?.path}</span>
                      </div>
                      <SaveBadge save={ws.save} />
                    </div>

                    {ws.conflict && (
                      <div
                        role="alert"
                        className="flex flex-wrap items-center gap-2 border-b border-[#FF3B3B]/50 bg-[#FF3B3B]/15 px-4 py-2.5 text-xs font-bold text-[#FFD0D0]"
                      >
                        <AlertTriangle className="h-4 w-4 text-[#FF3B3B]" />
                        <span className="flex-1">
                          {ws.conflict.path.split('/').pop()} changed on the server while you typed (sabotage patch landed).
                        </span>
                        <TacticalButton variant="accent" size="sm" onClick={() => ws.resolveConflict('server')}>
                          Use Server&apos;s Copy
                        </TacticalButton>
                        <TacticalButton variant="ghost" size="sm" onClick={() => ws.resolveConflict('mine')}>
                          Keep Mine
                        </TacticalButton>
                      </div>
                    )}

                    <div className="relative">
                      {active && (
                        <Suspense
                          fallback={
                            <div className="grid h-[440px] place-items-center bg-[#1e1e1e] text-xs text-[#94A3B8]">
                              Booting offline Monaco editor…
                            </div>
                          }
                        >
                          <MonacoCodeEditor
                            ref={editorRef}
                            path={active.path}
                            value={active.content}
                            readOnly={locked}
                            patchedLines={patchedLines}
                            onChange={(text, p) => ws.edit(p, text)}
                            onRun={canRun ? () => void ws.runCode() : undefined}
                            onSave={() => void ws.flush()}
                          />
                        </Suspense>
                      )}
                      {locked && (
                        <div className="absolute right-3 top-3 z-10 flex items-center gap-1.5 rounded border border-[#FF3B3B] bg-[#3A0D14] px-3 py-1 font-mono text-[11px] font-bold uppercase text-[#FF8A8A]">
                          <Lock className="h-3.5 w-3.5" />
                          Hands off: locked at {mmss(ev.hard_stop)}
                        </div>
                      )}
                    </div>
                  </HudPanel>

                  <OutputPanel
                    run={ws.run}
                    phase={phase}
                    total={ws.total}
                    onServer={ws.onServer}
                    unavailable={unavailable}
                    limitSeconds={ws.onServer ? 20 : 25}
                    command={RUN_COMMANDS[ws.language] || '$ pytest tests'}
                  />

                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-[#070A12] bg-[#151C2B]/90 px-4 py-3 text-xs">
                    <div className="text-[#94A3B8]">
                      {ws.submission || m.upload ? (
                        <>
                          Last upload:{' '}
                          <strong className="text-[#E2E8F0]">{ws.submission?.status || m.upload?.status}</strong>
                          {ws.submission?.summary ? ` · ${ws.submission.summary.hidden_passed} hidden passed` : ''}
                          {' · '}
                          {ago(ws.submission?.received_at || m.upload?.at)}
                        </>
                      ) : (
                        'Auto-submits at 22:00 hard stop · Ctrl+Enter Run · Ctrl+S Save'
                      )}
                    </div>
                    <div className="flex items-center gap-2.5">
                      <TacticalButton
                        variant="accent"
                        size="sm"
                        disabled={!canRun}
                        onClick={() => void ws.runCode()}
                      >
                        <Play className="h-3.5 w-3.5" />
                        {commsDown ? `Comms Down ${mmss((state.chaos?.ends_rt || 0) - rt)}` : busy ? 'Testing…' : 'Run Code'}
                      </TacticalButton>
                      <TacticalButton
                        variant="primary"
                        size="sm"
                        disabled={ws.submitting || Boolean(submitHint)}
                        onClick={() => void ws.submit()}
                        title={submitHint || 'Submit solution to scoring sandbox'}
                      >
                        <Send className="h-3.5 w-3.5" />
                        {ws.submitting ? 'Submitting…' : 'Submit Fix'}
                      </TacticalButton>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  {enabled && (
                    <HudPanel tone="cyan" className="p-6 text-center">
                      <h2 className="font-display text-3xl uppercase tracking-wider text-white">
                        Code in Your Browser
                      </h2>
                      <p className="mx-auto mt-2 max-w-lg text-xs leading-relaxed text-[#94A3B8]">
                        Launch your team&apos;s synchronized Orbit Mart workspace powered by local Monaco and
                        offline WebAssembly pytest. Sabotage patches land identically to the{' '}
                        <code className="font-mono text-[#00E5FF]">ship</code> laptop CLI.
                      </p>
                      {ws.languages.length > 1 && (
                        <div
                          role="radiogroup"
                          aria-label="Workspace programming language"
                          className="mt-4 flex flex-wrap justify-center gap-2"
                        >
                          {ws.languages.map((lang) => (
                            <button
                              key={lang.id}
                              type="button"
                              role="radio"
                              aria-checked={chosenLang === lang.id}
                              onClick={() => setPickedLanguage(lang.id)}
                              className={`rounded-lg border px-3.5 py-1.5 font-mono text-xs font-bold transition ${
                                chosenLang === lang.id
                                  ? 'border-[#00E5FF] bg-[#00E5FF]/20 text-[#00E5FF]'
                                  : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8] hover:text-white'
                              }`}
                            >
                              {lang.label}
                            </button>
                          ))}
                        </div>
                      )}
                      <TacticalButton
                        variant="primary"
                        size="lg"
                        className="mt-5"
                        onClick={() => void ws.openWorkspace(chosenLang)}
                      >
                        <Code2 className="h-4 w-4" />
                        Start Coding in {chosenLangLabel}
                      </TacticalButton>
                    </HudPanel>
                  )}
                  <ShipCliPanel state={state} onCopy={(c) => notify(`Copied "${c}" to clipboard`, 'ok', 'COPIED')} />
                </>
              )}

              {ws.loadError && !ws.loaded && (
                <HudPanel tone="red" className="p-4 text-xs text-[#FF8A8A]">
                  <p>{ws.loadError}</p>
                  <TacticalButton variant="ghost" size="sm" className="mt-2" onClick={() => void ws.reload()}>
                    Retry Workspace
                  </TacticalButton>
                </HudPanel>
              )}
            </div>

            {/* RIGHT: Incoming Patch, Round Info, Drops, Chaos, Navigation */}
            <div className="space-y-4 lg:col-span-3">
              {browser && ws.newPatches[0] && (
                <PatchAlert
                  patch={ws.newPatches[0]}
                  more={ws.newPatches.length - 1}
                  onShow={() => showPatch(ws.newPatches[0])}
                  onAck={() => ws.ack(ws.newPatches[0].event)}
                />
              )}

              <HudPanel tone="default" className="p-4">
                <div className="font-heading mb-3 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                  Round Telemetry
                </div>
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="text-[#94A3B8]">Team</span>
                    <strong className="font-mono text-[#00E5FF]">
                      {state.team.id} · {state.team.name}
                    </strong>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#94A3B8]">Attempts</span>
                    <strong className="font-mono text-[#E2E8F0]">{m.attempts}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#94A3B8]">Team Score</span>
                    <strong className="font-mono text-emerald-400">{state.scores.total} pts</strong>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#94A3B8]">Standing</span>
                    <strong className="font-mono text-[#E2E8F0]">
                      {state.scores.rank ? `#${state.scores.rank} of ${state.scores.zone_size}` : '—'}
                    </strong>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#94A3B8]">Clue Phase</span>
                    <StatusBadge label={clueReady ? 'Clue Ready' : 'Pending 22:00'} tone={clueReady ? 'ready' : 'waiting'} />
                  </div>
                </div>
              </HudPanel>

              <HudPanel tone="default" className="p-4">
                <div className="mb-2.5 flex items-center justify-between">
                  <span className="font-heading text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                    Patch Drops
                  </span>
                  <span className="font-mono text-[11px] text-[#94A3B8]">{m.drops} landed</span>
                </div>
                <DropTimeline ev={ev} rt={rt} />
              </HudPanel>

              <HudPanel tone={state.chaos ? 'default' : 'default'} className="p-4">
                <div className="font-heading mb-1.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-400">
                  <Activity className="h-3.5 w-3.5" />
                  Chaos Card
                </div>
                {state.chaos ? (
                  <>
                    <div className="font-heading text-sm font-bold text-[#E2E8F0]">
                      {state.chaos.text.split(':')[0]}
                    </div>
                    <p className="mt-1 text-xs text-[#E2E8F0]/80">
                      {state.chaos.text.split(':').slice(1).join(':').trim()}
                    </p>
                    {state.chaos.ends_rt && (
                      <div className="mt-2 font-mono text-base font-bold text-amber-300">
                        {mmss(state.chaos.ends_rt - rt)}
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-xs text-[#94A3B8]">
                    {ev.round <= 1 ? 'Round 1 has no chaos card.' : 'Waiting for MC chaos announcement.'}
                  </p>
                )}
              </HudPanel>

              <HudPanel tone="default" className="space-y-2 p-4">
                <div className="font-heading text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                  Phase Transitions
                </div>
                <Link to="/role" className="block">
                  <TacticalButton variant="ghost" size="sm" className="w-full justify-start">
                    <Bug className="h-3.5 w-3.5 text-[#FF3B3B]" />
                    Role / Secret Actions
                  </TacticalButton>
                </Link>
                <Link to="/clue-reveal" className="block">
                  <TacticalButton variant="accent" size="sm" className="w-full justify-start">
                    <Search className="h-3.5 w-3.5" />
                    Clue Reveal
                  </TacticalButton>
                </Link>
                <Link to="/voting" className="block">
                  <TacticalButton variant="primary" size="sm" className="w-full justify-start">
                    <Vote className="h-3.5 w-3.5" />
                    Zone Voting
                  </TacticalButton>
                </Link>
                <Link to="/leaderboard" className="block">
                  <TacticalButton variant="gold" size="sm" className="w-full justify-start">
                    <Trophy className="h-3.5 w-3.5" />
                    Leaderboard
                  </TacticalButton>
                </Link>
              </HudPanel>
            </div>
          </div>
        )}

        {/* Ship Tools section */}
        <section aria-label="Ship tools" className="space-y-3 pt-2">
          <h2 className="font-heading text-xs font-bold uppercase tracking-[0.22em] text-[#00E5FF]">
            Zone Utilities & Diagnostic Tools
          </h2>
          <ShipToolsPanel state={state} toast={notify} onDone={() => void ws.reload()} />
        </section>
      </main>
    </div>
  );
};

const ShipCliPanel: React.FC<{
  state: NonNullable<ReturnType<typeof useLiveGame>['state']>;
  onCopy: (cmd: string) => void;
}> = ({ state, onCopy }) => {
  const m = state.mission;
  const copy = (text: string) => {
    void navigator.clipboard?.writeText(text).then(() => onCopy(text)).catch(() => {});
  };
  return (
    <HudPanel tone="default" className="overflow-hidden p-0">
      <div className="flex items-center justify-between border-b border-[#243047] px-4 py-2.5 font-mono text-xs font-bold text-[#E2E8F0]">
        <span className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-[#00E5FF]" />
          ship CLI · Zone {state.team.zone ?? '—'} Laptop Status
        </span>
        <StatusBadge label={state.uploads ? 'Uploads On' : 'Uploads Off'} tone={state.uploads ? 'ready' : 'waiting'} />
      </div>
      <div className="divide-y divide-[#243047]/60 bg-[#040913] px-4 py-2 font-mono text-xs">
        <div className="flex justify-between py-2">
          <span className="text-[#00E5FF]">$ ship doctor</span>
          <span className={m?.doctor ? (m.doctor.ok ? 'text-emerald-400' : 'text-[#FF6B6B]') : 'text-[#64748B]'}>
            {m?.doctor ? (m.doctor.ok ? 'every check passed' : 'check failed') : 'not run yet'}
          </span>
        </div>
        <div className="flex justify-between py-2">
          <span className="text-[#00E5FF]">$ ship start</span>
          <span className="text-emerald-400">release R{state.event.round} ready</span>
        </div>
        <div className="flex justify-between py-2">
          <span className="text-[#00E5FF]">$ ship watch</span>
          <span className={m?.drops ? 'text-emerald-400' : 'text-[#94A3B8]'}>
            {m?.drops ? `${m.drops} signed patch(es) applied` : 'listening for signed patches'}
          </span>
        </div>
        <div className="flex justify-between py-2">
          <span className="text-[#00E5FF]">$ ship test</span>
          <span className={m?.tests ? (m.tests.failed ? 'text-[#FF6B6B]' : 'text-emerald-400') : 'text-[#64748B]'}>
            {m?.tests ? `${m.tests.passed} passing · ${m.tests.failed} failing` : 'no run yet'}
          </span>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 border-t border-[#243047] px-4 py-2.5">
        {['ship doctor', 'ship start', 'ship watch', 'ship test'].map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => copy(c)}
            className="inline-flex items-center gap-1 rounded border border-[#324261] bg-[#0B0F1A] px-2.5 py-1 font-mono text-[11px] font-bold text-[#00E5FF] hover:border-[#00E5FF]"
          >
            {c}
            <Check className="h-3 w-3 opacity-65" />
          </button>
        ))}
      </div>
    </HudPanel>
  );
};
