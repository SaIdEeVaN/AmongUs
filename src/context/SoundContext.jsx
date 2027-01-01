import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { audioService } from '../services/audioService';

const SoundContext = createContext(null);

const STORAGE_KEY_ENABLED = 'amongus_sound_enabled';
const STORAGE_KEY_VOLUME = 'amongus_sound_volume';

export function SoundProvider({ children }) {
  const [soundEnabled, setSoundEnabled] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_KEY_ENABLED) === 'true';
    } catch {
      return false;
    }
  });

  const [volume, setVolumeState] = useState(() => {
    try {
      const saved = parseFloat(localStorage.getItem(STORAGE_KEY_VOLUME));
      return Number.isFinite(saved) ? Math.max(0, Math.min(1, saved)) : 0.55;
    } catch {
      return 0.55;
    }
  });

  const [isUnlocked, setIsUnlocked] = useState(false);

  useEffect(() => {
    audioService.setEnabled(soundEnabled);
    audioService.setVolume(volume);
    try {
      localStorage.setItem(STORAGE_KEY_ENABLED, String(soundEnabled));
      localStorage.setItem(STORAGE_KEY_VOLUME, String(volume));
    } catch {
      // Ignore storage failures
    }
  }, [soundEnabled, volume]);

  // Unlock Web Audio cleanly on first user gesture
  useEffect(() => {
    const unlockOnce = () => {
      audioService.unlock();
      setIsUnlocked(true);
    };
    window.addEventListener('pointerdown', unlockOnce, { once: true, passive: true });
    window.addEventListener('keydown', unlockOnce, { once: true, passive: true });
    return () => {
      window.removeEventListener('pointerdown', unlockOnce);
      window.removeEventListener('keydown', unlockOnce);
    };
  }, []);

  const toggleSound = useCallback(() => {
    audioService.unlock();
    setIsUnlocked(true);
    setSoundEnabled((prev) => {
      const next = !prev;
      audioService.setEnabled(next);
      if (next) {
        setTimeout(() => audioService.play('notify'), 30);
      }
      return next;
    });
  }, []);

  const setVolume = useCallback((nextVol) => {
    const clamped = Math.max(0, Math.min(1, Number(nextVol)));
    setVolumeState(clamped);
    audioService.setVolume(clamped);
  }, []);

  const playSfx = useCallback((name) => {
    audioService.unlock();
    audioService.play(name);
  }, []);

  return (
    <SoundContext.Provider
      value={{
        soundEnabled,
        volume,
        isUnlocked,
        toggleSound,
        setVolume,
        playSfx,
      }}
    >
      {children}
    </SoundContext.Provider>
  );
}

export function useSound() {
  const ctx = useContext(SoundContext);
  if (!ctx) throw new Error('useSound must be used inside SoundProvider');
  return ctx;
}
