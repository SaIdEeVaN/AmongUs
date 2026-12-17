import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import Editor from '@monaco-editor/react';
import { Bug, Clock, ShieldAlert, CheckCircle2, XCircle, Hourglass, Send, Terminal } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { SABOTAGE_MISSIONS } from '@/data/mockGameData';
import { formatTimer } from '@/utils/formatters';

export const SabotagePage: React.FC = () => {
  const {
    currentTeam,
    effectiveRole,
    isSpectator,
    currentRound,
    timerSeconds,
    sabotageRequests,
    submitSabotageRequest,
    reviewSabotageRequest,
    setDemoPersona,
  } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [selectedMissionId, setSelectedMissionId] = useState(SABOTAGE_MISSIONS[0].id);
  const selectedMission =
    SABOTAGE_MISSIONS.find((m) => m.id === selectedMissionId) || SABOTAGE_MISSIONS[0];
  const [codeSnippet, setCodeSnippet] = useState(selectedMission.starterPatch);
  const [feedback, setFeedback] = useState('');

  const handleSelectMission = (id: string) => {
    playSfx('click');
    setSelectedMissionId(id);
    const next = SABOTAGE_MISSIONS.find((m) => m.id === id);
    if (next) setCodeSnippet(next.starterPatch);
    setFeedback('');
  };

  const handleRequestSabotage = () => {
    const req = submitSabotageRequest(selectedMission, codeSnippet);
    playSfx('sabotage');
    pushToast('SABOTAGE QUEUED', `${req.id} sent to Zone ${currentTeam.zone} moderator.`, 'danger');
    setFeedback(
      `Sabotage ${req.id} submitted to Zone ${currentTeam.zone} moderator. Status: PENDING REVIEW.`,
    );
  };

  const zoneRequests = sabotageRequests.filter((r) => r.zone === currentTeam.zone);
  const approvedCount = zoneRequests.filter((r) => r.status === 'approved').length;

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="impostor" scene="impostor" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {effectiveRole !== 'impostor' && (
          <HudPanel tone="red" className="mb-6 p-6 text-center">
            <ShieldAlert className="mx-auto h-10 w-10 text-[#FF3B3B]" />
            <h2 className="font-display mt-2 text-2xl uppercase tracking-wider text-[#E2E8F0]">
              Impostor Clearance Required
            </h2>
            <p className="mx-auto mt-1 max-w-lg text-xs text-[#94A3B8]">
              Screen 08 is visible only to Impostor teams during live gameplay. Switch your Demo
              Persona to Impostor below to test controlled sabotage requests.
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-3">
              <TacticalButton variant="primary" size="sm" onClick={() => setDemoPersona('impostor')}>
                <Bug className="h-4 w-4" />
                Switch Demo Persona to Impostor
              </TacticalButton>
              <Link to="/gameplay">
                <TacticalButton variant="ghost" size="sm">
                  Return to Coding IDE
                </TacticalButton>
              </Link>
            </div>
          </HudPanel>
        )}

        {/* Header */}
        <HudPanel tone="red" className="mb-5 px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <motion.span
                  animate={{ opacity: [0.4, 1, 0.4] }}
                  transition={{ duration: 2.2, repeat: Infinity }}
                  className="h-2.5 w-2.5 rounded-full bg-[#FF3B3B]"
                />
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#FF3B3B]">
                  Screen 08 · Sabotage Warning System Armed
                </span>
              </div>
              <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0]">
                IMPOSTOR — <span className="text-[#FF3B3B]">SABOTAGE</span>
              </h1>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#FF3B3B]/20 px-3.5 py-1.5 ring-1 ring-inset ring-[#FF3B3B]/60">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-extrabold text-[#E2E8F0]">
                  R{currentRound} · {formatTimer(timerSeconds)}
                </span>
              </div>
              <Link to="/gameplay">
                <TacticalButton variant="ghost" size="sm">
                  <Terminal className="h-3.5 w-3.5" />
                  Back to IDE
                </TacticalButton>
              </Link>
            </div>
          </div>
        </HudPanel>

        <div className="grid gap-5 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <HudPanel tone="red" className="p-5">
              <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#E2E8F0]">
                Select a Controlled Change to Introduce
              </h2>
              <p className="mt-1 text-xs text-[#94A3B8]">
                All modifications must be reversible, non-malicious, and approved by Zone{' '}
                {currentTeam.zone} moderator.
              </p>

              <div className="mt-4 space-y-2.5">
                {SABOTAGE_MISSIONS.map((mission) => {
                  const selected = mission.id === selectedMissionId;
                  return (
                    <button
                      key={mission.id}
                      type="button"
                      onClick={() => handleSelectMission(mission.id)}
                      className={`flex w-full items-start gap-3 rounded-xl border-2 p-3.5 text-left transition ${
                        selected
                          ? 'border-[#FF3B3B] bg-[#FF3B3B]/15 shadow-[0_0_16px_rgba(255,59,59,0.28)]'
                          : 'border-[#070A12] bg-[#0B0F1A]/85 ring-1 ring-inset ring-[#243047] hover:ring-[#FF3B3B]/50'
                      }`}
                    >
                      <span
                        className={`mt-1 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border-2 ${
                          selected ? 'border-[#FF3B3B]' : 'border-[#64748B]'
                        }`}
                      >
                        {selected && <span className="h-2 w-2 rounded-full bg-[#FF3B3B]" />}
                      </span>
                      <div className="flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-heading text-sm font-bold text-[#E2E8F0]">
                            {mission.title}
                          </span>
                          <span className="font-mono text-[10px] text-[#00E5FF]">
                            {mission.targetFile}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-[#94A3B8]">{mission.description}</p>
                      </div>
                    </button>
                  );
                })}
              </div>

              <div className="mt-5">
                <GameTaskBar
                  label={`Zone ${currentTeam.zone} Sabotage Quota`}
                  completed={Math.min(2, approvedCount)}
                  total={2}
                  tone="red"
                />
              </div>
            </HudPanel>
          </div>

          <div className="space-y-4 lg:col-span-7">
            <HudPanel tone="red" className="overflow-hidden">
              <div className="flex items-center justify-between border-b border-[#243047] bg-[#160F19] px-4 py-2.5">
                <span className="font-mono text-xs text-[#E2E8F0]">
                  Target: <strong className="text-[#FF6B6B]">{selectedMission.targetFile}</strong> ·{' '}
                  {selectedMission.category}
                </span>
                <StatusBadge label={`Risk: ${selectedMission.riskLevel}`} tone="danger" />
              </div>

              <div className="h-[240px] w-full bg-[#1e1e1e]">
                <Editor
                  height="100%"
                  language="python"
                  theme="vs-dark"
                  value={codeSnippet}
                  onChange={(v) => typeof v === 'string' && setCodeSnippet(v)}
                  options={{
                    readOnly: isSpectator || effectiveRole !== 'impostor',
                    fontFamily: 'JetBrains Mono, Consolas, monospace',
                    minimap: { enabled: false },
                    fontSize: 13,
                    scrollBeyondLastLine: false,
                    automaticLayout: true,
                    padding: { top: 12 },
                  }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#243047] bg-[#160F19] px-4 py-3">
                <span className="text-xs text-[#94A3B8]">
                  {feedback || 'Edit payload above and send for zone moderator approval.'}
                </span>
                <TacticalButton
                  variant="primary"
                  size="md"
                  onClick={handleRequestSabotage}
                  disabled={isSpectator || effectiveRole !== 'impostor'}
                >
                  <Send className="h-4 w-4" />
                  Request Sabotage
                </TacticalButton>
              </div>
            </HudPanel>

            <HudPanel tone="default" className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="font-heading text-sm font-bold uppercase text-[#E2E8F0]">
                  Sabotage Submission History (Zone {currentTeam.zone})
                </h3>
                <span className="text-[11px] text-[#64748B]">Simulated Moderator Review</span>
              </div>

              <div className="space-y-2.5">
                {zoneRequests.map((req) => (
                  <div
                    key={req.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#243047] bg-[#0B0F1A]/85 p-3"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-[#FF3B3B]">
                          {req.id}
                        </span>
                        <span className="font-heading text-sm font-bold text-[#E2E8F0]">
                          {req.missionTitle}
                        </span>
                        <span className="font-mono text-[11px] text-[#00E5FF]">
                          ({req.targetFile})
                        </span>
                      </div>
                      <div className="mt-1 truncate font-mono text-[11px] text-[#64748B]">
                        {req.codeSnippet}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {req.status === 'pending' ? (
                        <>
                          <span className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-xs text-amber-300">
                            <Hourglass className="h-3 w-3" />
                            Pending
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              reviewSabotageRequest(req.id, 'approved', 'Approved via demo simulator');
                              playSfx('taskComplete');
                              pushToast('SABOTAGE APPROVED', `${req.id} merged into zone snapshot.`, 'danger');
                            }}
                            className="rounded-lg border border-emerald-500/50 bg-emerald-500/15 px-2.5 py-1 text-[11px] font-bold text-emerald-300 hover:bg-emerald-500/25"
                          >
                            Simulate Approve
                          </button>
                        </>
                      ) : req.status === 'approved' ? (
                        <span className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Approved
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded border border-[#FF3B3B]/40 bg-[#FF3B3B]/10 px-2.5 py-0.5 text-xs font-semibold text-[#FF6B6B]">
                          <XCircle className="h-3.5 w-3.5" />
                          Rejected
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </HudPanel>
          </div>
        </div>
      </main>
    </div>
  );
};
