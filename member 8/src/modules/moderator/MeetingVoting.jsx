import React, { useState } from 'react';
import { Play, Pause, RotateCcw, SkipForward, Users, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { useCountdown } from '../../hooks/useCountdown';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { formatTimeMMSS } from '../../utils/formatters';

const TURN_DURATION = 20;

export function MeetingVoting() {
  const { moderatorSession } = useAuth();
  const { teams, voteTallies } = useEvent();
  const { playSfx } = useSound();

  const activeTeams = teams.filter(
    (t) => t.zoneId === moderatorSession?.zoneId && !t.isEjected && !t.isDisqualified
  );
  const [teamIndex, setTeamIndex] = useState(0);
  const [votingOpen, setVotingOpen] = useState(false);

  const timer = useCountdown(TURN_DURATION, {
    onTick: (sec) => {
      if (sec <= 5 && sec > 0) playSfx('countdown');
    },
    onComplete: () => playSfx('alarm'),
  });

  const currentTeam = activeTeams[teamIndex] || activeTeams[0];
  const tally = voteTallies[moderatorSession?.zoneId];
  const votesCast = tally ? tally.votes.reduce((sum, v) => sum + v.count, 0) : 0;
  const totalVoters = Math.max(1, activeTeams.length);
  const turnoutPct = Math.min(100, Math.round((votesCast / totalVoters) * 100));

  const nextTeam = () => {
    if (activeTeams.length === 0) return;
    setTeamIndex((prev) => (prev + 1) % activeTeams.length);
    timer.reset(TURN_DURATION);
  };

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • 20-Second Turn Clock`}
        title="Meeting & Voting"
        subtitle="Control the 20-second-per-team discussion timer, track the active speaker, and monitor ballot turnout."
        actions={
          <StatusBadge variant={votingOpen ? 'danger' : 'cyan'} pulse={votingOpen || timer.isRunning}>
            {votingOpen ? 'Voting Open' : timer.isRunning ? 'Discussion Live' : 'Standby'}
          </StatusBadge>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        {/* 20s Discussion Timer */}
        <HudPanel
          variant={timer.secondsLeft <= 5 && timer.isRunning ? 'danger' : 'default'}
          className="p-6 lg:col-span-2 flex flex-col justify-between"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <p className="font-hud text-[11px] uppercase tracking-[0.22em] text-[#00D9F5]">
                Current Speaking Team
              </p>
              <h2 className="font-display-italic text-3xl sm:text-4xl text-white">
                {currentTeam ? currentTeam.name : 'No Active Teams'}
              </h2>
              {currentTeam && (
                <p className="font-mono-hud text-xs text-slate-400">
                  Callsign: {currentTeam.callsign} • Turn {teamIndex + 1} of {activeTeams.length}
                </p>
              )}
            </div>
            <StatusBadge variant={timer.secondsLeft === 0 ? 'danger' : timer.isRunning ? 'success' : 'muted'}>
              {timer.secondsLeft === 0 ? 'Time Up' : timer.isRunning ? 'Running' : 'Paused'}
            </StatusBadge>
          </div>

          <div className="my-5 rounded-sm border border-[#00D9F5]/25 bg-[#060A13]/90 py-8 text-center">
            <AnimatedDigits
              value={formatTimeMMSS(timer.secondsLeft)}
              className={`text-6xl sm:text-7xl font-bold tracking-wider ${
                timer.secondsLeft <= 5 ? 'text-[#FF343E]' : 'text-[#00D9F5]'
              }`}
            />
            <div className="mt-4 mx-auto max-w-md h-2 rounded-full bg-white/10 overflow-hidden px-0">
              <div
                className={`h-full transition-all duration-300 ${
                  timer.secondsLeft <= 5 ? 'bg-[#FF343E]' : 'bg-[#00D9F5]'
                }`}
                style={{ width: `${(timer.secondsLeft / TURN_DURATION) * 100}%` }}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {!timer.isRunning ? (
              <NeonButton variant="solidCyan" onClick={timer.start} sfx="click">
                <Play className="h-4 w-4" /> Start 20s Timer
              </NeonButton>
            ) : (
              <NeonButton variant="gold" onClick={timer.pause} sfx="click">
                <Pause className="h-4 w-4" /> Pause
              </NeonButton>
            )}
            <NeonButton variant="ghost" onClick={() => timer.reset(TURN_DURATION)} sfx="click">
              <RotateCcw className="h-4 w-4" /> Reset 20s
            </NeonButton>
            <NeonButton variant="cyan" onClick={nextTeam} sfx="navigate">
              <SkipForward className="h-4 w-4" /> Next Team
            </NeonButton>
            <NeonButton
              variant={votingOpen ? 'danger' : 'emerald'}
              className="ml-auto"
              onClick={() => setVotingOpen((v) => !v)}
              sfx={votingOpen ? 'click' : 'notify'}
            >
              {votingOpen ? 'Close Voting Window' : 'Open Voting Window'}
            </NeonButton>
          </div>
        </HudPanel>

        {/* Turnout & Queue */}
        <HudPanel className="p-5 flex flex-col justify-between">
          <div>
            <h3 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2 mb-4">
              <Users className="h-4 w-4 text-[#00D9F5]" /> Vote Turnout
            </h3>
            <div className="flex items-end justify-between mb-2">
              <span className="font-mono-hud text-4xl font-bold text-white">{turnoutPct}%</span>
              <span className="font-mono-hud text-xs text-slate-400">
                {votesCast} / {totalVoters} ballots
              </span>
            </div>
            <div className="h-2.5 rounded-full bg-white/10 overflow-hidden mb-5">
              <div
                className="h-full bg-gradient-to-r from-[#00D9F5] to-emerald-400 transition-all duration-300"
                style={{ width: `${turnoutPct}%` }}
              />
            </div>

            <p className="font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-2">
              Speaking Order
            </p>
            <div className="space-y-2">
              {activeTeams.map((t, idx) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => {
                    setTeamIndex(idx);
                    timer.reset(TURN_DURATION);
                    playSfx('click');
                  }}
                  className={`w-full flex items-center justify-between rounded-sm border px-3 py-2 text-xs transition-all cursor-pointer ${
                    idx === teamIndex
                      ? 'border-[#00D9F5] bg-[#00D9F5]/14 text-white'
                      : 'border-white/10 bg-[#080D18]/75 text-slate-300 hover:border-[#00D9F5]/40'
                  }`}
                >
                  <span className="flex items-center gap-2 truncate">
                    <span className="font-mono-hud text-[10px] text-[#00D9F5]">{idx + 1}.</span>
                    <span className="truncate font-medium">{t.name}</span>
                  </span>
                  {idx < teamIndex && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />}
                </button>
              ))}
            </div>
          </div>
        </HudPanel>
      </div>
    </div>
  );
}
