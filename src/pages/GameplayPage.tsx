import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Editor from '@monaco-editor/react';
import {
  Play,
  Send,
  Clock,
  FileCode2,
  CheckCircle2,
  XCircle,
  Bug,
  Search,
  Vote,
  RotateCcw,
  Eye,
  Terminal,
  Activity,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { ROUND_CHALLENGES } from '@/data/mockGameData';
import { formatTimer } from '@/utils/formatters';
import { TestCase } from '@/types';

export const GameplayPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    currentTeam,
    effectiveRole,
    isSpectator,
    currentRound,
    timerSeconds,
    zones,
    teams,
    codeFilesByRound,
    submittedFixes,
    updateCodeFile,
    resetRoundCode,
    submitCodeFix,
  } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const challenge = useMemo(
    () => ROUND_CHALLENGES.find((c) => c.round === currentRound) || ROUND_CHALLENGES[0],
    [currentRound],
  );

  const roundFiles = codeFilesByRound[currentRound] || {};
  const [activeFile, setActiveFile] = useState<string>(challenge.files[0].name);
  const [attempts, setAttempts] = useState(2);
  const [testResults, setTestResults] = useState<TestCase[]>(() =>
    challenge.checkFix(roundFiles).results,
  );
  const [consoleLog, setConsoleLog] = useState<string>(
    'Zone snapshot loaded. Edit the faulty module and click "Run Code" to validate.',
  );

  useEffect(() => {
    setActiveFile(challenge.files[0].name);
    setTestResults(challenge.checkFix(codeFilesByRound[currentRound] || {}).results);
    setConsoleLog(`Round ${currentRound}: ${challenge.title} snapshot synchronized.`);
  }, [currentRound, challenge]);

  const currentZone = zones[currentTeam.zone];
  const zoneActiveCount = teams.filter((t) => t.zone === currentTeam.zone && !t.eliminated).length;
  const activeFileContent =
    roundFiles[activeFile] ?? challenge.files.find((f) => f.name === activeFile)?.content ?? '';

  const handleRunCode = () => {
    const evalResult = challenge.checkFix(roundFiles);
    setTestResults(evalResult.results);
    setAttempts((a) => a + 1);
    if (evalResult.passedCount === evalResult.results.length) {
      playSfx('taskComplete');
      pushToast(
        'ALL TESTS PASSING!',
        `Round ${currentRound} diagnostics verified — submit patch to earn points.`,
        'success',
      );
      setConsoleLog(
        `All ${evalResult.results.length} test cases PASSED! Ready to submit verified patch.`,
      );
    } else {
      setConsoleLog(
        `Simulated execution finished: ${evalResult.passedCount}/${evalResult.results.length} test cases passed. Inspect failing assertions.`,
      );
    }
  };

  const handleSubmitFix = () => {
    const evalResult = challenge.checkFix(roundFiles);
    setTestResults(evalResult.results);
    submitCodeFix(currentRound, evalResult.passedCount, evalResult.results.length);
    playSfx('taskComplete');
    pushToast(
      'TASK COMPLETED!',
      `Round ${currentRound} patch locked into Zone ${currentTeam.zone} snapshot.`,
      'success',
    );
    setConsoleLog(
      `Patch committed to Zone ${currentTeam.zone} snapshot (${evalResult.passedCount}/${evalResult.results.length} tests passing).`,
    );
  };

  const passedCount = testResults.filter((t) => t.passed).length;

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground
        variant={effectiveRole === 'impostor' ? 'impostor' : 'default'}
        scene={effectiveRole === 'impostor' ? 'impostor' : 'crewmate'}
        scrim="medium"
      />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 px-4 py-5 sm:px-6">
        {isSpectator && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border-2 border-amber-500/60 bg-amber-500/15 px-4 py-2.5 text-xs text-amber-200">
            <span className="flex items-center gap-2 font-bold">
              <Eye className="h-4 w-4" />
              Spectator Mode Active — Eliminated teams can observe code but cannot submit patches or votes.
            </span>
            <Link to="/leaderboard" className="font-bold underline hover:text-white">
              View Standings →
            </Link>
          </div>
        )}

        {/* Top HUD Bar + Task Progress */}
        <HudPanel tone="default" className="mb-4 px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-heading rounded-lg border-2 border-[#070A12] bg-[#00E5FF] px-2.5 py-0.5 text-xs font-bold text-[#070A12]">
                SCREEN 07
              </span>
              <h1 className="font-display text-2xl uppercase tracking-wider text-[#E2E8F0] sm:text-3xl">
                Round {challenge.round} — {challenge.title}
              </h1>
              <StatusBadge
                label={effectiveRole === 'impostor' ? 'Impostor View' : 'Crewmate View'}
                tone={effectiveRole === 'impostor' ? 'danger' : 'cyan'}
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="w-48 sm:w-56">
                <GameTaskBar
                  label="Task Progress"
                  completed={passedCount}
                  total={testResults.length}
                  tone="green"
                />
              </div>

              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3.5 py-2 ring-1 ring-inset ring-[#FF3B3B]/60">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-lg font-extrabold text-[#E2E8F0]">
                  {formatTimer(timerSeconds)}
                </span>
              </div>

              {effectiveRole === 'impostor' && !isSpectator && (
                <Link to="/sabotage">
                  <TacticalButton variant="primary" size="sm">
                    <Bug className="h-3.5 w-3.5" />
                    Sabotage Panel
                  </TacticalButton>
                </Link>
              )}
            </div>
          </div>
        </HudPanel>

        {/* Main 3-Column IDE Workspace */}
        <div className="grid gap-4 lg:grid-cols-12">
          {/* Left Panel */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="cyan" className="p-4">
              <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#00E5FF]">
                Task & Objectives
              </h2>
              <p className="mt-2 text-xs leading-relaxed text-[#E2E8F0]">
                {challenge.problemStatement}
              </p>
              <ul className="mt-3 space-y-1.5 border-t border-[#243047] pt-3 text-xs text-[#94A3B8]">
                {challenge.objectives.map((obj) => (
                  <li key={obj} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#00E5FF]" />
                    <span>{obj}</span>
                  </li>
                ))}
              </ul>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="font-heading text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                  Zone Snapshot Files
                </span>
                <button
                  type="button"
                  onClick={() => {
                    playSfx('click');
                    resetRoundCode(currentRound);
                  }}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#64748B] hover:text-[#00E5FF]"
                >
                  <RotateCcw className="h-3 w-3" />
                  Reset
                </button>
              </div>
              <div className="space-y-1.5">
                {challenge.files.map((file) => {
                  const selected = file.name === activeFile;
                  return (
                    <button
                      key={file.name}
                      type="button"
                      onClick={() => {
                        playSfx('click');
                        setActiveFile(file.name);
                      }}
                      className={`flex w-full items-center justify-between rounded-xl border-2 px-3 py-2 text-left text-xs transition ${
                        selected
                          ? 'border-[#00E5FF] bg-[#00E5FF]/15 text-[#E2E8F0]'
                          : 'border-[#070A12] bg-[#0B0F1A]/80 text-[#94A3B8] ring-1 ring-inset ring-[#243047] hover:text-[#E2E8F0]'
                      }`}
                    >
                      <span className="flex items-center gap-2 font-mono font-medium">
                        <FileCode2 className="h-3.5 w-3.5 text-[#00E5FF]" />
                        {file.name}
                      </span>
                      <span className="font-mono text-[10px] text-[#64748B]">py</span>
                    </button>
                  );
                })}
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <h3 className="font-heading text-xs font-bold uppercase tracking-wider text-[#E2E8F0]">
                  Test Cases
                </h3>
                <span className="font-mono text-xs font-bold text-[#00E5FF]">
                  {passedCount}/{testResults.length} Passing
                </span>
              </div>
              <div className="space-y-2">
                {testResults.map((tc) => (
                  <div
                    key={tc.id}
                    className="rounded-xl border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#E2E8F0]">{tc.label}</span>
                      {tc.passed ? (
                        <span className="inline-flex items-center gap-1 font-bold text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Pass
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 font-bold text-[#FF3B3B]">
                          <XCircle className="h-3.5 w-3.5" />
                          Fail
                        </span>
                      )}
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-[#64748B]">{tc.expected}</div>
                  </div>
                ))}
              </div>
            </HudPanel>
          </div>

          {/* Center Panel: Practical Distraction-Free Monaco Editor */}
          <div className="flex flex-col gap-4 lg:col-span-6">
            <HudPanel tone="default" className="flex flex-1 flex-col overflow-hidden">
              <div className="flex items-center justify-between border-b border-[#243047] bg-[#0E1424] px-4 py-2.5">
                <div className="flex items-center gap-2 font-mono text-xs text-[#E2E8F0]">
                  <FileCode2 className="h-4 w-4 text-[#00E5FF]" />
                  <span>{activeFile}</span>
                  <span className="rounded bg-[#151C2B] px-2 py-0.5 text-[10px] text-[#94A3B8]">
                    Zone {currentTeam.zone} Snapshot
                  </span>
                </div>
                <span className="text-[11px] font-semibold text-amber-300">Simulated Sandbox</span>
              </div>

              <div className="h-[390px] w-full bg-[#1e1e1e] sm:h-[440px]">
                <Editor
                  height="100%"
                  language="python"
                  theme="vs-dark"
                  value={activeFileContent}
                  onChange={(value) => {
                    if (typeof value === 'string' && !isSpectator) {
                      updateCodeFile(currentRound, activeFile, value);
                    }
                  }}
                  options={{
                    readOnly: isSpectator,
                    fontFamily: 'JetBrains Mono, Consolas, monospace',
                    minimap: { enabled: false },
                    fontSize: 13.5,
                    lineNumbers: 'on',
                    scrollBeyondLastLine: false,
                    automaticLayout: true,
                    padding: { top: 14 },
                  }}
                />
              </div>

              <div className="border-t border-[#243047] bg-[#080B14] px-4 py-2.5 font-mono text-xs text-[#94A3B8]">
                <div className="flex items-center gap-2">
                  <Terminal className="h-3.5 w-3.5 text-[#00E5FF]" />
                  <span>{consoleLog}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#243047] bg-[#0E1424] px-4 py-3">
                <span className="text-xs text-[#64748B]">
                  {submittedFixes[currentRound]
                    ? `Round ${currentRound} fix committed`
                    : 'Fix the bug and run tests to advance task progress'}
                </span>
                <div className="flex items-center gap-3">
                  <TacticalButton
                    variant="accent"
                    size="sm"
                    onClick={handleRunCode}
                    disabled={isSpectator}
                  >
                    <Play className="h-3.5 w-3.5" />
                    Run Code
                  </TacticalButton>
                  <TacticalButton
                    variant="primary"
                    size="sm"
                    onClick={handleSubmitFix}
                    disabled={isSpectator}
                  >
                    <Send className="h-3.5 w-3.5" />
                    Submit Fix
                  </TacticalButton>
                </div>
              </div>
            </HudPanel>
          </div>

          {/* Right Panel: Round Info, Ship Systems Status & Phase Flow */}
          <div className="space-y-4 lg:col-span-3">
            <HudPanel tone="default" className="p-4">
              <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#E2E8F0]">
                Round Info
              </h2>
              <div className="mt-3 space-y-2 text-xs">
                <div className="flex items-center justify-between rounded-xl border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2">
                  <span className="text-[#94A3B8]">Team</span>
                  <span className="font-heading font-bold text-[#00E5FF]">
                    {currentTeam.id} · {currentTeam.name}
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-xl border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2">
                  <span className="text-[#94A3B8]">Attempts</span>
                  <span className="font-mono font-bold text-[#E2E8F0]">{attempts}</span>
                </div>
                <div className="flex items-center justify-between rounded-xl border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2">
                  <span className="text-[#94A3B8]">Team Score</span>
                  <span className="font-heading font-bold text-emerald-400">
                    {currentTeam.score} pts
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-xl border border-[#243047] bg-[#0B0F1A]/85 px-3 py-2">
                  <span className="text-[#94A3B8]">Clue Status</span>
                  <StatusBadge
                    label={currentZone.clueRevealed ? 'Released' : 'Pending'}
                    tone={currentZone.clueRevealed ? 'cyan' : 'waiting'}
                  />
                </div>
              </div>
            </HudPanel>

            {/* Spaceship Systems Status Indicator */}
            <HudPanel tone="default" className="p-4">
              <div className="font-heading mb-2.5 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Activity className="h-4 w-4" />
                Ship Systems Status
              </div>
              <div className="space-y-1.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-[#94A3B8]">Zone {currentTeam.zone} Reactor</span>
                  <span className="font-semibold text-emerald-400">● Online ({zoneActiveCount})</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#94A3B8]">Module Integrity</span>
                  <span
                    className={`font-semibold ${
                      passedCount === testResults.length ? 'text-emerald-400' : 'text-amber-300'
                    }`}
                  >
                    ● {passedCount === testResults.length ? 'Restored' : 'Anomaly'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#94A3B8]">Moderator</span>
                  <span className="text-[#E2E8F0]">{currentZone.moderator}</span>
                </div>
              </div>

              <div className="mt-4">
                <div className="mb-1.5 flex items-center justify-between text-[11px] text-[#94A3B8]">
                  <span>5-Round Progress</span>
                  <span className="font-mono">{currentRound} / 5</span>
                </div>
                <div className="grid grid-cols-5 gap-1.5">
                  {[1, 2, 3, 4, 5].map((r) => (
                    <div
                      key={r}
                      className={`h-2.5 rounded-full border border-[#070A12] ${
                        r < currentRound
                          ? 'bg-emerald-400'
                          : r === currentRound
                            ? 'bg-[#00E5FF]'
                            : 'bg-[#243047]'
                      }`}
                    />
                  ))}
                </div>
              </div>
            </HudPanel>

            <HudPanel tone="red" className="p-4">
              <div className="font-heading mb-2 text-xs font-bold uppercase tracking-wider text-[#FF6B6B]">
                Phase Controls (Demo Flow)
              </div>
              <p className="mb-3 text-xs text-[#94A3B8]">
                Trigger the 3m Clue Reveal or 5m Emergency Meeting phase.
              </p>
              <div className="space-y-2">
                <TacticalButton
                  variant="accent"
                  size="sm"
                  className="w-full"
                  onClick={() => navigate('/clue-reveal')}
                >
                  <Search className="h-3.5 w-3.5" />
                  Proceed to Clue Reveal
                </TacticalButton>
                <TacticalButton
                  variant="primary"
                  size="sm"
                  className="w-full"
                  onClick={() => navigate('/voting')}
                >
                  <Vote className="h-3.5 w-3.5" />
                  Call Emergency Vote
                </TacticalButton>
              </div>
            </HudPanel>
          </div>
        </div>
      </main>
    </div>
  );
};
