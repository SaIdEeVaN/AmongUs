import React, { useState } from 'react';
import { BellRing, Play, Pause, RotateCcw, Plus, Minus } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useSound } from '../../context/SoundContext';
import { useCountdown } from '../../hooks/useCountdown';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { formatTimeMMSS } from '../../utils/formatters';

const HUDDLE_SECONDS = 60;

export function BuzzerHuddle() {
  const { moderatorSession } = useAuth();
  const { playSfx } = useSound();
  const [dropsCount, setDropsCount] = useState(2);

  const huddle = useCountdown(HUDDLE_SECONDS, {
    onTick: (sec) => {
      if (sec <= 10 && sec > 0) playSfx('countdown');
    },
    onComplete: () => playSfx('alarm'),
  });

  const statusLabel =
    huddle.secondsLeft === 0
      ? 'Huddle Complete'
      : huddle.isRunning
        ? 'Huddle Active'
        : huddle.secondsLeft < HUDDLE_SECONDS
          ? 'Paused'
          : 'Ready';

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Rapid Synchronization`}
        title="Buzzer Huddle"
        subtitle="Manage the 60-second buzzer huddle window and track total drops logged so far."
        actions={
          <StatusBadge
            variant={huddle.secondsLeft === 0 ? 'danger' : huddle.isRunning ? 'success' : 'cyan'}
            pulse={huddle.isRunning}
          >
            {statusLabel}
          </StatusBadge>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <HudPanel
          variant={huddle.secondsLeft <= 10 && huddle.isRunning ? 'danger' : 'default'}
          className="p-8 lg:col-span-2 text-center"
        >
          <div className="inline-flex items-center gap-2 font-hud text-xs uppercase tracking-[0.22em] text-[#00D9F5] mb-3">
            <BellRing className="h-4 w-4" /> 60-Second Huddle Countdown
          </div>

          <div className="my-4">
            <AnimatedDigits
              value={formatTimeMMSS(huddle.secondsLeft)}
              className={`text-7xl sm:text-8xl font-bold tracking-wider ${
                huddle.secondsLeft <= 10 ? 'text-[#FF343E]' : 'text-white'
              }`}
            />
          </div>

          <div className="mx-auto max-w-md h-3 rounded-full bg-white/10 overflow-hidden mb-7">
            <div
              className={`h-full transition-all duration-300 ${
                huddle.secondsLeft <= 10 ? 'bg-[#FF343E]' : 'bg-[#00D9F5]'
              }`}
              style={{ width: `${(huddle.secondsLeft / HUDDLE_SECONDS) * 100}%` }}
            />
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3">
            {!huddle.isRunning ? (
              <NeonButton
                variant="solidCyan"
                size="lg"
                onClick={huddle.start}
                sfx="notify"
              >
                <Play className="h-4 w-4" /> Start Huddle
              </NeonButton>
            ) : (
              <NeonButton variant="gold" size="lg" onClick={huddle.pause} sfx="click">
                <Pause className="h-4 w-4" /> Pause Huddle
              </NeonButton>
            )}
            <NeonButton
              variant="ghost"
              size="lg"
              onClick={() => huddle.reset(HUDDLE_SECONDS)}
              sfx="click"
            >
              <RotateCcw className="h-4 w-4" /> Reset 60s
            </NeonButton>
          </div>
        </HudPanel>

        <HudPanel className="p-6 flex flex-col justify-between">
          <div>
            <p className="font-hud text-[11px] uppercase tracking-[0.2em] text-slate-400 mb-2">
              Drops So Far
            </p>
            <p className="font-mono-hud text-6xl font-bold text-[#F5C928] leading-none mb-2">
              {dropsCount}
            </p>
            <p className="text-xs text-slate-400 leading-relaxed mb-6">
              Count of huddle drops recorded during the current {moderatorSession?.zoneName} session.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <NeonButton
              variant="ghost"
              size="md"
              className="flex-1"
              onClick={() => setDropsCount((n) => Math.max(0, n - 1))}
              aria-label="Decrement drops"
            >
              <Minus className="h-4 w-4" /> Remove
            </NeonButton>
            <NeonButton
              variant="gold"
              size="md"
              className="flex-1"
              onClick={() => setDropsCount((n) => n + 1)}
              aria-label="Increment drops"
            >
              <Plus className="h-4 w-4" /> Log Drop
            </NeonButton>
          </div>
        </HudPanel>
      </div>
    </div>
  );
}
