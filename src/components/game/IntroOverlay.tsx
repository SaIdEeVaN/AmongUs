import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FastForward } from 'lucide-react';
import { useSound } from '@/context/SoundContext';

export const INTRO_SEEN_KEY = 'amongus.intro.seen';
export type IntroPhase = 'playing' | 'revealing' | 'done';

// Crossfade starts inside the video's own expanding red/cyan portal ring (duration: 5.07s)
const FLASH_CROSSFADE_AT_SEC = 4.42;
const CROSSFADE_MS = 640;
const STALL_FALLBACK_MS = 10000;

interface IntroOverlayProps {
  phase: IntroPhase;
  onPhaseChange: (phase: IntroPhase) => void;
}

export const IntroOverlay: React.FC<IntroOverlayProps> = ({ phase, onPhaseChange }) => {
  const { volume, muted, setIntroActive } = useSound();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const finishingRef = useRef(false);
  const fadeTimerRef = useRef<number | null>(null);
  const finishTimerRef = useRef<number | null>(null);
  const [mutedFallback, setMutedFallback] = useState(false);

  const finishIntro = useCallback(
    (immediate = false) => {
      if (finishingRef.current) return;
      finishingRef.current = true;

      try {
        window.sessionStorage.setItem(INTRO_SEEN_KEY, '1');
      } catch {
        // sessionStorage unavailable
      }

      const el = videoRef.current;
      if (fadeTimerRef.current !== null) {
        window.clearInterval(fadeTimerRef.current);
        fadeTimerRef.current = null;
      }

      if (el && !immediate && !el.muted && el.volume > 0.01) {
        // Gently duck intro audio during the portal crossfade so there is no pop
        const startVol = el.volume;
        const steps = 8;
        let step = 0;
        fadeTimerRef.current = window.setInterval(() => {
          step += 1;
          if (!videoRef.current) return;
          if (step >= steps) {
            videoRef.current.volume = 0;
            videoRef.current.muted = true;
            videoRef.current.pause();
            if (fadeTimerRef.current !== null) {
              window.clearInterval(fadeTimerRef.current);
              fadeTimerRef.current = null;
            }
          } else {
            videoRef.current.volume = Math.max(0, startVol * (1 - step / steps));
          }
        }, 32);
      } else if (el) {
        el.muted = true;
        el.pause();
      }

      if (immediate) {
        setIntroActive(false);
        onPhaseChange('done');
        return;
      }

      onPhaseChange('revealing');
      setIntroActive(false);
      finishTimerRef.current = window.setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.muted = true;
          videoRef.current.pause();
        }
        onPhaseChange('done');
      }, CROSSFADE_MS);
    },
    [onPhaseChange, setIntroActive],
  );

  // Claim audio ownership while intro is playing & lock page scroll cleanly
  useEffect(() => {
    if (phase === 'done') return;

    if (phase === 'playing') {
      setIntroActive(true);
      const prevOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      return () => {
        document.body.style.overflow = prevOverflow;
      };
    }
    return undefined;
  }, [phase, setIntroActive]);

  // Release intro audio lock if component unmounts mid-intro (e.g. direct route change)
  useEffect(() => {
    return () => {
      if (fadeTimerRef.current !== null) window.clearInterval(fadeTimerRef.current);
      if (finishTimerRef.current !== null) window.clearTimeout(finishTimerRef.current);
      setIntroActive(false);
    };
  }, [setIntroActive]);

  // Attempt unmuted autoplay first; gracefully fall back to muted autoplay if blocked
  useEffect(() => {
    if (phase !== 'playing') return;
    const el = videoRef.current;
    if (!el) return;

    let cancelled = false;
    el.volume = volume;
    el.muted = muted;

    const tryPlay = () => {
      const p = el.play();
      if (p && typeof p.catch === 'function') {
        p.catch(() => {
          if (cancelled || !videoRef.current) return;
          videoRef.current.muted = true;
          setMutedFallback(true);
          const p2 = videoRef.current.play();
          if (p2 && typeof p2.catch === 'function') {
            p2.catch(() => {
              // Video playback completely blocked or unavailable -> fall back straight to homepage
              if (!cancelled) finishIntro(true);
            });
          }
        });
      }
    };

    tryPlay();

    // Safety fallback if video stalls before ever starting playback
    const stallTimer = window.setTimeout(() => {
      if (!cancelled && videoRef.current && videoRef.current.readyState < 2 && videoRef.current.currentTime === 0) {
        finishIntro(true);
      }
    }, STALL_FALLBACK_MS);

    return () => {
      cancelled = true;
      window.clearTimeout(stallTimer);
    };
    // Intentionally run once when entering 'playing'
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  // Sync volume/mute changes if user interacts during intro
  useEffect(() => {
    const el = videoRef.current;
    if (!el || finishingRef.current) return;
    el.volume = volume;
    if (muted) {
      el.muted = true;
    } else if (!mutedFallback) {
      el.muted = false;
    }
  }, [volume, muted, mutedFallback]);

  // Allow first gesture during muted-fallback intro to unmute intro audio immediately
  useEffect(() => {
    if (phase !== 'playing' || !mutedFallback || muted) return;
    const unmuteOnGesture = (ev: Event) => {
      const target = ev.target;
      if (target instanceof Element && target.closest('[data-skip-intro]')) return;
      const el = videoRef.current;
      if (!el || finishingRef.current) return;
      el.volume = volume;
      el.muted = false;
      setMutedFallback(false);
      void el.play().catch(() => {});
    };
    const opts: AddEventListenerOptions = { capture: true, passive: true, once: true };
    window.addEventListener('pointerdown', unmuteOnGesture, opts);
    window.addEventListener('keydown', unmuteOnGesture, opts);
    window.addEventListener('touchstart', unmuteOnGesture, opts);
    return () => {
      window.removeEventListener('pointerdown', unmuteOnGesture, opts);
      window.removeEventListener('keydown', unmuteOnGesture, opts);
      window.removeEventListener('touchstart', unmuteOnGesture, opts);
    };
  }, [phase, mutedFallback, muted, volume]);

  // Escape key skips intro cleanly
  useEffect(() => {
    if (phase !== 'playing') return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') finishIntro(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [phase, finishIntro]);

  if (phase === 'done') return null;

  return (
    <div
      role="region"
      aria-label="Opening cinematic intro"
      className={`fixed inset-0 z-[100] flex items-center justify-center bg-[#05080F] transition-opacity duration-[620ms] ease-out ${
        phase === 'revealing' ? 'pointer-events-none opacity-0' : 'opacity-100'
      }`}
    >
      <video
        ref={videoRef}
        src="/assets/videos/intro.mp4"
        playsInline
        preload="auto"
        onTimeUpdate={(e) => {
          if (e.currentTarget.currentTime >= FLASH_CROSSFADE_AT_SEC) {
            finishIntro(false);
          }
        }}
        onEnded={() => finishIntro(false)}
        onError={() => finishIntro(true)}
        className="h-full w-full select-none object-contain object-center sm:object-cover"
      />

      {/* Minimal futuristic Skip Intro button */}
      {phase === 'playing' && (
        <button
          type="button"
          data-skip-intro="true"
          onClick={() => finishIntro(false)}
          className="font-heading fixed bottom-5 right-5 z-[110] inline-flex cursor-pointer items-center gap-2 border border-[#22D3EE]/55 bg-[#070B14]/72 px-4 py-2 text-xs font-bold uppercase tracking-[0.18em] text-[#E2E8F0] backdrop-blur-xs transition hover:border-[#22D3EE] hover:bg-[#0C1D2E]/90 hover:text-white focus:outline-none focus:ring-2 focus:ring-[#22D3EE]/70 sm:bottom-7 sm:right-7"
          style={{
            clipPath:
              'polygon(8px 0%, 100% 0%, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0% 100%, 0% 8px)',
          }}
        >
          <span>Skip Intro</span>
          <FastForward className="h-3.5 w-3.5 text-[#22D3EE]" />
        </button>
      )}
    </div>
  );
};
