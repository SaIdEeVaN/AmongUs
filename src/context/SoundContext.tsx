import React, { createContext, useContext, useEffect, useState } from 'react';
import { gameSynth, SoundCue } from '@/utils/soundEngine';

interface SoundContextValue {
  muted: boolean;
  volume: number;
  ambientEnabled: boolean;
  toggleMute: () => void;
  setVolume: (v: number) => void;
  toggleAmbient: () => void;
  playSfx: (cue: SoundCue) => void;
}

const SoundContext = createContext<SoundContextValue | null>(null);

export const SoundProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [muted, setMuted] = useState(false);
  const [volume, setVolumeState] = useState(0.45);
  const [ambientEnabled, setAmbientEnabled] = useState(false);

  useEffect(() => {
    gameSynth.setMuted(muted);
  }, [muted]);

  useEffect(() => {
    gameSynth.setVolume(volume);
  }, [volume]);

  const toggleMute = () => setMuted((prev) => !prev);
  const setVolume = (v: number) => setVolumeState(Math.max(0, Math.min(1, v)));

  const toggleAmbient = () => {
    setAmbientEnabled((prev) => {
      const next = !prev;
      gameSynth.setAmbient(next);
      return next;
    });
  };

  const playSfx = (cue: SoundCue) => {
    gameSynth.play(cue);
  };

  return (
    <SoundContext.Provider
      value={{ muted, volume, ambientEnabled, toggleMute, setVolume, toggleAmbient, playSfx }}
    >
      {children}
    </SoundContext.Provider>
  );
};

export function useSound(): SoundContextValue {
  const ctx = useContext(SoundContext);
  if (!ctx) throw new Error('useSound must be used inside SoundProvider');
  return ctx;
}
