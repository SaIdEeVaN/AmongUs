import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import {
  Users,
  Layers,
  Code2,
  Clock,
  ShieldCheck,
  Bug,
  Trophy,
  Vote,
  Search,
  Lock,
  ChevronRight,
  Terminal,
  MapPin,
  Play,
  UserPlus,
  Cpu,
} from 'lucide-react';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { INTRO_SEEN_KEY, IntroOverlay, type IntroPhase } from '@/components/game/IntroOverlay';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { SectionHeader } from '@/components/ui/SectionHeader';
import { StatusBadge } from '@/components/ui/StatusBadge';
import {
  EVENT_HIGHLIGHTS,
  FIVE_ROUNDS,
  EVENT_SCHEDULE,
  PRIZE_POOL,
  EVENT_RULES,
} from '@/data/eventData';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';

const STAT_ICONS = [Users, Layers, Code2, Clock];

const HOW_TO_PLAY_STEPS = [
  {
    step: '01',
    title: 'Join a Zone Squad',
    desc: 'Register your 2-person team and enter one of 5 isolated zones (10–12 teams per zone).',
    icon: UserPlus,
    tone: 'cyan' as const,
  },
  {
    step: '02',
    title: 'Receive Secret Role',
    desc: 'Assigned privately as Crewmate (~8 teams) or Impostor (~4 teams) before Round 1.',
    icon: ShieldCheck,
    tone: 'red' as const,
  },
  {
    step: '03',
    title: 'Debug or Sabotage',
    desc: '22 minutes to fix bugs in the shared codebase—or submit moderator-approved sabotage.',
    icon: Cpu,
    tone: 'cyan' as const,
  },
  {
    step: '04',
    title: 'Analyze Clues & Vote',
    desc: '3 minutes of log-backed clue reveals followed by a 5-minute vote: the leader needs one third of the valid votes.',
    icon: Vote,
    tone: 'red' as const,
  },
];

const HERO_PARTICLES = [
  { left: '34%', top: '24%', color: '#00E5FF', delay: 0, dur: 5.5 },
  { left: '46%', top: '18%', color: '#E2E8F0', delay: 0.8, dur: 6.2 },
  { left: '61%', top: '26%', color: '#00E5FF', delay: 1.5, dur: 5.8 },
  { left: '38%', top: '62%', color: '#FF3B3B', delay: 0.4, dur: 6.5 },
  { left: '64%', top: '58%', color: '#00E5FF', delay: 1.1, dur: 5.2 },
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { teams, setDemoPersona } = useGame();
  const { registerHeroVideo } = useSound();
  const prefersReducedMotion = useReducedMotion();
  const [videoError, setVideoError] = useState(false);
  const heroVideoRef = useRef<HTMLVideoElement | null>(null);
  const [introPhase, setIntroPhase] = useState<IntroPhase>(() => {
    if (typeof window === 'undefined') return 'done';
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return 'done';
    try {
      return window.sessionStorage.getItem(INTRO_SEEN_KEY) === '1' ? 'done' : 'playing';
    } catch {
      return 'done';
    }
  });
  const introHidingUi = introPhase === 'playing';
  const showHeroVideo = !prefersReducedMotion && !videoError;
  const zoneATeams = teams.filter((t) => t.zone === 'A').slice(0, 4);

  // Preload homepage background artwork while intro plays so zero loading gap occurs on reveal
  useEffect(() => {
    if (introPhase !== 'playing') return;
    const img = new Image();
    img.src = '/assets/backgrounds/hero-background.webp';
  }, [introPhase]);

  // Register singleton homepage hero video with SoundContext once intro enters reveal/done;
  // during 'playing', keep <video preload="auto"> paused & muted silently underneath to buffer cleanly.
  useEffect(() => {
    const el = showHeroVideo ? heroVideoRef.current : null;
    if (introHidingUi) {
      if (el) {
        el.muted = true;
        el.pause();
      }
      registerHeroVideo(null);
      return undefined;
    }
    registerHeroVideo(el);
    return () => {
      if (el) {
        el.muted = true;
        el.pause();
      }
      registerHeroVideo(null);
    };
  }, [showHeroVideo, introHidingUi, registerHeroVideo]);

  const launchDemoJourney = (persona: 'crewmate' | 'impostor') => {
    setDemoPersona(persona);
    navigate(persona === 'crewmate' ? '/role-reveal/crewmate' : '/role-reveal/impostor');
  };

  return (
    <div id="home" className="relative flex min-h-screen flex-col overflow-x-hidden bg-[#0B0F1A]">
      {/* Opening cinematic intro — plays once per browser session, hides UI, crossfades on final flash */}
      {introPhase !== 'done' && (
        <IntroOverlay phase={introPhase} onPhaseChange={setIntroPhase} />
      )}

      {/* Hide navbar smoothly during intro without altering Navbar component/layout */}
      <div
        aria-hidden={introHidingUi || undefined}
        className={`transition-opacity duration-500 ease-out ${
          introHidingUi ? 'pointer-events-none opacity-0' : 'opacity-100'
        }`}
      >
        <Navbar />
      </div>

      <main className="flex-1">
        {/* ==================== 01. FULL-SCREEN CINEMATIC HERO ==================== */}
        <section className="relative w-full overflow-hidden bg-[#0B0F1A]">
          {/* Shared Hero Background (single video download across all viewports; static WebP fallback for reduced motion or playback error) */}
          <div className="relative aspect-[16/9] w-full overflow-hidden sm:absolute sm:inset-0 sm:aspect-auto sm:h-full">
            {showHeroVideo ? (
              <video
                ref={heroVideoRef}
                src="/assets/videos/hero-background.mp4"
                poster="/assets/backgrounds/hero-background.webp"
                autoPlay={!introHidingUi}
                loop
                muted
                playsInline
                preload="auto"
                aria-hidden="true"
                tabIndex={-1}
                onError={() => setVideoError(true)}
                className="pointer-events-none h-full w-full select-none object-cover object-center"
              />
            ) : (
              <motion.img
                src="/assets/backgrounds/hero-background.webp"
                alt="Among Us spaceship airlock bridge with Red Impostor and Cyan Crewmate"
                loading="eager"
                decoding="async"
                initial={{ scale: 1.04, opacity: 0.82 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 1.0, ease: 'easeOut' }}
                className="pointer-events-none h-full w-full select-none object-cover object-center"
              />
            )}
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#0B0F1A] to-transparent sm:hidden" />
          </div>

          {/* Tablet & Desktop (sm+): Full-screen cinematic hero stage */}
          <div className="relative flex flex-col items-center justify-center px-4 pb-12 pt-4 sm:min-h-[calc(100vh-64px)] sm:px-6 sm:py-16 lg:px-8">

            {/* Subtle edge lighting pulse matching red-left / cyan-right environment */}
            <motion.div
              animate={{ opacity: [0.16, 0.28, 0.16] }}
              transition={{ duration: 4.5, repeat: Infinity, ease: 'easeInOut' }}
              className="pointer-events-none absolute -left-24 top-1/4 hidden h-80 w-80 rounded-full bg-[#FF3B3B] blur-[120px] sm:block"
            />
            <motion.div
              animate={{ opacity: [0.16, 0.28, 0.16] }}
              transition={{ duration: 4.8, repeat: Infinity, ease: 'easeInOut', delay: 1.2 }}
              className="pointer-events-none absolute -right-24 top-1/4 hidden h-80 w-80 rounded-full bg-[#00E5FF] blur-[120px] sm:block"
            />

            {/* Soft feathered central readability halo — keeps Red, Cyan, and space crisp & bright */}
            <div
              className="pointer-events-none absolute inset-0 hidden sm:block"
              style={{
                background:
                  'radial-gradient(ellipse 42% 46% at 50% 47%, rgba(7, 11, 20, 0.58) 0%, rgba(7, 11, 20, 0.26) 58%, rgba(7, 11, 20, 0) 100%)',
              }}
            />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 hidden h-28 bg-gradient-to-t from-[#0B0F1A] via-[#0B0F1A]/65 to-transparent sm:block" />

            {/* Subtle ambient particles */}
            {HERO_PARTICLES.map((p, idx) => (
              <motion.span
                key={idx}
                className="pointer-events-none absolute hidden h-1 w-1 rounded-full sm:block"
                style={{
                  left: p.left,
                  top: p.top,
                  backgroundColor: p.color,
                  boxShadow: `0 0 8px ${p.color}`,
                }}
                animate={{ y: [0, -14, 0], opacity: [0.25, 0.9, 0.25] }}
                transition={{ duration: p.dur, delay: p.delay, repeat: Infinity, ease: 'easeInOut' }}
              />
            ))}

            {/* Central Empty Space Content (kept compact horizontally so Red & Cyan stay clear) */}
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={introHidingUi ? { opacity: 0, y: 16 } : { opacity: 1, y: 0 }}
              transition={{ duration: 0.65, delay: introPhase === 'revealing' ? 0.32 : 0.15, ease: 'easeOut' }}
              aria-hidden={introHidingUi || undefined}
              className={`relative z-10 mx-auto -mt-4 max-w-md text-center sm:-mt-10 sm:max-w-lg lg:max-w-xl ${
                introHidingUi ? 'pointer-events-none' : ''
              }`}
            >
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.55, delay: 0.2 }}
                className="mb-3 inline-flex items-center gap-2 rounded-full border border-[#E2E8F0]/20 bg-[#0B0F1A]/70 px-4 py-1 text-[11px] font-semibold uppercase tracking-[0.28em] text-[#E2E8F0] backdrop-blur-xs"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-[#FF3B3B] shadow-[0_0_8px_#FF3B3B]" />
                Technical Event
              </motion.div>

              <motion.h1
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.65, delay: 0.25 }}
                className="font-display game-title-stroke text-5xl uppercase tracking-wider text-[#F8FAFC] sm:text-6xl lg:text-7xl xl:text-8xl"
                style={{
                  textShadow:
                    '0 6px 24px rgba(0, 0, 0, 0.92), 0 0 36px rgba(11, 15, 26, 0.85)',
                }}
              >
                AMONG <span className="text-[#FF3B3B]">US</span>
              </motion.h1>

              <motion.p
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.6, delay: 0.35 }}
                className="font-heading mt-3 flex items-center justify-center gap-2 text-xs font-semibold tracking-[0.14em] text-[#F8FAFC] sm:text-sm lg:text-base"
                style={{ textShadow: '0 2px 14px rgba(0, 0, 0, 0.95)' }}
              >
                <span className="text-[#FF3B3B]">///</span>
                <span>Code. Confuse. Detect. Dominate.</span>
                <span className="text-[#00E5FF]">///</span>
              </motion.p>

              {/* Contact-Sheet Primary Buttons */}
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.45 }}
                className="mt-7 flex flex-wrap items-center justify-center gap-3.5"
              >
                <Link to="/register">
                  <TacticalButton variant="primary" size="lg">
                    Join Game
                    <ChevronRight className="h-4 w-4" />
                  </TacticalButton>
                </Link>
                <Link to="/login" state={{ mode: 'admin' }}>
                  <TacticalButton variant="accent" size="lg">
                    Admin Access
                  </TacticalButton>
                </Link>
              </motion.div>

              {/* Compact Demo Switch Links */}
              {DEMO_MODE && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.6, delay: 0.55 }}
                  className="mt-5 flex flex-wrap items-center justify-center gap-2 text-xs"
                >
                  <button
                    type="button"
                    onClick={() => launchDemoJourney('crewmate')}
                    className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-[#00E5FF]/50 bg-[#0B0F1A]/75 px-3 py-1 font-semibold text-[#00E5FF] backdrop-blur-xs transition hover:bg-[#00E5FF]/20"
                  >
                    <Play className="h-3 w-3" />
                    Demo: Crewmate
                  </button>
                  <button
                    type="button"
                    onClick={() => launchDemoJourney('impostor')}
                    className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-[#FF3B3B]/55 bg-[#0B0F1A]/75 px-3 py-1 font-semibold text-[#FF6B6B] backdrop-blur-xs transition hover:bg-[#FF3B3B]/20"
                  >
                    <Bug className="h-3 w-3" />
                    Demo: Impostor
                  </button>
                </motion.div>
              )}
            </motion.div>
          </div>
        </section>

        {/* ==================== 02. HOW TO PLAY + STATS ==================== */}
        <section id="event" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <SectionHeader
            code="01"
            title="How to Play & Mission Scale"
            subtitle="Five isolated game zones running synchronized 30-minute rounds, feeding into one unified championship leaderboard."
            accent="cyan"
          />

          <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {HOW_TO_PLAY_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <HudPanel key={item.step} tone={item.tone} className="p-5">
                  <div className="flex items-center justify-between">
                    <span
                      className={`font-heading text-xs font-bold tracking-widest ${
                        item.tone === 'red' ? 'text-[#FF3B3B]' : 'text-[#00E5FF]'
                      }`}
                    >
                      STEP {item.step}
                    </span>
                    <Icon
                      className={`h-5 w-5 ${
                        item.tone === 'red' ? 'text-[#FF3B3B]' : 'text-[#00E5FF]'
                      }`}
                    />
                  </div>
                  <h3 className="font-heading mt-3 text-base font-bold uppercase text-[#E2E8F0]">
                    {item.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#94A3B8]">{item.desc}</p>
                </HudPanel>
              );
            })}
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {EVENT_HIGHLIGHTS.map((stat, idx) => {
              const Icon = STAT_ICONS[idx % STAT_ICONS.length];
              return (
                <HudPanel
                  key={stat.label}
                  tone={stat.tone === 'red' ? 'red' : 'cyan'}
                  className="p-5"
                >
                  <div className="flex items-start justify-between">
                    <span className="text-xs font-semibold uppercase tracking-widest text-[#94A3B8]">
                      {stat.label}
                    </span>
                    <Icon
                      className={`h-5 w-5 ${
                        stat.tone === 'red' ? 'text-[#FF3B3B]' : 'text-[#00E5FF]'
                      }`}
                    />
                  </div>
                  <div className="font-heading mt-3 text-3xl font-extrabold text-[#E2E8F0]">
                    {stat.value}
                  </div>
                  <p className="mt-1 text-xs text-[#94A3B8]">{stat.detail}</p>
                </HudPanel>
              );
            })}
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <HudPanel tone="cyan" className="p-6 sm:p-7">
              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-[#00E5FF]/40 bg-[#00E5FF]/10 text-[#00E5FF]">
                    <ShieldCheck className="h-6 w-6" />
                  </div>
                  <div>
                    <span className="text-[11px] font-semibold uppercase tracking-widest text-[#00E5FF]">
                      Role Assignment · ~8 Teams / Zone
                    </span>
                    <h3 className="font-heading text-xl font-bold text-[#E2E8F0]">CREWMATES</h3>
                  </div>
                </div>
                {DEMO_MODE && (
                  <Link to="/role-reveal/crewmate">
                    <StatusBadge label="Preview Reveal" tone="cyan" />
                  </Link>
                )}
              </div>
              <p className="mt-4 text-sm leading-relaxed text-[#94A3B8]">
                Work as a two-person squad to diagnose syntax, logic, and integration defects in the
                shared codebase. Compare test outputs, track suspicious commits, and vote out
                Impostors using evidence-based clues.
              </p>
            </HudPanel>

            <HudPanel tone="red" className="p-6 sm:p-7">
              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-[#FF3B3B]/45 bg-[#FF3B3B]/15 text-[#FF3B3B]">
                    <Bug className="h-6 w-6" />
                  </div>
                  <div>
                    <span className="text-[11px] font-semibold uppercase tracking-widest text-[#FF3B3B]">
                      Role Assignment · ~4 Teams / Zone
                    </span>
                    <h3 className="font-heading text-xl font-bold text-[#E2E8F0]">IMPOSTORS</h3>
                  </div>
                </div>
                {DEMO_MODE && (
                  <Link to="/role-reveal/impostor">
                    <StatusBadge label="Preview Reveal" tone="danger" />
                  </Link>
                )}
              </div>
              <p className="mt-4 text-sm leading-relaxed text-[#94A3B8]">
                Submit controlled, reversible sabotage requests to your zone moderator—such as logic
                flips or boundary errors—without getting caught. Blend into debugging discussions
                and survive all five zone votes.
              </p>
            </HudPanel>
          </div>
        </section>

        {/* ==================== 03. FIVE-ROUND GAME FLOW & TIMELINE ==================== */}
        <section id="timeline" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <SectionHeader
            code="02"
            title="Five-Round Game Flow"
            subtitle="Each 30-minute round follows a strict 22m Coding + Sabotage, 3m Clue Reveal, and 5m Zone Voting cadence."
            accent="red"
          />

          <div className="grid gap-4 md:grid-cols-5">
            {FIVE_ROUNDS.map((item) => (
              <HudPanel key={item.round} tone="default" className="flex flex-col justify-between p-5">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-heading text-xs font-bold uppercase tracking-widest text-[#FF3B3B]">
                      Round 0{item.round}
                    </span>
                    <span className="text-[11px] font-medium text-[#00E5FF]">{item.duration}</span>
                  </div>
                  <h3 className="font-heading mt-2.5 text-base font-bold uppercase text-[#E2E8F0]">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-xs leading-relaxed text-[#94A3B8]">{item.summary}</p>
                </div>
                <div className="mt-4 border-t border-[#243047] pt-3 text-[11px] font-medium text-[#64748B]">
                  {item.phaseBreakdown}
                </div>
              </HudPanel>
            ))}
          </div>

          <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
            <HudPanel tone="default" className="p-6 lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <h3 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                  Event Schedule (3h 10m)
                </h3>
                <StatusBadge label="Synchronized" tone="cyan" />
              </div>
              <div className="divide-y divide-[#243047]/70">
                {EVENT_SCHEDULE.map((row) => (
                  <div
                    key={row.activity}
                    className={`flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm ${
                      row.isBreak ? 'text-[#00E5FF]' : 'text-[#E2E8F0]'
                    }`}
                  >
                    <span className="font-medium">{row.activity}</span>
                    <div className="flex items-center gap-4 text-xs text-[#94A3B8]">
                      <span>{row.duration}</span>
                      <span className="font-mono text-[#00E5FF]">{row.relativeTime}</span>
                    </div>
                  </div>
                ))}
              </div>
            </HudPanel>

            <HudPanel tone="cyan" className="flex flex-col justify-between p-6 lg:col-span-5">
              <div>
                <div className="flex items-center justify-between border-b border-[#243047] pb-3">
                  <div>
                    <span className="text-[11px] font-semibold uppercase tracking-widest text-[#00E5FF]">
                      Live Lobby Preview
                    </span>
                    <h3 className="font-heading text-lg font-bold uppercase text-[#E2E8F0]">
                      Zone A · Teams: {teams.filter((t) => t.zone === 'A').length} / 12
                    </h3>
                  </div>
                  <div className="text-right">
                    <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">
                      Starts In
                    </div>
                    <div className="font-heading text-lg font-bold text-[#FF3B3B]">05:00</div>
                  </div>
                </div>

                <div className="mt-4 space-y-2.5">
                  {zoneATeams.map((team) => (
                    <div
                      key={team.id}
                      className="flex items-center justify-between rounded-lg border border-[#243047] bg-[#0B0F1A]/80 px-3.5 py-2.5 text-sm"
                    >
                      <div className="flex items-center gap-3">
                        <span className="font-heading text-xs font-bold text-[#00E5FF]">
                          {team.id}
                        </span>
                        <span className="font-medium text-[#E2E8F0]">{team.name}</span>
                      </div>
                      <StatusBadge
                        label={team.ready ? 'Ready' : 'Waiting'}
                        tone={team.ready ? 'ready' : 'waiting'}
                      />
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-5 flex items-center justify-between gap-3 border-t border-[#243047] pt-4">
                <Link to="/lobby" className="w-full">
                  <TacticalButton variant="accent" size="sm" className="w-full">
                    Open Game Lobby
                  </TacticalButton>
                </Link>
                <Link to="/gameplay" className="w-full">
                  <TacticalButton variant="ghost" size="sm" className="w-full">
                    Open Coding IDE
                  </TacticalButton>
                </Link>
              </div>
            </HudPanel>
          </div>
        </section>

        {/* ==================== 04. PRIZE POOL & RULES ==================== */}
        <section id="rules" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <SectionHeader
            code="03"
            title="Prize Pool & Fair-Play Protocol"
            subtitle="₹10,000 total prize pool with dynamic Crewmate/Impostor allocation and strict sandboxed rules."
            accent="cyan"
          />

          <div className="grid gap-4 md:grid-cols-3">
            {PRIZE_POOL.map((tier, idx) => (
              <HudPanel
                key={tier.place}
                tone={idx === 0 ? 'red' : 'default'}
                className="p-6"
              >
                <div className="flex items-center justify-between">
                  <span className="font-heading text-xs font-bold uppercase tracking-widest text-[#94A3B8]">
                    {tier.place}
                  </span>
                  <Trophy
                    className={`h-5 w-5 ${idx === 0 ? 'text-[#FACC15]' : 'text-[#00E5FF]'}`}
                  />
                </div>
                <div className="font-heading mt-3 text-3xl font-black text-[#E2E8F0]">
                  {tier.amount}
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#94A3B8]">{tier.condition}</p>
              </HudPanel>
            ))}
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {EVENT_RULES.map((rule) => {
              const Icon =
                rule.category === 'voting'
                  ? Vote
                  : rule.category === 'sabotage'
                    ? Lock
                    : Search;
              const isSabotage = rule.category === 'sabotage';
              return (
                <HudPanel key={rule.title} tone="default" className="p-5">
                  <div className="flex items-center gap-2.5">
                    <Icon
                      className={`h-4 w-4 ${isSabotage ? 'text-[#FF3B3B]' : 'text-[#00E5FF]'}`}
                    />
                    <h3 className="font-heading text-sm font-bold uppercase text-[#E2E8F0]">
                      {rule.title}
                    </h3>
                  </div>
                  <p className="mt-2.5 text-xs leading-relaxed text-[#94A3B8]">
                    {rule.description}
                  </p>
                </HudPanel>
              );
            })}
          </div>
        </section>

        {/* ==================== 05. CONTACT & ACCESS ==================== */}
        <section id="contact" className="mx-auto max-w-7xl px-4 pb-20 pt-8 sm:px-6 lg:px-8">
          <HudPanel tone="red" className="p-6 sm:p-10">
            <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.22em] text-[#FF3B3B]">
                  <Terminal className="h-4 w-4" />
                  <span>Mission Control · Ready for Launch</span>
                </div>
                <h2 className="font-heading text-2xl font-extrabold uppercase text-[#E2E8F0] sm:text-3xl">
                  Ready to Enter Your Zone?
                </h2>
                <p className="mt-2 max-w-2xl text-sm text-[#94A3B8]">
                  Register your two-person team, check your zone allocation, or access the
                  organizer control deck. Five moderators, isolated snapshots, and live clue
                  telemetry await.
                </p>

                <div className="mt-5 flex flex-wrap gap-5 text-xs text-[#94A3B8]">
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-4 w-4 text-[#00E5FF]" />
                    5 Isolated Zone Labs · 50–60 Team Workstations
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap gap-3 lg:col-span-4 lg:justify-end">
                <Link to="/register">
                  <TacticalButton variant="primary" size="md">
                    Register Team
                  </TacticalButton>
                </Link>
                <Link to="/admin">
                  <TacticalButton variant="accent" size="md">
                    Admin Console
                  </TacticalButton>
                </Link>
              </div>
            </div>
          </HudPanel>
        </section>
      </main>

      <Footer />
    </div>
  );
};
