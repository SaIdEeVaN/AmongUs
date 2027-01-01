import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Play, Pause, RotateCcw, Maximize2, Minimize2, ArrowLeft } from 'lucide-react';
import { useCountdown } from '../../hooks/useCountdown';
import { useSound } from '../../context/SoundContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { NeonButton } from '../../components/common/NeonButton';
import { SoundToggle } from '../../components/common/SoundToggle';
import { formatTimeHHMMSS } from '../../utils/formatters';

const PRESETS = [
  { label: '1 Min', seconds: 60 },
  { label: '5 Min', seconds: 300 },
  { label: '10 Min', seconds: 600 },
  { label: '20 Min', seconds: 1200 },
  { label: '40 Min', seconds: 2400 },
];

export function LeanStackCountdown() {
  const { playSfx } = useSound();
  const [selectedPreset, setSelectedPreset] = useState(1200);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const timer = useCountdown(selectedPreset, {
    onTick: (sec) => {
      if (sec <= 10 && sec > 0) playSfx('countdown');
    },
    onComplete: () => playSfx('alarm'),
  });

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);

  const toggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      // ignore
    }
  };

  const applyPreset = (secs) => {
    setSelectedPreset(secs);
    timer.reset(secs);
    playSfx('click');
  };

  const isCritical = timer.secondsLeft <= 10 && timer.secondsLeft > 0;
  const isFinished = timer.secondsLeft === 0;

  return (
    <div className="relative min-h-screen flex flex-col bg-[#050811]">
      <StarfieldBackground />

      <header className="relative z-10 px-5 py-4 flex items-center justify-between gap-3">
        <Link
          to="/control"
          className="font-hud inline-flex items-center gap-1.5 text-xs uppercase tracking-wider text-slate-400 hover:text-[#00D9F5]"
        >
          <ArrowLeft className="h-4 w-4" /> Staff Entry
        </Link>
        <div className="flex items-center gap-2">
          <SoundToggle compact />
          <NeonButton variant="ghost" size="sm" onClick={toggleFullscreen}>
            {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
            {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </NeonButton>
        </div>
      </header>

      <main className="relative z-10 flex-1 flex flex-col items-center justify-center px-5 pb-12 text-center">
        <p className="font-hud text-xs uppercase tracking-[0.3em] text-[#00D9F5] mb-3">
          Lean-Stack Fallback Timer
        </p>

        <div className="my-4">
          <AnimatedDigits
            value={formatTimeHHMMSS(timer.secondsLeft)}
            className={`text-[clamp(4.5rem,18vw,13rem)] font-bold leading-none tracking-wider ${
              isFinished || isCritical
                ? 'text-[#FF343E] drop-shadow-[0_0_40px_rgba(255,52,62,0.5)]'
                : 'text-white drop-shadow-[0_0_32px_rgba(0,217,245,0.28)]'
            }`}
          />
        </div>

        {/* Presets */}
        <div className="flex flex-wrap items-center justify-center gap-2 mb-8">
          {PRESETS.map((p) => (
            <button
              key={p.seconds}
              type="button"
              onClick={() => applyPreset(p.seconds)}
              className={`font-hud rounded-sm border px-3.5 py-1.5 text-xs uppercase tracking-wider cursor-pointer transition-colors ${
                selectedPreset === p.seconds
                  ? 'border-[#00D9F5] bg-[#00D9F5]/20 text-[#00D9F5]'
                  : 'border-white/15 bg-white/[0.03] text-slate-400 hover:text-white'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Main Controls */}
        <div className="flex flex-wrap items-center justify-center gap-3">
          {!timer.isRunning && timer.secondsLeft === selectedPreset && (
            <NeonButton variant="solidCyan" size="lg" onClick={timer.start} sfx="notify">
              <Play className="h-5 w-5" /> Start
            </NeonButton>
          )}
          {timer.isRunning && (
            <NeonButton variant="solidGold" size="lg" onClick={timer.pause} sfx="click">
              <Pause className="h-5 w-5" /> Pause
            </NeonButton>
          )}
          {!timer.isRunning && timer.secondsLeft < selectedPreset && timer.secondsLeft > 0 && (
            <NeonButton variant="solidCyan" size="lg" onClick={timer.resume} sfx="approve">
              <Play className="h-5 w-5" /> Resume
            </NeonButton>
          )}
          <NeonButton
            variant="ghost"
            size="lg"
            onClick={() => timer.reset(selectedPreset)}
            sfx="click"
          >
            <RotateCcw className="h-5 w-5" /> Reset
          </NeonButton>
        </div>
      </main>
    </div>
  );
}
