import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { gameSynth, SoundCue } from '@/utils/soundEngine';

const VOLUME_STORAGE_KEY = 'amongus.audio.volume';
const MUTED_STORAGE_KEY = 'amongus.audio.muted';
const DEFAULT_VOLUME = 0.4;

function loadStoredVolume(): number {
  if (typeof window === 'undefined') return DEFAULT_VOLUME;
  try {
    const raw = window.localStorage.getItem(VOLUME_STORAGE_KEY);
    if (raw === null) return DEFAULT_VOLUME;
    const parsed = Number(raw);
    return Number.isFinite(parsed) && parsed >= 0 && parsed <= 1 ? parsed : DEFAULT_VOLUME;
  } catch {
    return DEFAULT_VOLUME;
  }
}

function loadStoredMuted(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(MUTED_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

interface SoundContextValue {
  muted: boolean;
  volume: number;
  ambientEnabled: boolean;
  audioUnlocked: boolean;
  introActive: boolean;
  toggleMute: () => void;
  setVolume: (v: number) => void;
  toggleAmbient: () => void;
  setIntroActive: (active: boolean) => void;
  registerHeroVideo: (el: HTMLVideoElement | null) => void;
  playSfx: (cue: SoundCue) => void;
}

const SoundContext = createContext<SoundContextValue | null>(null);

export const SoundProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [muted, setMuted] = useState<boolean>(loadStoredMuted);
  const [volume, setVolumeState] = useState<number>(loadStoredVolume);
  const [ambientEnabled, setAmbientEnabled] = useState(false);
  const [audioUnlocked, setAudioUnlocked] = useState(false);
  const [introActive, setIntroActiveState] = useState(false);
  const [hasHeroVideo, setHasHeroVideo] = useState(false);

  const heroVideoRef = useRef<HTMLVideoElement | null>(null);
  const stateRef = useRef({ muted, volume, ambientEnabled, audioUnlocked, introActive });
  stateRef.current = { muted, volume, ambientEnabled, audioUnlocked, introActive };

  const syncHeroVideo = useCallback(
    (
      video: HTMLVideoElement | null,
      opts: { muted: boolean; volume: number; ambientEnabled: boolean; audioUnlocked: boolean; introActive: boolean },
      attemptPlay = false,
    ) => {
      if (!video) return;
      video.volume = opts.volume;
      const shouldBeMuted =
        opts.muted || !opts.audioUnlocked || opts.introActive || opts.ambientEnabled;
      video.muted = shouldBeMuted;

      // Never play hero video audio while an opening intro owns audio.
      if (opts.introActive) {
        if (!video.paused) video.pause();
        return;
      }

      if (attemptPlay || video.paused) {
        const playPromise = video.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(() => {
            // Browser blocked unmuted playback: fall back cleanly to muted video.
            if (heroVideoRef.current === video) {
              video.muted = true;
              if (video.paused) {
                void video.play().catch(() => {});
              }
            }
          });
        }
      }
    },
    [],
  );

  // Persist user preferences in localStorage
  useEffect(() => {
    try {
      window.localStorage.setItem(MUTED_STORAGE_KEY, String(muted));
    } catch {
      // ignore storage errors in restricted browsing modes
    }
    gameSynth.setMuted(muted);
  }, [muted]);

  useEffect(() => {
    try {
      window.localStorage.setItem(VOLUME_STORAGE_KEY, String(volume));
    } catch {
      // ignore storage errors in restricted browsing modes
    }
    gameSynth.setVolume(volume);
  }, [volume]);

  // Keep hero video element synchronized with volume, mute, unlock, intro & ambient states
  useEffect(() => {
    syncHeroVideo(heroVideoRef.current, { muted, volume, ambientEnabled, audioUnlocked, introActive });
  }, [muted, volume, ambientEnabled, audioUnlocked, introActive, hasHeroVideo, syncHeroVideo]);

  // Prevent synthesized ambient hum from overlapping active homepage video audio or opening intro audio
  useEffect(() => {
    if (ambientEnabled && !introActive) {
      // Hero video automatically mutes when ambientEnabled is true (above), so only one bg track plays.
      gameSynth.setAmbient(true);
    } else {
      gameSynth.setAmbient(false);
    }
  }, [ambientEnabled, introActive]);

  // Unlock original video audio synchronously inside the user's first interaction gesture
  useEffect(() => {
    if (audioUnlocked) return;

    const unlock = (event: Event) => {
      const target = event.target;
      const clickedMuteToggle =
        target instanceof Element &&
        Boolean(target.closest('button[aria-label*="mute" i]'));

      setAudioUnlocked(true);
      const cur = stateRef.current;
      // Avoid a brief unmuted burst when the user's very first action is clicking Mute
      if (!clickedMuteToggle) {
        syncHeroVideo(
          heroVideoRef.current,
          { ...cur, audioUnlocked: true },
          true,
        );
      }
      cleanup();
    };

    const opts: AddEventListenerOptions = { capture: true, passive: true };
    const cleanup = () => {
      window.removeEventListener('pointerdown', unlock, opts);
      window.removeEventListener('keydown', unlock, opts);
      window.removeEventListener('touchstart', unlock, opts);
    };

    window.addEventListener('pointerdown', unlock, opts);
    window.addEventListener('keydown', unlock, opts);
    window.addEventListener('touchstart', unlock, opts);
    return cleanup;
  }, [audioUnlocked, syncHeroVideo]);

  // Singleton registration ensures zero duplicate audio playback across mounts/StrictMode/routes
  const registerHeroVideo = useCallback(
    (el: HTMLVideoElement | null) => {
      const prev = heroVideoRef.current;
      if (prev && prev !== el) {
        prev.muted = true;
        prev.pause();
      }
      heroVideoRef.current = el;
      setHasHeroVideo(Boolean(el));
      if (el) {
        syncHeroVideo(el, stateRef.current, true);
      }
    },
    [syncHeroVideo],
  );

  const toggleMute = useCallback(() => setMuted((prev) => !prev), []);

  const setVolume = useCallback((v: number) => {
    const clamped = Math.max(0, Math.min(1, Number.isFinite(v) ? v : DEFAULT_VOLUME));
    setVolumeState(clamped);
    // Adjusting volume upward while muted keeps mute state clear unless already unmuted
  }, []);

  const toggleAmbient = useCallback(() => {
    setAmbientEnabled((prev) => !prev);
  }, []);

  const setIntroActive = useCallback((active: boolean) => {
    setIntroActiveState(active);
  }, []);

  const playSfx = useCallback((cue: SoundCue) => {
    gameSynth.play(cue);
  }, []);

  return (
    <SoundContext.Provider
      value={{
        muted,
        volume,
        ambientEnabled,
        audioUnlocked,
        introActive,
        toggleMute,
        setVolume,
        toggleAmbient,
        setIntroActive,
        registerHeroVideo,
        playSfx,
      }}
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
