import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  Bug,
  CheckCircle2,
  EyeOff,
  Lock,
  ShieldCheck,
  Terminal,
  AlertTriangle,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { armEventFullscreen } from '@/components/game/EventSecurityGuard';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { liveApi } from '@/services/liveClient';

const HOLD_MS = 700;
const AUTO_HIDE_MS = 12000;

interface RevealedRole {
  role: 'crewmate' | 'impostor';
  ally: { id: string; name: string } | null;
}

/**
 * Live hold-to-reveal role screen.
 * SECURITY: Secret role and ally live strictly in volatile React memory and are NEVER written
 * to localStorage, sessionStorage, cookies, URLs, or console logs. Auto-hides after 12s idle.
 */
export const RoleGatePage: React.FC = () => {
  const navigate = useNavigate();
  const { teamState, isLiveTeam } = useLiveGame();
  const { playSfx } = useSound();
  const reduceMotion = useReducedMotion();

  const [holdProgress, setHoldProgress] = useState(0);
  const [roleInfo, setRoleInfo] = useState<RevealedRole | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const rafRef = useRef<number | null>(null);
  const startedRef = useRef<number>(0);
  const lastTouchRef = useRef<number>(Date.now());
  const holdingRef = useRef(false);

  const clearRole = useCallback(() => {
    setRoleInfo(null);
    setHoldProgress(0);
  }, []);

  const reveal = useCallback(async () => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await liveApi<RevealedRole>('/api/role/reveal', { method: 'POST' });
      lastTouchRef.current = Date.now();
      setRoleInfo(data);
      playSfx(data.role === 'impostor' ? 'roleImpostor' : 'roleCrewmate');
    } catch (e) {
      setError((e as Error).message || 'Could not decrypt role.');
    } finally {
      setBusy(false);
      setHoldProgress(0);
    }
  }, [busy, playSfx]);

  const stopHold = useCallback(() => {
    holdingRef.current = false;
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    setHoldProgress(0);
  }, []);

  const startHold = useCallback(() => {
    if (!teamState?.event.reveal_open || busy || roleInfo) return;
    holdingRef.current = true;
    startedRef.current = performance.now();
    const tick = (now: number) => {
      if (!holdingRef.current) return;
      const pct = Math.min(1, (now - startedRef.current) / HOLD_MS);
      setHoldProgress(pct);
      if (pct >= 1) {
        holdingRef.current = false;
        rafRef.current = null;
        void reveal();
        return;
      }
      rafRef.current = window.requestAnimationFrame(tick);
    };
    rafRef.current = window.requestAnimationFrame(tick);
  }, [busy, reveal, roleInfo, teamState?.event.reveal_open]);

  // Auto-hide secret role after 12 seconds of inactivity
  useEffect(() => {
    if (!roleInfo) return;
    const poke = () => {
      lastTouchRef.current = Date.now();
    };
    window.addEventListener('pointerdown', poke, { passive: true });
    window.addEventListener('keydown', poke);
    const id = window.setInterval(() => {
      if (Date.now() - lastTouchRef.current > AUTO_HIDE_MS) {
        clearRole();
      }
    }, 500);
    return () => {
      window.removeEventListener('pointerdown', poke);
      window.removeEventListener('keydown', poke);
      window.clearInterval(id);
    };
  }, [roleInfo, clearRole]);

  // Clear role on unmount or tab backgrounding
  useEffect(() => {
    const onVis = () => {
      if (document.hidden) clearRole();
    };
    document.addEventListener('visibilitychange', onVis);
    return () => {
      document.removeEventListener('visibilitychange', onVis);
      stopHold();
    };
  }, [clearRole, stopHold]);

  if (!isLiveTeam) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="medium" />
        <Navbar />
        <main className="relative z-10 mx-auto flex w-full max-w-lg flex-1 items-center justify-center px-4 py-12">
          <HudPanel tone="cyan" className="w-full p-8 text-center">
            <Lock className="mx-auto h-10 w-10 text-[#00E5FF]" />
            <h1 className="font-display mt-3 text-3xl uppercase tracking-wider text-[#E2E8F0]">
              Sign In Required
            </h1>
            <p className="mt-2 text-xs text-[#94A3B8]">
              Role decryption requires an authenticated team session from the live server.
            </p>
            <div className="mt-5 flex justify-center">
              <Link to="/login">
                <TacticalButton variant="primary" size="md">
                  Team Login
                </TacticalButton>
              </Link>
            </div>
          </HudPanel>
        </main>
      </div>
    );
  }

  if (roleInfo) {
    const isImp = roleInfo.role === 'impostor';
    const accentColor = isImp ? '#FF3B3B' : '#00E5FF';
    const scene = isImp ? 'impostor' : 'crewmate';
    const heading = isImp ? 'IMPOSTOR' : 'CREWMATE';
    const objectives = isImp
      ? [
          'Queue reversible sabotage patches for the 04:00, 09:00 and 14:00 drop windows.',
          'Fix organic bugs too so your cover and your total score stay strong.',
          roleInfo.ally
            ? `Your one ally is ${roleInfo.ally.name} (${roleInfo.ally.id}). Other Impostors remain unknown.`
            : 'Other Impostors in your zone are unknown to you.',
        ]
      : teamState?.mission?.brief?.length
        ? teamState.mission.brief
        : [
            'Diagnose and fix defects across the five Orbit Mart modules before 22:00.',
            'Review incoming diffs carefully for subtle sabotages.',
            'Study the 22:00 zone clue and vote out Impostors with evidence.',
          ];

    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant={isImp ? 'impostor' : 'crewmate'} scene={scene} scrim="none" />
        <div className="pointer-events-none fixed inset-x-0 top-0 z-[1] h-48 bg-gradient-to-b from-[#060A14]/88 to-transparent" />
        <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[1] h-72 bg-gradient-to-t from-[#060A14]/94 via-[#060A14]/55 to-transparent" />
        <Navbar />

        <main className="relative z-10 mx-auto flex w-full max-w-5xl flex-1 flex-col justify-between px-4 py-6 sm:px-6">
          <div className="text-center">
            <span className="font-heading inline-block rounded-full border border-white/20 bg-[#070B14]/80 px-4 py-1 text-[11px] font-bold uppercase tracking-[0.24em] text-[#E2E8F0]">
              {teamState?.team.id} ({teamState?.team.name}) · Zone {teamState?.team.zone ?? '—'}
            </span>
            <p className="font-heading mt-3 text-sm font-bold uppercase tracking-[0.3em] text-[#E2E8F0]">
              Your Role Is
            </p>
            <h1
              className="font-display game-title-stroke mt-1 text-5xl uppercase tracking-[0.14em] sm:text-7xl"
              style={{
                color: accentColor,
                textShadow: `0 0 36px ${accentColor}99, 0 8px 24px rgba(0,0,0,0.95)`,
              }}
            >
              {heading}
            </h1>
          </div>

          <div className="min-h-[140px] flex-1" />

          <div className="space-y-4">
            <HudPanel tone={isImp ? 'red' : 'cyan'} className="p-5 sm:p-6">
              <div className="grid grid-cols-1 items-center gap-5 md:grid-cols-12">
                <div className="md:col-span-8">
                  <div
                    className="font-heading mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-widest"
                    style={{ color: accentColor }}
                  >
                    {isImp ? <Bug className="h-4 w-4" /> : <ShieldCheck className="h-4 w-4" />}
                    <span>{heading} Objectives · Round {teamState?.event.round || 0}</span>
                  </div>
                  <ul className="space-y-1.5">
                    {objectives.map((g) => (
                      <li key={g} className="flex items-start gap-2 text-xs font-medium text-[#E2E8F0]">
                        {isImp ? (
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
                        ) : (
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" style={{ color: accentColor }} />
                        )}
                        <span>{g}</span>
                      </li>
                    ))}
                  </ul>

                  {isImp && roleInfo.ally && (
                    <div className="mt-3 flex items-center gap-3 rounded-xl border border-[#FF3B3B]/45 bg-[#2A0A10]/85 p-2.5">
                      <CrewmateSprite variant="red" pose="idle" className="h-12 w-10 shrink-0" />
                      <div>
                        <div className="text-[10px] font-bold uppercase tracking-widest text-[#FCA5A5]">
                          Private Ally Card
                        </div>
                        <div className="font-heading text-sm font-bold text-white">
                          {roleInfo.ally.name}{' '}
                          <span className="font-mono text-xs text-[#22D3EE]">{roleInfo.ally.id}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                <div className="flex flex-col gap-2 md:col-span-4">
                  {isImp && (
                    <TacticalButton
                      variant="primary"
                      size="md"
                      className="w-full"
                      onClick={() => navigate('/sabotage')}
                    >
                      <Bug className="h-4 w-4" />
                      Sabotage Console
                    </TacticalButton>
                  )}
                  <TacticalButton
                    variant={isImp ? 'ghost' : 'accent'}
                    size="md"
                    className="w-full"
                    onClick={() => {
                      void armEventFullscreen();
                      navigate('/gameplay');
                    }}
                  >
                    <Terminal className="h-4 w-4" />
                    Continue to Mission
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                  <button
                    type="button"
                    onClick={clearRole}
                    className="font-heading inline-flex items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-[#0B0F1A]/80 px-3 py-2 text-xs font-bold uppercase tracking-wider text-[#94A3B8] hover:border-[#22D3EE] hover:text-white"
                  >
                    <EyeOff className="h-3.5 w-3.5" />
                    Hide Now
                  </button>
                  <p className="text-center text-[10px] text-[#94A3B8]">
                    Auto-hides after 12s idle · Never saved locally
                  </p>
                </div>
              </div>
            </HudPanel>
          </div>
        </main>
      </div>
    );
  }

  const revealOpen = Boolean(teamState?.event.reveal_open);
  const ringCircumference = 2 * Math.PI * 86;

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center px-4 py-8 text-center">
        <LiveAlertsBanner />

        <span className="font-heading inline-block rounded-full border border-[#22D3EE]/40 bg-[#0B0F1A]/85 px-4 py-1 text-[11px] font-bold uppercase tracking-[0.24em] text-[#22D3EE]">
          Confidential Role Decryption
        </span>
        <h1 className="font-display game-title-stroke mt-2 text-4xl uppercase tracking-wider text-[#F8FAFC] sm:text-5xl">
          Hold to Reveal
        </h1>
        <p className="mt-1.5 max-w-md text-xs text-[#CBD5E1]">
          Check that no rival team can see your screen. Release cancels decryption; revealed roles
          stay strictly in memory and auto-hide after 12 seconds.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-[#FF4747]/70 bg-[#3B0E16]/90 px-4 py-2 text-xs font-semibold text-[#FFB3B3]"
          >
            {error}
          </div>
        )}

        <motion.button
          type="button"
          disabled={!revealOpen || busy}
          onPointerDown={startHold}
          onPointerUp={stopHold}
          onPointerLeave={stopHold}
          onPointerCancel={stopHold}
          onKeyDown={(e) => {
            if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) {
              e.preventDefault();
              startHold();
            }
          }}
          onKeyUp={(e) => {
            if (e.key === ' ' || e.key === 'Enter') stopHold();
          }}
          onContextMenu={(e) => e.preventDefault()}
          whileTap={revealOpen && !reduceMotion ? { scale: 0.97 } : undefined}
          className="relative mt-8 grid h-56 w-56 touch-none select-none place-items-center rounded-full border-2 border-[#FF3B3B]/70 bg-[#12060B]/95 text-white shadow-[0_0_40px_rgba(255,59,59,0.28)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          <svg className="absolute inset-0 -rotate-90" viewBox="0 0 200 200" aria-hidden="true">
            <circle cx="100" cy="100" r="86" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="7" />
            <circle
              cx="100"
              cy="100"
              r="86"
              fill="none"
              stroke="#FF4747"
              strokeWidth="7"
              strokeLinecap="round"
              strokeDasharray={ringCircumference}
              strokeDashoffset={ringCircumference * (1 - holdProgress)}
            />
          </svg>
          <span className="relative flex flex-col items-center gap-1">
            <Lock className="h-7 w-7 text-[#FF4747]" />
            <span className="font-display text-4xl tracking-wider">
              {busy ? '...' : revealOpen ? 'HOLD' : 'LOCKED'}
            </span>
            <span className="font-heading text-[10px] font-bold uppercase tracking-[0.2em] text-[#CBD5E1]">
              {revealOpen ? (holdProgress > 0 ? 'Keep Holding' : 'to decrypt') : 'Waiting for MC'}
            </span>
          </span>
        </motion.button>

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/lobby">
            <TacticalButton variant="ghost" size="sm">
              Back to Lobby
            </TacticalButton>
          </Link>
          <Link to="/gameplay">
            <TacticalButton variant="accent" size="sm">
              Open Mission Workspace
            </TacticalButton>
          </Link>
        </div>
      </main>
    </div>
  );
};
