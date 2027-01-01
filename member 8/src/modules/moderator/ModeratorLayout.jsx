import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate, Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  LayoutDashboard,
  FileSearch,
  GitPullRequest,
  AlertTriangle,
  MessageSquareDashed,
  Eye,
  Users,
  UserX,
  BellRing,
  LifeBuoy,
  LogOut,
  Menu,
  X,
  Radio,
  ArrowLeftRight,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { SoundToggle } from '../../components/common/SoundToggle';
import { StatusBadge } from '../../components/common/StatusBadge';
import { DemoNotice } from '../../components/common/DemoNotice';
import { formatTimeMMSS } from '../../utils/formatters';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';
import { EVENT_META } from '../../data/mockData';

const MOD_NAV = [
  { to: '/control/moderator', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/control/moderator/clues', label: 'Clue Approval', icon: FileSearch },
  { to: '/control/moderator/wildcards', label: 'Wildcard Review', icon: GitPullRequest },
  { to: '/control/moderator/conflicts', label: 'Conflict Management', icon: AlertTriangle },
  { to: '/control/moderator/whispers', label: 'Whisper Screening', icon: MessageSquareDashed },
  { to: '/control/moderator/back-channel', label: 'Back Channel', icon: Eye },
  { to: '/control/moderator/meeting', label: 'Meeting & Voting', icon: Users },
  { to: '/control/moderator/ejection', label: 'Ejection Confirmation', icon: UserX },
  { to: '/control/moderator/huddle', label: 'Buzzer Huddle', icon: BellRing },
  { to: '/control/moderator/support', label: 'Team Support', icon: LifeBuoy },
];

export function ModeratorLayout() {
  const { moderatorSession, logoutModerator } = useAuth();
  const { roundState, clues, wildcards, conflicts, whispers } = useEvent();
  const { playSfx } = useSound();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const zoneId = moderatorSession?.zoneId;
  const pendingCounts = {
    '/control/moderator/clues': clues.filter((c) => c.zoneId === zoneId && c.status === 'pending').length,
    '/control/moderator/wildcards': wildcards.filter((w) => w.zoneId === zoneId && w.status === 'pending').length,
    '/control/moderator/conflicts': conflicts.filter((cf) => cf.zoneId === zoneId && cf.manualStatus === 'pending').length,
    '/control/moderator/whispers': whispers.filter((wh) => wh.zoneId === zoneId && wh.status === 'pending').length,
  };

  const handleLogout = () => {
    playSfx('navigate');
    logoutModerator();
    navigate('/control/moderator/login');
  };

  const SidebarContent = (
    <div className="flex h-full flex-col bg-[#0A111F]/95 border-r border-[#00D9F5]/20">
      <div className="p-4 border-b border-[#00D9F5]/18">
        <div className="flex items-center justify-between gap-2">
          <Link to="/control" className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border-2 border-[#FF3B3E]/85 bg-[#1C080B] shadow-[0_0_14px_rgba(255,52,62,0.45)]">
              <CrewmateGlyph color="#FF3B3E" size={20} />
            </div>
            <div className="min-w-0">
              <p className="font-display-italic text-lg leading-none text-white truncate">
                AMONG <span className="text-[#FF3B3E]">US</span>
              </p>
              <p className="font-hud text-[8.5px] font-semibold text-[#00D9F5] uppercase tracking-[0.16em] truncate mt-0.5">
                CODE. CONFUSE. DETECT
              </p>
              <span className="sr-only">{EVENT_META.title}</span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden text-slate-400 hover:text-white cursor-pointer"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-3 rounded-sm border border-[#00D9F5]/25 bg-[#080D18]/90 px-2.5 py-2">
          <p className="font-hud text-[10px] uppercase tracking-widest text-slate-400">Assigned Deck</p>
          <p className="font-hud text-xs font-semibold text-white">{moderatorSession?.deck}</p>
          <p className="text-[11px] text-slate-400 truncate">{moderatorSession?.displayName}</p>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto p-2.5 space-y-1" aria-label="Moderator navigation">
        {MOD_NAV.map((item) => {
          const Icon = item.icon;
          const badgeCount = pendingCounts[item.to] || 0;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => {
                playSfx('navigate');
                setSidebarOpen(false);
              }}
              className={({ isActive }) =>
                `font-hud flex items-center justify-between gap-2 rounded-sm px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-all border ${
                  isActive
                    ? 'bg-[#00D9F5]/16 text-[#00D9F5] border-[#00D9F5]/55 shadow-[0_0_14px_rgba(0,217,245,0.16)]'
                    : 'text-slate-300 border-transparent hover:bg-white/[0.04] hover:text-white hover:border-white/10'
                }`
              }
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </span>
              {badgeCount > 0 && (
                <span className="font-mono-hud rounded-sm bg-[#FF343E]/20 border border-[#FF343E]/55 px-1.5 py-0.5 text-[10px] text-[#FF6B72]">
                  {badgeCount}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 border-t border-white/10 space-y-2">
        <Link
          to="/control"
          onClick={() => playSfx('navigate')}
          className="font-hud flex items-center justify-center gap-2 rounded-sm border border-white/10 bg-white/[0.02] px-3 py-1.5 text-[11px] uppercase tracking-wider text-slate-300 hover:border-[#00D9F5]/45 hover:text-white transition-colors"
        >
          <ArrowLeftRight className="h-3.5 w-3.5" /> Entry Portal
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          className="font-hud w-full flex items-center justify-center gap-2 rounded-sm border border-[#FF343E]/35 bg-[#FF343E]/10 px-3 py-1.5 text-[11px] uppercase tracking-wider text-[#FF6B72] hover:bg-[#FF343E]/20 transition-colors cursor-pointer"
        >
          <LogOut className="h-3.5 w-3.5" /> Sign Out Zone
        </button>
      </div>
    </div>
  );

  return (
    <div className="relative min-h-screen flex bg-[#080D18]">
      <StarfieldBackground />

      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-64 lg:shrink-0 sticky top-0 h-screen z-20">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {sidebarOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/70 backdrop-blur-xs"
              onClick={() => setSidebarOpen(false)}
            />
            <motion.div
              initial={{ x: -270 }}
              animate={{ x: 0 }}
              exit={{ x: -270 }}
              transition={{ duration: 0.22 }}
              className="relative z-10 w-64 h-full"
            >
              {SidebarContent}
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="relative z-10 flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 border-b border-[#00D9F5]/20 bg-[#080D18]/88 backdrop-blur-md px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-sm border border-[#00D9F5]/35 bg-[#00D9F5]/10 p-1.5 text-[#00D9F5] cursor-pointer"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <StatusBadge variant="cyan">{moderatorSession?.zoneName}</StatusBadge>
            <StatusBadge variant={roundState.status === 'frozen' ? 'danger' : roundState.status === 'running' ? 'success' : 'warning'} pulse>
              Round {roundState.number} • {roundState.phase}
            </StatusBadge>
            <span className="font-mono-hud text-sm font-bold text-white hidden sm:inline">
              {formatTimeMMSS(roundState.secondsLeft)}
            </span>
          </div>
          <div className="flex items-center gap-2.5">
            <DemoNotice className="hidden md:inline-flex" />
            <SoundToggle />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
