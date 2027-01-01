import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Home,
  Ticket,
  FileText,
  Calendar,
  Mail,
  Shield,
  Clock,
  Users,
  Volume2,
  VolumeX,
  Radio,
  Menu,
  X,
  type LucideIcon,
} from 'lucide-react';
import cp1TopRail from '@/assets/navbar/cp1-top-rail.webp';
import cp1BottomRail from '@/assets/navbar/cp1-bottom-rail.webp';
import cp1LeftCap from '@/assets/navbar/cp1-left-cap.webp';
import cp1RightCap from '@/assets/navbar/cp1-right-cap.webp';
import cp1RedCrewmate from '@/assets/navbar/cp1-red-crewmate.webp';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { formatMmSs } from '@/services/liveClient';
import './commandPanel.css';

interface SectionItem {
  id: 'home' | 'event' | 'rules' | 'timeline' | 'contact';
  label: string;
  href: string;
  icon: LucideIcon;
}

const SECTION_LINKS: SectionItem[] = [
  { id: 'home', label: 'Home', href: '#home', icon: Home },
  { id: 'event', label: 'Event', href: '#event', icon: Ticket },
  { id: 'rules', label: 'Rules', href: '#rules', icon: FileText },
  { id: 'timeline', label: 'Timeline', href: '#timeline', icon: Calendar },
  { id: 'contact', label: 'Contact', href: '#contact', icon: Mail },
];

const GAME_ROUTES = [
  { to: '/lobby', label: 'Lobby' },
  { to: '/gameplay', label: 'Gameplay' },
  { to: '/clue-reveal', label: 'Clues' },
  { to: '/voting', label: 'Voting' },
  { to: '/leaderboard', label: 'Leaderboard' },
];

export const Navbar: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<SectionItem['id']>('home');
  const [spacerHeight, setSpacerHeight] = useState<number>(112);
  const headerRef = useRef<HTMLElement | null>(null);

  const location = useLocation();
  const navigate = useNavigate();
  const { isLiveTeam, teamSession, teamState, rt, staffSession } = useLiveGame();
  const { muted, volume, ambientEnabled, toggleMute, setVolume, toggleAmbient, playSfx } =
    useSound();

  const isLanding = location.pathname === '/';
  const isStaff = Boolean(staffSession?.token);
  const portalTarget =
    staffSession?.role === 'moderator'
      ? '/mod'
      : isStaff
        ? '/admin'
        : '/login';
  const badgeTeamId = isLiveTeam && teamSession ? teamSession.team.id : null;
  const badgeRound = isLiveTeam && teamState ? teamState.event.round || 0 : null;
  const badgeClock =
    isLiveTeam && teamState
      ? teamState.event.status === 'running'
        ? formatMmSs(rt)
        : teamState.event.status.toUpperCase()
      : null;
  const isPortalRoute =
    location.pathname === '/login' ||
    location.pathname === '/register' ||
    location.pathname === '/admin';
  const effectiveVolumePct = muted ? 0 : Math.round(volume * 100);

  // Spacer only on non-landing pages so "/" spaceship background remains 100% visible around the floating frame
  useLayoutEffect(() => {
    if (isLanding) return;
    const el = headerRef.current;
    if (!el) return;
    const syncHeight = () => {
      const h = Math.ceil(el.getBoundingClientRect().height);
      if (h > 0) setSpacerHeight(h);
    };
    syncHeight();
    const raf = requestAnimationFrame(syncHeight);
    if (typeof ResizeObserver === 'undefined') return () => cancelAnimationFrame(raf);
    const observer = new ResizeObserver(syncHeight);
    observer.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
    };
  }, [isLanding, location.pathname]);

  // Track active landing section while scrolling
  useEffect(() => {
    if (!isLanding) return;
    const sectionIds: SectionItem['id'][] = ['home', 'event', 'timeline', 'rules', 'contact'];
    const handleScroll = () => {
      if (window.scrollY < 140) {
        setActiveSection('home');
        return;
      }
      const probeY = window.scrollY + 180;
      let current: SectionItem['id'] = 'home';
      for (const id of sectionIds) {
        const node = document.getElementById(id);
        if (node && node.offsetTop <= probeY) {
          current = id;
        }
      }
      setActiveSection(current);
    };

    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, [isLanding]);

  // Reset scroll cleanly when navigating to non-landing portal/game pages
  useEffect(() => {
    setMobileOpen(false);
    if (location.pathname !== '/') {
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
  }, [location.pathname]);

  const handleSectionClick = (item: SectionItem) => {
    playSfx('click');
    setMobileOpen(false);
    setActiveSection(item.id);

    const scrollTarget = () => {
      if (item.id === 'home') {
        window.scrollTo({ top: 0, behavior: 'smooth' });
        return;
      }
      document.querySelector(item.href)?.scrollIntoView({ behavior: 'smooth' });
    };

    if (!isLanding) {
      navigate('/');
      window.setTimeout(scrollTarget, 120);
      return;
    }
    scrollTarget();
  };

  return (
    <>
      <header
        ref={headerRef}
        className="cp1-header-wrap fixed inset-x-0 top-0 z-40 px-2 pt-1 sm:px-4 lg:px-6"
      >
        <div className="mx-auto max-w-[1380px]">
          {/* Concept 01 — Spaceship Command Panel (Real 3D Sliced Metal Chassis) */}
          <div className="cp1-frame">
            {/* Dark brushed inner recess strictly inside steel frame */}
            <div aria-hidden="true" className="cp1-inner-plate" />

            {/* Authentic Concept 01 Transparent Metallic Armor Slices */}
            <img
              src={cp1LeftCap}
              alt=""
              draggable={false}
              className="cp1-rail left-0 top-0 h-full w-[16px] object-fill"
            />
            <img
              src={cp1RightCap}
              alt=""
              draggable={false}
              className="cp1-rail right-0 top-0 h-full w-[16px] object-fill"
            />
            <img
              src={cp1TopRail}
              alt=""
              draggable={false}
              className="cp1-rail left-[15px] right-[15px] top-0 h-[17px] w-[calc(100%-30px)] object-fill sm:h-[18px]"
            />
            <img
              src={cp1BottomRail}
              alt=""
              draggable={false}
              className="cp1-rail bottom-0 left-[15px] right-[15px] h-[14px] w-[calc(100%-30px)] object-fill sm:h-[15px]"
            />

            {/* Subtle Red / Cyan Glitch Light Glints Matched to Concept 01 LED Positions */}
            <span aria-hidden="true" className="cp1-led-glint-red cp1-glitch-a left-[5%] top-[1px] hidden w-16 lg:block" />
            <span aria-hidden="true" className="cp1-led-glint-red cp1-glitch-b left-[21%] top-[4px] hidden w-10 lg:block" />
            <span aria-hidden="true" className="cp1-led-glint-red cp1-glitch-a left-[43%] top-[2px] hidden w-16 lg:block" />
            <span aria-hidden="true" className="cp1-led-glint-red cp1-glitch-b left-[72%] top-[2px] hidden w-12 lg:block" />
            <span aria-hidden="true" className="cp1-led-glint-cyan cp1-glitch-b right-[3%] top-[1px] hidden w-14 md:block" />
            <span aria-hidden="true" className="cp1-led-glint-red cp1-glitch-a bottom-[2px] left-[6%] hidden w-16 sm:block" />

            {/* Live Interactive Interior Controls */}
            <div className="cp1-content flex items-center justify-between gap-2 sm:gap-3">
              {/* LEFT: Realistic Red 3D Among Us Crewmate + Preserved AMONG US Typography */}
              <div className="flex min-w-0 items-center gap-2 sm:gap-3.5">
                <div className="group relative ml-0.5 flex h-[48px] w-[46px] shrink-0 translate-y-[2px] items-end justify-center sm:ml-1 sm:h-[54px] sm:w-[54px]">
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute bottom-0 h-2.5 w-10 rounded-full bg-[#FF3B3B]/55 blur-sm"
                  />
                  <img
                    src={cp1RedCrewmate}
                    alt="Red Among Us Crewmate"
                    draggable={false}
                    className="cp1-crew-float relative h-[45px] w-auto select-none object-contain drop-shadow-[0_3px_8px_rgba(255,40,40,0.45)] transition-transform duration-200 group-hover:scale-105 sm:h-[51px]"
                  />
                </div>

                <Link
                  to="/"
                  onClick={() => {
                    playSfx('click');
                    setActiveSection('home');
                  }}
                  className="group flex min-w-0 flex-col leading-none"
                >
                  <span className="font-display game-title-stroke whitespace-nowrap text-[20px] tracking-[0.06em] text-[#F8FAFC] sm:text-[26px] xl:text-[29px]">
                    AMONG <span className="text-[#FF3B3B]">US</span>
                  </span>
                  <span className="font-heading mt-0.5 whitespace-nowrap text-[7px] font-bold uppercase tracking-[0.06em] text-[#22D3EE] sm:text-[9.5px] sm:tracking-[0.2em]">
                    Code. Confuse. Detect.
                  </span>
                </Link>
              </div>

              {/* CENTER: Concept 01 Segmented Chamfered Navigation Deck (lg+) */}
              <div className="cp1-nav-track-shell hidden lg:block">
                <nav
                  className="cp1-nav-track flex items-stretch"
                  aria-label="Primary spaceship command navigation"
                >
                  {SECTION_LINKS.map((item, idx) => {
                    const Icon = item.icon;
                    const isActive = isLanding && activeSection === item.id;
                    const prevActive =
                      idx > 0 && isLanding && activeSection === SECTION_LINKS[idx - 1].id;
                    const btn = (
                      <button
                        type="button"
                        onClick={() => handleSectionClick(item)}
                        aria-current={isActive ? 'page' : undefined}
                        className={`cp1-nav-item whitespace-nowrap ${
                          isActive ? 'cp1-nav-item-active' : ''
                        }`}
                      >
                        <Icon
                          strokeWidth={2.2}
                          className={`cp1-nav-icon h-[16px] w-[16px] shrink-0 ${
                            isActive
                              ? 'text-white drop-shadow-[0_0_6px_rgba(255,200,200,0.8)]'
                              : 'text-[#E2E8F0]'
                          }`}
                        />
                        <span className="font-heading text-[15px] font-bold leading-none tracking-[0.02em] xl:text-[15.5px]">
                          {item.label}
                        </span>
                      </button>
                    );
                    return (
                      <React.Fragment key={item.id}>
                        {idx > 0 && !isActive && !prevActive && (
                          <span aria-hidden="true" className="cp1-nav-divider" />
                        )}
                        {isActive ? <span className="cp1-nav-item-active-wrap">{btn}</span> : btn}
                      </React.Fragment>
                    );
                  })}
                </nav>
              </div>

              {/* RIGHT: Divider + Audio Controls + Glowing Cyan PORTAL Capsule (md+) */}
              <div className="hidden shrink-0 items-center gap-2.5 md:flex xl:gap-3.5">
                <span aria-hidden="true" className="cp1-bay-divider hidden lg:block" />

                {/* Audio Controls */}
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={toggleMute}
                    title={muted ? 'Unmute game audio' : 'Mute game audio'}
                    aria-label={muted ? 'Unmute game audio' : 'Mute game audio'}
                    className="rounded p-1 text-[#22D3EE] transition hover:bg-white/5"
                  >
                    {muted ? (
                      <VolumeX className="h-[18px] w-[18px] text-[#FF3B3B]" />
                    ) : (
                      <Volume2 className="h-[18px] w-[18px] drop-shadow-[0_0_6px_rgba(34,211,238,0.65)]" />
                    )}
                  </button>

                  <div className="relative flex h-4 w-[70px] items-center xl:w-[88px]">
                    <div className="pointer-events-none h-[4px] w-full overflow-hidden rounded-full bg-[#1C2A3D]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#06B6D4] via-[#22D3EE] to-[#A5F3FC] shadow-[0_0_9px_rgba(34,211,238,0.82)] transition-[width] duration-75"
                        style={{ width: `${effectiveVolumePct}%` }}
                      />
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={muted ? 0 : volume}
                      onChange={(e) => setVolume(Number(e.target.value))}
                      aria-label="Game audio volume"
                      className="cp1-slider-input absolute inset-0 w-full opacity-95"
                    />
                  </div>

                  <button
                    type="button"
                    onClick={toggleAmbient}
                    title="Toggle spaceship ambient hum"
                    aria-label="Toggle spaceship ambient hum"
                    aria-pressed={ambientEnabled}
                    className={`rounded p-1 transition ${
                      ambientEnabled
                        ? 'text-[#22D3EE] drop-shadow-[0_0_5px_rgba(34,211,238,0.7)]'
                        : 'text-[#64748B] hover:text-[#CBD5E1]'
                    }`}
                  >
                    <Radio className="h-3.5 w-3.5" />
                  </button>
                </div>

                {/* Concept 01 Glowing Cyan PORTAL Button */}
                <Link
                  to={portalTarget}
                  onClick={() => playSfx('click')}
                  className={`cp1-portal-btn inline-flex items-center gap-2 px-4 py-2 xl:px-5 ${
                    isPortalRoute ? 'cp1-portal-btn-active' : ''
                  }`}
                >
                  <Shield
                    strokeWidth={2.4}
                    className="h-4 w-4 text-[#A5F3FC] drop-shadow-[0_0_7px_rgba(34,211,238,0.9)]"
                  />
                  <span className="font-heading text-[12px] font-extrabold uppercase tracking-[0.14em] text-[#FFFFFF]">
                    {isStaff ? 'Admin' : 'Portal'}
                  </span>
                </Link>
              </div>

              {/* MOBILE / TABLET UTILITY CONTROLS */}
              <div className="flex shrink-0 items-center gap-1 sm:gap-1.5 lg:hidden">
                <button
                  type="button"
                  onClick={toggleMute}
                  aria-label={muted ? 'Unmute game audio' : 'Mute game audio'}
                  className="cp1-mobile-key flex h-8 w-8 items-center justify-center md:hidden"
                >
                  {muted ? (
                    <VolumeX className="h-3.5 w-3.5 text-[#FF3B3B]" />
                  ) : (
                    <Volume2 className="h-3.5 w-3.5 text-[#22D3EE]" />
                  )}
                </button>

                <Link
                  to={portalTarget}
                  onClick={() => playSfx('click')}
                  className={`cp1-portal-btn inline-flex items-center gap-1 px-2.5 py-1.5 md:hidden ${
                    isPortalRoute ? 'cp1-portal-btn-active' : ''
                  }`}
                >
                  <Shield className="h-3 w-3 text-[#67E8F9]" />
                  <span className="font-heading text-[10px] font-extrabold uppercase tracking-[0.1em] text-white">
                    {isStaff ? 'Admin' : 'Portal'}
                  </span>
                </Link>

                <button
                  type="button"
                  onClick={() => {
                    playSfx('click');
                    setMobileOpen((prev) => !prev);
                  }}
                  aria-expanded={mobileOpen}
                  aria-label="Toggle navigation console drawer"
                  className="cp1-mobile-key flex h-8 w-8 items-center justify-center text-[#E2E8F0] sm:h-9 sm:w-9"
                >
                  {mobileOpen ? (
                    <X className="h-4 w-4 text-[#FF3B3B]" />
                  ) : (
                    <Menu className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* SUBPAGE SECONDARY ROUTE STRIP (Only rendered off "/") */}
          {!isLanding && (
            <div className="pointer-events-auto mx-auto mt-1.5 flex max-w-5xl flex-wrap items-center justify-between gap-2 rounded-lg border border-[#243047] bg-[#0B101B]/95 px-3 py-1 shadow-[0_6px_18px_rgba(0,0,0,0.75)]">
              <div className="flex flex-wrap items-center gap-1.5">
                {GAME_ROUTES.map((route) => {
                  const active = location.pathname === route.to;
                  return (
                    <Link
                      key={route.to}
                      to={route.to}
                      onClick={() => playSfx('click')}
                      className={`font-heading rounded-md border px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider transition ${
                        active
                          ? 'border-[#FF3B3B]/80 bg-[#FF3B3B]/15 text-[#FFFFFF]'
                          : 'border-[#1E2A3F] bg-[#121928] text-[#94A3B8] hover:border-[#00E5FF]/50 hover:text-[#00E5FF]'
                      }`}
                    >
                      {route.label}
                    </Link>
                  );
                })}
              </div>

              {badgeTeamId ? (
                <div className="flex items-center gap-2.5 text-xs">
                  <span className="inline-flex items-center gap-1 text-[#94A3B8]">
                    <Users className="h-3.5 w-3.5 text-[#22D3EE]" />
                    <strong className="font-heading text-[#E2E8F0]">{badgeTeamId}</strong>
                  </span>
                  {badgeClock && (
                    <>
                      <span className="h-3 w-px bg-[#243047]" />
                      <span className="font-mono inline-flex items-center gap-1 font-bold text-[#FF3B3B]">
                        <Clock className="h-3.5 w-3.5" />
                        R{badgeRound ?? 0}·{badgeClock}
                      </span>
                    </>
                  )}
                </div>
              ) : isStaff && staffSession ? (
                <div className="flex items-center gap-2 text-xs">
                  <Shield className="h-3.5 w-3.5 text-[#22D3EE]" />
                  <strong className="font-heading uppercase text-[#E2E8F0]">
                    {staffSession.username} ({staffSession.role})
                  </strong>
                </div>
              ) : null}
            </div>
          )}

          {/* MOBILE / TABLET COMMAND DRAWER */}
          {mobileOpen && (
            <div className="cp1-drawer mt-2 space-y-2.5 p-3 lg:hidden">
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                {SECTION_LINKS.map((item, idx) => {
                  const Icon = item.icon;
                  const isActive = isLanding && activeSection === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSectionClick(item)}
                      className={`cp1-mobile-key flex items-center justify-center gap-2 px-3 py-2 ${
                        idx === 0 ? 'col-span-2 sm:col-span-1' : ''
                      } ${isActive ? 'cp1-mobile-key-active' : ''}`}
                    >
                      <Icon
                        strokeWidth={2.2}
                        className={`h-4 w-4 shrink-0 ${isActive ? 'text-white' : 'text-[#E2E8F0]'}`}
                      />
                      <span className="font-heading text-[15px] font-bold leading-none">{item.label}</span>
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#1E2A3F] bg-[#070C15]/90 px-3 py-2 md:hidden">
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={toggleMute}
                    aria-label={muted ? 'Unmute game audio' : 'Mute game audio'}
                    className="text-[#22D3EE]"
                  >
                    {muted ? (
                      <VolumeX className="h-4 w-4 text-[#FF3B3B]" />
                    ) : (
                      <Volume2 className="h-4 w-4" />
                    )}
                  </button>
                  <div className="relative flex h-4 w-32 items-center">
                    <div className="pointer-events-none h-[4px] w-full overflow-hidden rounded-full bg-[#1C2A3D]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#06B6D4] via-[#22D3EE] to-[#A5F3FC]"
                        style={{ width: `${effectiveVolumePct}%` }}
                      />
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={muted ? 0 : volume}
                      onChange={(e) => setVolume(Number(e.target.value))}
                      aria-label="Game audio volume"
                      className="cp1-slider-input absolute inset-0 w-full opacity-95"
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={toggleAmbient}
                  className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] font-bold uppercase ${
                    ambientEnabled
                      ? 'border-[#22D3EE]/60 bg-[#22D3EE]/15 text-[#22D3EE]'
                      : 'border-[#243047] text-[#94A3B8]'
                  }`}
                >
                  <Radio className="h-3.5 w-3.5" />
                  Ambient {ambientEnabled ? 'On' : 'Off'}
                </button>
              </div>

              <Link
                to={portalTarget}
                onClick={() => {
                  playSfx('click');
                  setMobileOpen(false);
                }}
                className="cp1-portal-btn inline-flex w-full items-center justify-center gap-2 py-2 md:hidden"
              >
                <Shield className="h-4 w-4 text-[#67E8F9]" />
                <span className="font-heading text-xs font-extrabold uppercase tracking-widest text-white">
                  {isStaff ? 'Admin Command Deck' : 'Enter Team / Admin Portal'}
                </span>
              </Link>
            </div>
          )}
        </div>
      </header>

      {/* Spacer only on non-landing pages */}
      {!isLanding && (
        <div aria-hidden="true" className="w-full shrink-0" style={{ height: `${spacerHeight}px` }} />
      )}
    </>
  );
};
