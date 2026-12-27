import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { ShieldCheck, CheckCircle2, ArrowRight, Terminal, Lock, Eye, Bug, AlertTriangle } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { DetectiveTerminal } from '@/components/game/DetectiveTerminal';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

interface RoleRevealResponse {
  role: 'crewmate' | 'impostor' | 'detective';
  ally?: { id: string; name: string } | null;
}

function objectivesFor(info: RoleRevealResponse, brief: string[]): string[] {
  if (info.role === 'impostor') {
    return [
      'Queue reversible sabotage patches for drop windows (04:00, 09:00, 14:00).',
      'Blend in by fixing real organic bugs so your cover and fix score both hold up.',
      info.ally
        ? `Private Ally: ${info.ally.name} (${info.ally.id}). You do not know the third Impostor.`
        : 'You operate without a disclosed ally this round.',
    ];
  }
  if (info.role === 'detective') {
    return [
      'Once per round, privately ask the server if a sabotage dropped in a specific module.',
      'The verdict is strictly private — share it carefully or strategically bluff.',
      ...(brief.length ? [brief[0]] : []),
    ];
  }
  return brief.length
    ? brief
    : [
        'Inspect Orbit Mart and fix defects before the 22:00 hard stop.',
        'Read every incoming sabotage diff at drop windows before trusting a module.',
        'Combine verified clues and whispers, then vote out Impostors (>= 1/3 floor).',
      ];
}

export const RoleRevealPage: React.FC = () => {
  const navigate = useNavigate();
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();
  const reduceMotion = useReducedMotion();

  // Strictly memory-only state (never written to localStorage or sessionStorage)
  const [phase, setPhase] = useState<'gate' | 'decrypting' | 'splash'>('gate');
  const [info, setInfo] = useState<RoleRevealResponse | null>(null);
  const [holdProgress, setHoldProgress] = useState(0);

  const holdStartRef = useRef(0);
  const holdFrameRef = useRef(0);
  const holdDoneRef = useRef(false);
  const lastActivityRef = useRef(Date.now());

  const showToast = (msg: string, tone: 'ok' | 'err' = 'ok', title?: string) => {
    pushToast(title || (tone === 'err' ? 'HOLD ON' : 'DONE'), msg, tone === 'err' ? 'danger' : 'success');
  };

  const revealOpen = Boolean(state?.event?.reveal_open);

  const triggerReveal = async () => {
    setPhase('decrypting');
    playSfx('hush');
    try {
      const r = await api<RoleRevealResponse>('/api/role/reveal', { method: 'POST' });
      lastActivityRef.current = Date.now();
      setInfo(r);
    } catch (err: any) {
      setPhase('gate');
      showToast(err?.message || 'Role reveal is not unlocked yet.', 'err');
    }
  };

  // Hold gesture handlers (700ms hold prevents shoulder-surfing accidental reveal)
  const cancelHold = () => {
    cancelAnimationFrame(holdFrameRef.current);
    setHoldProgress(0);
  };

  const startHold = () => {
    if (!revealOpen || phase !== 'gate') return;
    holdDoneRef.current = false;
    holdStartRef.current = performance.now();
    const tick = () => {
      const p = (performance.now() - holdStartRef.current) / 700;
      if (p >= 1) {
        setHoldProgress(1);
        if (!holdDoneRef.current) {
          holdDoneRef.current = true;
          void triggerReveal();
        }
        return;
      }
      setHoldProgress(p);
      holdFrameRef.current = requestAnimationFrame(tick);
    };
    holdFrameRef.current = requestAnimationFrame(tick);
  };

  useEffect(() => () => cancelAnimationFrame(holdFrameRef.current), []);

  // Transition cleanly from "Shhh..." curtain to splash once response resolves
  useEffect(() => {
    if (phase !== 'decrypting' || !info) return;
    const delay = reduceMotion ? 100 : 1900;
    const id = window.setTimeout(() => {
      setPhase('splash');
      playSfx(info.role === 'impostor' ? 'roleImpostor' : 'roleCrewmate');
    }, delay);
    return () => window.clearTimeout(id);
  }, [phase, info, reduceMotion]);

  // Mandatory 12-second idle auto-hide so shoulder surfers cannot catch the screen
  useEffect(() => {
    if (phase !== 'splash') return;
    const bump = () => {
      lastActivityRef.current = Date.now();
    };
    window.addEventListener('pointerdown', bump);
    window.addEventListener('keydown', bump);
    window.addEventListener('scroll', bump, true);
    const id = window.setInterval(() => {
      if (Date.now() - lastActivityRef.current > 12000) {
        setInfo(null);
        setPhase('gate');
      }
    }, 500);
    return () => {
      window.removeEventListener('pointerdown', bump);
      window.removeEventListener('keydown', bump);
      window.removeEventListener('scroll', bump, true);
      window.clearInterval(id);
    };
  }, [phase]);

  if (!state) {
    return (
      <div className="relative flex min-h-screen flex-col bg-[#0B0F1A]">
        <Navbar />
        <main className="grid flex-1 place-items-center p-6 text-sm text-[#94A3B8]">
          Loading secret role channel…
        </main>
      </div>
    );
  }

  if (phase === 'decrypting') {
    return (
      <div
        role="status"
        onClick={() => {
          if (info) {
            setPhase('splash');
            playSfx(info.role === 'impostor' ? 'roleImpostor' : 'roleCrewmate');
          }
        }}
        className="fixed inset-0 z-50 flex cursor-pointer flex-col items-center justify-center bg-[#04070E]"
      >
        <div className="text-center">
          <div className="font-display text-6xl tracking-widest text-[#E2E8F0] sm:text-8xl">Shhh...</div>
          <p className="font-heading mt-3 text-xs uppercase tracking-[0.28em] text-[#00E5FF]">
            Decrypting Squad Role · Click to Continue
          </p>
        </div>
      </div>
    );
  }

  if (phase === 'splash' && info) {
    const isImp = info.role === 'impostor';
    const isDet = info.role === 'detective';
    const scene = isImp ? 'impostor' : 'crewmate';
    const roleLabel = isImp ? 'IMPOSTOR' : isDet ? 'DETECTIVE' : 'CREWMATE';
    const titleColor = isImp ? 'text-[#FF3B3B]' : isDet ? 'text-violet-300' : 'text-[#00E5FF]';
    const goals = objectivesFor(info, state.mission?.brief || []);

    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant={isImp ? 'impostor' : 'crewmate'} scene={scene} scrim="none" />
        <div className="pointer-events-none fixed inset-x-0 top-0 z-[1] h-52 bg-gradient-to-b from-[#060A14]/85 via-[#060A14]/35 to-transparent" />
        <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[1] h-64 bg-gradient-to-t from-[#060A14]/92 via-[#060A14]/45 to-transparent" />

        <Navbar />
        <LiveAlertsBanner state={state} rt={rt} />

        <main className="relative z-10 mx-auto flex w-full max-w-6xl flex-1 flex-col justify-between gap-6 px-4 py-6 sm:px-6 sm:py-8">
          <motion.div initial={{ opacity: 0, y: -18 }} animate={{ opacity: 1, y: 0 }} className="text-center">
            <span className="font-heading inline-block rounded-full border border-[#00E5FF]/55 bg-[#070B14]/80 px-4 py-1 text-[11px] font-bold uppercase tracking-[0.26em] text-[#E2E8F0]">
              Screen {isImp ? '06' : '05'} · Role Assignment · {state.team.id} ({state.team.name})
            </span>

            <h2 className="font-heading mt-3 text-lg font-bold uppercase tracking-[0.24em] text-[#E2E8F0] sm:text-2xl">
              Your Role Is
            </h2>

            <motion.h1
              initial={{ opacity: 0, scale: 0.85 }}
              animate={{ opacity: 1, scale: 1 }}
              className={`font-display game-title-stroke mt-1 text-5xl uppercase tracking-[0.14em] sm:text-7xl ${titleColor}`}
            >
              {roleLabel}
            </motion.h1>
          </motion.div>

          <div className="min-h-[160px] flex-1 sm:min-h-[240px]" />

          <div className="mx-auto flex w-full max-w-4xl flex-col gap-5">
            <HudPanel tone={isImp ? 'red' : 'cyan'} className="p-5 sm:p-6">
              <div className="grid items-center gap-5 md:grid-cols-12">
                <div className="md:col-span-7">
                  <div className="mb-2 flex flex-wrap items-center gap-2.5">
                    <span
                      className={`font-heading flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest ${titleColor}`}
                    >
                      {isImp ? <Bug className="h-4 w-4" /> : <ShieldCheck className="h-4 w-4" />}
                      {roleLabel} Objectives {state.event.round ? `· Round ${state.event.round}` : ''}
                    </span>
                    <span className="rounded bg-[#0B0F1A] px-2 py-0.5 font-mono text-[11px] text-[#94A3B8]">
                      Zone {state.team.zone ?? '—'}
                    </span>
                  </div>

                  <ul className="space-y-1.5">
                    {goals.map((obj) => (
                      <li key={obj} className="flex items-start gap-2 text-xs font-medium text-[#E2E8F0]">
                        {isImp ? (
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#FF3B3B]" />
                        ) : (
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#00E5FF]" />
                        )}
                        <span>{obj}</span>
                      </li>
                    ))}
                  </ul>

                  {isImp && info.ally && (
                    <div className="mt-3 flex items-center gap-3 rounded-xl border border-[#FF3B3B]/45 bg-[#2A0A10]/80 p-2.5">
                      <CrewmateSprite
                        variant={teamSuitColor(info.ally.id)}
                        pose="idle"
                        className="h-12 w-10 shrink-0"
                      />
                      <div>
                        <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">
                          Assigned Impostor Ally
                        </div>
                        <div className="font-heading text-sm font-bold text-white">
                          {info.ally.name}{' '}
                          <span className="font-mono text-xs text-[#00E5FF]">({info.ally.id})</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                <div className="flex flex-col gap-2 md:col-span-5">
                  {isImp && (
                    <TacticalButton variant="primary" size="lg" className="w-full" onClick={() => navigate('/sabotage')}>
                      <Bug className="h-4 w-4" />
                      Open Sabotage Deck
                      <ArrowRight className="h-4 w-4" />
                    </TacticalButton>
                  )}
                  <TacticalButton
                    variant={isImp ? 'ghost' : 'accent'}
                    size="lg"
                    className="w-full"
                    onClick={() => navigate('/gameplay')}
                  >
                    <Terminal className="h-4 w-4" />
                    Continue to Mission
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    className="w-full"
                    onClick={() => {
                      setInfo(null);
                      setPhase('gate');
                    }}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Hide Now (Auto-hides in 12s)
                  </TacticalButton>
                </div>
              </div>
            </HudPanel>

            {isDet && <DetectiveTerminal toast={showToast} />}
          </div>
        </main>
      </div>
    );
  }

  // Neutral Hold-to-Reveal Gate
  const circumference = 2 * Math.PI * 92;
  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="lobby" scrim="medium" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center gap-6 px-4 py-10 text-center">
        <div>
          <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
            Screen 05 · Confidential Reveal · {state.team.id}
          </span>
          <h1 className="font-display game-title-stroke mt-2 text-5xl uppercase tracking-wider text-white sm:text-6xl">
            Secret Role
          </h1>
          <p className="mt-2 text-sm text-[#94A3B8]">
            Verify no neighboring teams can view your monitor before holding to decrypt.
          </p>
        </div>

        <button
          type="button"
          disabled={!revealOpen}
          onPointerDown={startHold}
          onPointerUp={cancelHold}
          onPointerLeave={cancelHold}
          onPointerCancel={cancelHold}
          onKeyDown={(e) => {
            if (e.key === ' ' || e.key === 'Enter') startHold();
          }}
          onKeyUp={(e) => {
            if (e.key === ' ' || e.key === 'Enter') cancelHold();
          }}
          onContextMenu={(e) => e.preventDefault()}
          className="relative grid h-64 w-64 touch-none select-none place-items-center rounded-full border-2 border-[#FF3B3B]/60 bg-[#12060B] text-white shadow-[0_0_40px_rgba(255,59,59,0.28)] transition active:scale-95 disabled:opacity-50"
        >
          <svg className="absolute inset-0 -rotate-90" viewBox="0 0 200 200" aria-hidden="true">
            <circle cx="100" cy="100" r="92" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6" />
            <circle
              cx="100"
              cy="100"
              r="92"
              fill="none"
              stroke="#FF3B3B"
              strokeWidth="6"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={circumference * (1 - holdProgress)}
            />
          </svg>
          <span className="relative flex flex-col items-center gap-1">
            <Lock className="h-7 w-7 text-[#FF3B3B]" />
            <span className="font-display text-5xl tracking-wider">{revealOpen ? 'HOLD' : 'LOCKED'}</span>
            <span className="font-heading text-xs font-bold uppercase tracking-[0.2em] text-[#94A3B8]">
              {!revealOpen ? 'Waiting for MC' : holdProgress > 0 ? 'Keep Holding…' : 'to Decrypt'}
            </span>
          </span>
        </button>

        <HudPanel tone="cyan" className="w-full p-5 text-left text-xs leading-relaxed text-[#94A3B8]">
          {!revealOpen && (
            <p className="mb-2 font-bold text-amber-300">
              Waiting for the MC to open role distribution from the command console.
            </p>
          )}
          <p>• Holds for 0.7 seconds to unlock and never persists roles to localStorage.</p>
          <p className="mt-1.5">• Every reveal is recorded to the moderator audit log and auto-hides after 12 seconds idle.</p>
        </HudPanel>
      </main>
    </div>
  );
};
