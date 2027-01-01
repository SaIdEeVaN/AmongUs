import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AlertTriangle, Maximize2, ShieldAlert } from 'lucide-react';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useLiveGame } from '@/context/LiveContext';
import { liveApi } from '@/services/liveClient';

export const EVENT_MODE_KEY = 'amongus.event_mode_armed';
const EVENT_MODE_EVENT = 'amongus:event-mode-change';

const GAMEPLAY_ROUTES = [
  '/role',
  '/gameplay',
  '/sabotage',
  '/clue-reveal',
  '/voting',
  '/elimination',
];

const CLIENT_SAME_KIND_COOLDOWN_MS = 3000;
const CLIENT_BURST_COOLDOWN_MS = 1200;

type SecurityEventKind =
  | 'fullscreen_exit'
  | 'tab_hidden'
  | 'window_blur'
  | 'reconnect_outside_fullscreen';

interface WarningInfo {
  kind: SecurityEventKind;
  heading: string;
  message: string;
  at: number;
}

const WARNING_PRIORITY: Record<SecurityEventKind, number> = {
  fullscreen_exit: 3,
  tab_hidden: 2,
  reconnect_outside_fullscreen: 2,
  window_blur: 1,
};

const WARNING_COPY: Record<SecurityEventKind, { heading: string; message: string }> = {
  fullscreen_exit: {
    heading: 'Fullscreen Mode Exited',
    message: 'You left fullscreen while Event Security Mode is active. This exit has been logged for organizer review.',
  },
  tab_hidden: {
    heading: 'Tab Switch Detected',
    message: 'Switching tabs or minimizing the browser window during the event is logged for organizer review.',
  },
  window_blur: {
    heading: 'Window Focus Lost',
    message: 'The competition window lost focus. Please stay inside this browser tab while the event is running.',
  },
  reconnect_outside_fullscreen: {
    heading: 'Reconnected Outside Fullscreen',
    message: 'Your live session reconnected while outside fullscreen mode. Return to fullscreen to continue securely.',
  },
};

function readArmed(): boolean {
  try {
    return window.sessionStorage.getItem(EVENT_MODE_KEY) === '1';
  } catch {
    return false;
  }
}

function writeArmed(value: boolean): void {
  try {
    if (value) window.sessionStorage.setItem(EVENT_MODE_KEY, '1');
    else window.sessionStorage.removeItem(EVENT_MODE_KEY);
  } catch {
    // restricted storage
  }
  window.dispatchEvent(new CustomEvent(EVENT_MODE_EVENT));
}

function isDocumentFullscreen(): boolean {
  if (typeof document === 'undefined') return false;
  const doc = document as Document & { webkitFullscreenElement?: Element | null };
  return Boolean(doc.fullscreenElement || doc.webkitFullscreenElement);
}

/**
 * Arms Event Security Mode and immediately requests fullscreen inside the user's click gesture.
 * Never throws if a browser denies or does not support fullscreen.
 */
export async function armEventFullscreen(): Promise<boolean> {
  writeArmed(true);
  if (typeof document === 'undefined') return false;
  if (isDocumentFullscreen()) return true;
  const el = document.documentElement as HTMLElement & {
    webkitRequestFullscreen?: () => Promise<void> | void;
  };
  try {
    if (el.requestFullscreen) {
      await el.requestFullscreen();
      return true;
    }
    if (el.webkitRequestFullscreen) {
      await el.webkitRequestFullscreen();
      return true;
    }
  } catch {
    // Denied by browser policy or unsupported device; guard displays Return to Fullscreen prompt.
  }
  return false;
}

export function disarmEventFullscreen(): void {
  writeArmed(false);
  if (isDocumentFullscreen()) {
    try {
      void document.exitFullscreen?.();
    } catch {
      // ignore exit failure
    }
  }
}

/**
 * Monitors fullscreen exits, tab switches, window focus loss, and reconnects while an authenticated
 * participant is in an active live event. Automatically disables when event.status === 'finished'.
 *
 * NOTE: Standard web pages cannot completely block OS- or browser-level shortcuts (e.g., Alt+Tab,
 * Esc, Ctrl+W). Violations are strictly logged for organizer review — never auto-disqualification.
 */
export const EventSecurityGuard: React.FC = () => {
  const { isLiveTeam, teamState, wsConnected } = useLiveGame();
  const { pathname } = useLocation();

  const [armed, setArmed] = useState<boolean>(() => (typeof window !== 'undefined' ? readArmed() : false));
  const [warning, setWarning] = useState<WarningInfo | null>(null);
  const [fullscreenNote, setFullscreenNote] = useState<string>('');
  const [bannerDismissed, setBannerDismissed] = useState(false);

  const eventFinished = teamState?.event.status === 'finished';
  const onGameplayRoute = GAMEPLAY_ROUTES.some((r) => pathname.startsWith(r));
  const monitoringActive = Boolean(isLiveTeam && !eventFinished && (armed || onGameplayRoute));

  const lastSentByKindRef = useRef<Record<string, number>>({});
  const lastAnySentRef = useRef<number>(0);
  const blurTimerRef = useRef<number | null>(null);
  const hadWsOpenRef = useRef<boolean>(false);
  const prevWsRef = useRef<boolean>(wsConnected);
  const wasFullscreenRef = useRef<boolean>(isDocumentFullscreen());
  const mountedAtRef = useRef<number>(Date.now());

  useEffect(() => {
    const sync = () => setArmed(readArmed());
    window.addEventListener(EVENT_MODE_EVENT, sync);
    window.addEventListener('storage', sync);
    return () => {
      window.removeEventListener(EVENT_MODE_EVENT, sync);
      window.removeEventListener('storage', sync);
    };
  }, []);

  // Automatically disable monitoring once the event finishes or team signs out.
  useEffect(() => {
    if (eventFinished || !isLiveTeam) {
      if (readArmed()) writeArmed(false);
      setWarning(null);
      setBannerDismissed(false);
      setFullscreenNote('');
      if (eventFinished && isDocumentFullscreen()) {
        try {
          void document.exitFullscreen?.();
        } catch {
          // ignore
        }
      }
    }
  }, [eventFinished, isLiveTeam]);

  const reportEvent = useCallback(
    (kind: SecurityEventKind, detail: string) => {
      if (!monitoringActive) return;
      if (Date.now() - mountedAtRef.current < 300) return;
      const nowMs = Date.now();
      const lastKind = lastSentByKindRef.current[kind] || 0;
      const copy = WARNING_COPY[kind];
      setWarning((prev) => {
        if (prev && !bannerDismissed && WARNING_PRIORITY[prev.kind] > WARNING_PRIORITY[kind]) {
          return prev;
        }
        return { kind, heading: copy.heading, message: copy.message, at: nowMs };
      });
      setBannerDismissed(false);
      // Client-side deduplication (paired with authoritative server-side dedup).
      if (nowMs - lastKind < CLIENT_SAME_KIND_COOLDOWN_MS) return;
      if (kind === 'window_blur' && nowMs - lastAnySentRef.current < CLIENT_BURST_COOLDOWN_MS) return;
      lastSentByKindRef.current[kind] = nowMs;
      lastAnySentRef.current = nowMs;
      void liveApi('/api/security/event', {
        method: 'POST',
        body: { kind, detail: `${detail} [${pathname}]`.slice(0, 190) },
      }).catch(() => {
        // Offline or server busy; warning still shows locally.
      });
    },
    [monitoringActive, pathname, bannerDismissed],
  );

  // If armed or on gameplay route and not fullscreen, prompt politely (without false-flagging initial load).
  useEffect(() => {
    if (!monitoringActive) return;
    if (isDocumentFullscreen()) {
      wasFullscreenRef.current = true;
      setFullscreenNote('');
      if (warning?.kind === 'fullscreen_exit' || warning?.kind === 'reconnect_outside_fullscreen') {
        setWarning(null);
      }
    }
  }, [monitoringActive, pathname, warning?.kind]);

  // Core DOM security listeners.
  useEffect(() => {
    if (!monitoringActive) return;

    const onFullscreenChange = () => {
      const fs = isDocumentFullscreen();
      if (fs) {
        wasFullscreenRef.current = true;
        setFullscreenNote('');
        setWarning(null);
        setBannerDismissed(false);
      } else if (wasFullscreenRef.current || armed) {
        wasFullscreenRef.current = false;
        reportEvent('fullscreen_exit', 'Exited fullscreen mode');
      }
    };

    const onVisibilityChange = () => {
      if (document.hidden) {
        if (blurTimerRef.current !== null) {
          window.clearTimeout(blurTimerRef.current);
          blurTimerRef.current = null;
        }
        reportEvent('tab_hidden', 'Page visibility became hidden');
      }
    };

    const onBlur = () => {
      if (blurTimerRef.current !== null) window.clearTimeout(blurTimerRef.current);
      // Small delay avoids false positives when moving focus inside the page or opening browser UI momentarily.
      blurTimerRef.current = window.setTimeout(() => {
        blurTimerRef.current = null;
        if (!document.hidden && !document.hasFocus()) {
          reportEvent('window_blur', 'Browser window lost focus');
        }
      }, 150);
    };

    const onFocus = () => {
      if (blurTimerRef.current !== null) {
        window.clearTimeout(blurTimerRef.current);
        blurTimerRef.current = null;
      }
    };

    document.addEventListener('fullscreenchange', onFullscreenChange);
    document.addEventListener('webkitfullscreenchange', onFullscreenChange as EventListener);
    document.addEventListener('visibilitychange', onVisibilityChange);
    window.addEventListener('blur', onBlur);
    window.addEventListener('focus', onFocus);

    return () => {
      if (blurTimerRef.current !== null) {
        window.clearTimeout(blurTimerRef.current);
        blurTimerRef.current = null;
      }
      document.removeEventListener('fullscreenchange', onFullscreenChange);
      document.removeEventListener('webkitfullscreenchange', onFullscreenChange as EventListener);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      window.removeEventListener('blur', onBlur);
      window.removeEventListener('focus', onFocus);
    };
  }, [monitoringActive, armed, reportEvent]);

  // Detect WebSocket reconnection while outside fullscreen.
  useEffect(() => {
    const prev = prevWsRef.current;
    prevWsRef.current = wsConnected;
    if (wsConnected && !prev) {
      if (hadWsOpenRef.current && monitoringActive && armed && !isDocumentFullscreen()) {
        reportEvent('reconnect_outside_fullscreen', 'Live WebSocket reconnected outside fullscreen');
      }
      hadWsOpenRef.current = true;
    }
  }, [wsConnected, monitoringActive, armed, reportEvent]);

  const handleReturnFullscreen = async () => {
    const ok = await armEventFullscreen();
    if (ok) {
      wasFullscreenRef.current = true;
      setFullscreenNote('');
      setWarning(null);
      setBannerDismissed(false);
    } else {
      setFullscreenNote(
        'Your browser prevented automatic fullscreen. Press F11 (or allow fullscreen permissions) to return.',
      );
    }
  };

  if (!monitoringActive) return null;

  const outsideFullscreen = !isDocumentFullscreen();
  const showOverlay = Boolean(warning && !bannerDismissed);
  const showCompactBar = !showOverlay && outsideFullscreen;

  return (
    <>
      {showCompactBar && (
        <div
          role="status"
          className="fixed bottom-4 left-1/2 z-[70] flex w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2 flex-wrap items-center justify-between gap-2 rounded-xl border-2 border-[#FF3B3B]/75 bg-[#1B070C]/95 px-4 py-2.5 text-xs text-[#FEE2E2] shadow-[0_8px_28px_rgba(0,0,0,0.65)] backdrop-blur-sm"
        >
          <span className="flex items-center gap-2 font-semibold">
            <ShieldAlert className="h-4 w-4 shrink-0 text-[#FF5252]" />
            <span>
              Event Security Mode active — stay in fullscreen during gameplay.
            </span>
          </span>
          <TacticalButton variant="primary" size="sm" onClick={() => void handleReturnFullscreen()}>
            <Maximize2 className="h-3.5 w-3.5" />
            Return to Fullscreen
          </TacticalButton>
        </div>
      )}

      {showOverlay && warning && (
        <div
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="security-warning-title"
          className="fixed inset-0 z-[90] flex items-center justify-center bg-[#04060D]/88 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-lg rounded-2xl border-2 border-[#FF3B3B] bg-[#12070C] p-6 text-center shadow-[0_0_50px_rgba(255,59,59,0.35)]">
            <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full border-2 border-[#FF3B3B]/70 bg-[#FF3B3B]/15">
              <AlertTriangle className="h-7 w-7 text-[#FF4B4B]" />
            </div>
            <p className="font-heading text-[10px] font-bold uppercase tracking-[0.26em] text-[#FCA5A5]">
              Event Security Monitor
            </p>
            <h2
              id="security-warning-title"
              className="font-display mt-1 text-3xl uppercase tracking-wider text-white"
            >
              {warning.heading}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#E2E8F0]">{warning.message}</p>
            <p className="mt-3 rounded-lg border border-[#243047] bg-[#0B0F1A]/90 px-3 py-2 text-[11px] leading-relaxed text-[#94A3B8]">
              Events are logged for organizer review only — you are never automatically disqualified.
              Note: web browsers cannot completely block OS- or browser-level shortcuts (such as Alt+Tab or Esc).
            </p>
            {fullscreenNote && (
              <p className="mt-2 text-[11px] font-semibold text-amber-300">{fullscreenNote}</p>
            )}
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <TacticalButton
                variant="primary"
                size="md"
                onClick={() => void handleReturnFullscreen()}
              >
                <Maximize2 className="h-4 w-4" />
                Return to Fullscreen
              </TacticalButton>
              {(fullscreenNote || isDocumentFullscreen()) && (
                <TacticalButton
                  variant="ghost"
                  size="md"
                  onClick={() => setBannerDismissed(true)}
                >
                  Continue to Event
                </TacticalButton>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
