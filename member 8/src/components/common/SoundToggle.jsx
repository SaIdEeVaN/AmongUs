import React from 'react';
import { Volume2, VolumeX, Radio } from 'lucide-react';
import { useSound } from '../../context/SoundContext';

export function SoundToggle({ compact = false, className = '' }) {
  const { soundEnabled, volume, toggleSound, setVolume } = useSound();

  return (
    <div
      className={`inline-flex items-center gap-2.5 rounded-full border border-[#00D9F5]/45 bg-[#08121E]/90 px-3.5 py-1.5 shadow-[0_0_16px_rgba(0,217,245,0.16)] backdrop-blur-md ${className}`}
    >
      <button
        type="button"
        onClick={toggleSound}
        aria-label={soundEnabled ? 'Mute sound effects' : 'Enable sound effects'}
        aria-pressed={soundEnabled}
        className={`inline-flex items-center gap-1.5 transition-colors cursor-pointer ${
          soundEnabled ? 'text-[#00D9F5]' : 'text-slate-400 hover:text-[#00D9F5]'
        }`}
      >
        {soundEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
        <span className="sr-only">{soundEnabled ? 'SFX ON' : 'SFX OFF'}</span>
      </button>

      {!compact && (
        <>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={soundEnabled ? volume : 0}
            onChange={(e) => {
              const next = parseFloat(e.target.value);
              setVolume(next);
              if (!soundEnabled && next > 0) toggleSound();
            }}
            aria-label="Sound volume"
            className="ref-audio-slider w-16 sm:w-20 cursor-pointer"
          />
          <Radio
            className={`h-3.5 w-3.5 shrink-0 ${
              soundEnabled ? 'text-[#00D9F5]' : 'text-slate-500'
            }`}
            aria-hidden="true"
          />
        </>
      )}
    </div>
  );
}
