import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Menu, X, ShieldAlert, Clock, Users, Volume2, VolumeX, Radio, LogOut } from 'lucide-react';
import { AmongUsBrandMark } from '@/assets/icons/AmongUsBrandMark';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { mmss } from '@/services/liveApi';

const SECTION_LINKS = [
  { label: 'Home', href: '#home' },
  { label: 'Event', href: '#event' },
  { label: 'Rules', href: '#rules' },
  { label: 'Timeline', href: '#timeline' },
  { label: 'Contact', href: '#contact' },
];

const GAME_NAV_LINKS = [
  { to: '/lobby', label: 'Lobby', code: '04' },
  { to: '/role', label: 'Role', code: '05' },
  { to: '/gameplay', label: 'Mission', code: '07' },
  { to: '/clue-reveal', label: 'Clues', code: '09' },
  { to: '/voting', label: 'Voting', code: '10' },
  { to: '/leaderboard', label: 'Leaderboard', code: '12' },
];

export const Navbar: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { teamSession, staffSession, state, preview, rt, logoutTeam, logoutStaff } = useLiveGame();
  const { muted, volume, ambientEnabled, toggleMute, setVolume, toggleAmbient, playSfx } =
    useSound();

  const isLanding = location.pathname === '/';
  const signedInTeam = state?.team || (preview ? { id: 'T05' } : teamSession?.team);
  const ev = state?.event;
  const clockLabel = !ev
    ? 'LIVE'
    : ev.paused
      ? 'PAUSED'
      : ev.status === 'running'
        ? `R${ev.round}·${mmss(ev.round_seconds - rt)}`
        : ev.status === 'finished'
          ? 'FINAL'
          : 'STANDBY';

  const handleSectionClick = (href: string) => {
    playSfx('click');
    setMobileOpen(false);
    if (!isLanding) {
      navigate('/');
      window.setTimeout(() => {
        document.querySelector(href)?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
      return;
    }
    document.querySelector(href)?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSignOut = async () => {
    playSfx('click');
    setMobileOpen(false);
    if (signedInTeam) await logoutTeam();
    else if (staffSession) await logoutStaff();
    navigate('/');
  };

  const staffHref = staffSession?.role === 'moderator' ? '/mod' : '/admin';

  return (
    <header className="sticky top-0 z-40 border-b-2 border-[#070A12] bg-[#0B0F1A]/92 shadow-[0_4px_18px_rgba(0,0,0,0.6)] backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
        {/* Brand Logo (Preserved Original Root Design) */}
        <Link to="/" onClick={() => playSfx('click')} className="group flex items-center gap-3">
          <AmongUsBrandMark className="h-9 w-9 transition-transform duration-200 group-hover:scale-105" />
          <div className="flex flex-col leading-none">
            <span className="font-display text-2xl tracking-wider text-[#E2E8F0] sm:text-[26px]">
              AMONG <span className="text-[#FF3B3B]">US</span>
            </span>
            <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#00E5FF]">
              Code. Confuse. Detect.
            </span>
          </div>
        </Link>

        {/* Desktop Nav */}
        <nav className="hidden items-center gap-5 lg:flex" aria-label="Main navigation">
          {isLanding && !signedInTeam
            ? SECTION_LINKS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => handleSectionClick(item.href)}
                  className="font-heading text-sm font-semibold tracking-wide text-[#94A3B8] transition-colors hover:text-[#00E5FF]"
                >
                  {item.label}
                </button>
              ))
            : GAME_NAV_LINKS.map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => playSfx('click')}
                  className={`font-heading text-sm font-semibold transition-colors ${
                    location.pathname === item.to ||
                    (item.to === '/gameplay' && location.pathname === '/mission') ||
                    (item.to === '/clue-reveal' && location.pathname === '/clues')
                      ? 'text-[#00E5FF]'
                      : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                  }`}
                >
                  {item.label}
                </Link>
              ))}
        </nav>

        {/* Audio Controls + Live Status + Auth */}
        <div className="hidden items-center gap-2.5 md:flex">
          <div className="flex items-center gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#151C2B] px-2.5 py-1 ring-1 ring-inset ring-[#2A3854]">
            <button
              type="button"
              onClick={toggleMute}
              title={muted ? 'Unmute game audio' : 'Mute game audio'}
              aria-label={muted ? 'Unmute game audio' : 'Mute game audio'}
              className="rounded p-1 text-[#00E5FF] transition hover:bg-[#0B0F1A]"
            >
              {muted ? <VolumeX className="h-4 w-4 text-[#FF3B3B]" /> : <Volume2 className="h-4 w-4" />}
            </button>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={muted ? 0 : volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              aria-label="Game audio volume"
              className="h-1.5 w-14 accent-[#00E5FF]"
            />
            <button
              type="button"
              onClick={toggleAmbient}
              title="Toggle spaceship ambient hum"
              aria-label="Toggle spaceship ambient hum"
              className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase transition ${
                ambientEnabled
                  ? 'bg-[#00E5FF]/20 text-[#00E5FF]'
                  : 'text-[#64748B] hover:text-[#E2E8F0]'
              }`}
            >
              <Radio className="inline h-3 w-3" />
            </button>
          </div>

          {signedInTeam && (
            <div className="flex items-center gap-2.5 rounded-xl border-2 border-[#070A12] bg-[#151C2B] px-3 py-1.5 text-xs ring-1 ring-inset ring-[#2A3854]">
              <span className="inline-flex items-center gap-1.5 text-[#94A3B8]">
                <Users className="h-3.5 w-3.5 text-[#00E5FF]" />
                <strong className="font-heading text-[#E2E8F0]">{signedInTeam.id}</strong>
              </span>
              <span className="h-3 w-px bg-[#243047]" />
              <span className="font-mono inline-flex items-center gap-1 font-bold text-[#FF3B3B]">
                <Clock className="h-3.5 w-3.5" />
                {clockLabel}
              </span>
            </div>
          )}

          {signedInTeam ? (
            <button
              type="button"
              onClick={() => void handleSignOut()}
              className="font-heading inline-flex items-center gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#1A2438] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider text-[#E2E8F0] shadow-[0_3px_0_#070A12] ring-1 ring-inset ring-[#324261] transition hover:text-[#FF6B6B]"
            >
              <LogOut className="h-3.5 w-3.5 text-[#FF3B3B]" />
              Sign out
            </button>
          ) : (
            <Link
              to={staffSession ? staffHref : '/login'}
              onClick={() => playSfx('click')}
              className="font-heading inline-flex items-center gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#1A2438] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider text-[#E2E8F0] shadow-[0_3px_0_#070A12] ring-1 ring-inset ring-[#324261] transition hover:text-[#00E5FF]"
            >
              <ShieldAlert className="h-3.5 w-3.5 text-[#FF3B3B]" />
              {staffSession ? (staffSession.role === 'moderator' ? 'Mod Deck' : 'Admin Deck') : 'Portal'}
            </Link>
          )}
        </div>

        {/* Mobile Audio + Drawer Toggle */}
        <div className="flex items-center gap-2 lg:hidden">
          <button
            type="button"
            onClick={toggleMute}
            aria-label={muted ? 'Unmute game audio' : 'Mute game audio'}
            className="rounded-lg border-2 border-[#070A12] bg-[#151C2B] p-2 text-[#00E5FF]"
          >
            {muted ? <VolumeX className="h-4 w-4 text-[#FF3B3B]" /> : <Volume2 className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex items-center justify-center rounded-lg border-2 border-[#070A12] bg-[#151C2B] p-2 text-[#E2E8F0]"
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#243047] bg-[#0B0F1A]/98 px-4 py-4 lg:hidden">
          <div className="flex flex-col gap-2">
            {isLanding && !signedInTeam
              ? SECTION_LINKS.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    onClick={() => handleSectionClick(item.href)}
                    className="font-heading rounded-lg px-3 py-2 text-left text-sm font-semibold text-[#E2E8F0] hover:bg-[#151C2B] hover:text-[#00E5FF]"
                  >
                    {item.label}
                  </button>
                ))
              : GAME_NAV_LINKS.map((nav) => (
                  <Link
                    key={nav.to}
                    to={nav.to}
                    onClick={() => {
                      playSfx('click');
                      setMobileOpen(false);
                    }}
                    className="font-heading rounded-lg px-3 py-2 text-sm font-semibold text-[#E2E8F0] hover:bg-[#151C2B] hover:text-[#00E5FF]"
                  >
                    {nav.code} · {nav.label}
                  </Link>
                ))}
            {signedInTeam ? (
              <button
                type="button"
                onClick={() => void handleSignOut()}
                className="font-heading mt-1 inline-flex items-center justify-center gap-2 rounded-xl border-2 border-[#FF3B3B] bg-[#151C2B] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#FF6B6B]"
              >
                <LogOut className="h-4 w-4" />
                Sign out ({signedInTeam.id})
              </button>
            ) : (
              <Link
                to="/login"
                onClick={() => setMobileOpen(false)}
                className="font-heading mt-1 inline-flex items-center justify-center gap-2 rounded-xl border-2 border-[#00E5FF] bg-[#151C2B] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]"
              >
                <ShieldAlert className="h-4 w-4 text-[#FF3B3B]" />
                Team / Staff Portal
              </Link>
            )}
          </div>
        </div>
      )}
    </header>
  );
};
