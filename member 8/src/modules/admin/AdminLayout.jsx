import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate, Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  LayoutGrid,
  Sliders,
  Users,
  Trophy,
  Gavel,
  Activity,
  Download,
  Shield,
  LogOut,
  Menu,
  X,
  Tv,
  Sparkles,
  ArrowLeftRight,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { ADMIN_ROLES } from '../../services/permissions';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { SoundToggle } from '../../components/common/SoundToggle';
import { StatusBadge } from '../../components/common/StatusBadge';
import { DemoNotice } from '../../components/common/DemoNotice';
import { formatTimeMMSS } from '../../utils/formatters';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';
import { EVENT_META } from '../../data/mockData';

const ADMIN_NAV = [
  { to: '/control/admin', label: 'Dashboard', icon: LayoutGrid, end: true, perm: 'view_dashboard' },
  { to: '/control/admin/round-control', label: 'Round Control', icon: Sliders, perm: 'control_rounds' },
  { to: '/control/admin/roster', label: 'Roster & Roles', icon: Users, perm: 'manage_roster' },
  { to: '/control/admin/scores', label: 'Scores & Winners', icon: Trophy, perm: 'adjust_scores' },
  { to: '/control/admin/disputes', label: 'Disputes & Sanctions', icon: Gavel, perm: 'rule_disputes' },
  { to: '/control/admin/health', label: 'System Health', icon: Activity, perm: 'view_health' },
  { to: '/control/admin/exports', label: 'Exports', icon: Download, perm: 'export_data' },
];

export function AdminLayout() {
  const { adminSession, logoutAdmin, switchAdminRole, canAdmin } = useAuth();
  const { roundState, disputes } = useEvent();
  const { playSfx } = useSound();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const openDisputes = disputes.filter((d) => d.status !== 'resolved').length;

  const handleLogout = () => {
    playSfx('navigate');
    logoutAdmin();
    navigate('/control/admin/login');
  };

  const NavContent = (
    <div className="flex h-full flex-col bg-[#0C0F19]/96 border-r border-[#FF343E]/25">
      <div className="p-4 border-b border-[#FF343E]/20">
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

        {/* Simulated Role Switcher to preview configurable permissions */}
        <div className="mt-3 rounded-sm border border-white/10 bg-[#080D18] p-2.5">
          <label
            htmlFor="sim-role-switch"
            className="block font-hud text-[10px] uppercase tracking-widest text-slate-400 mb-1"
          >
            Simulated Staff Profile
          </label>
          <select
            id="sim-role-switch"
            value={adminSession?.adminRoleId || 'HEAD_GM'}
            onChange={(e) => {
              playSfx('click');
              switchAdminRole(e.target.value);
            }}
            className="w-full rounded-sm border border-[#FF343E]/35 bg-[#111827] px-2 py-1 text-xs font-hud text-white focus:border-[#FF343E] focus:outline-none"
          >
            {Object.values(ADMIN_ROLES).map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto p-2.5 space-y-1" aria-label="Admin navigation">
        {ADMIN_NAV.map((item) => {
          const Icon = item.icon;
          const allowed = canAdmin(item.perm);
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
                    ? 'bg-[#FF343E]/16 text-[#FF6B72] border-[#FF343E]/55 shadow-[0_0_16px_rgba(255,52,62,0.16)]'
                    : allowed
                      ? 'text-slate-300 border-transparent hover:bg-white/[0.04] hover:text-white hover:border-white/10'
                      : 'text-slate-500 border-transparent hover:bg-white/[0.02]'
                }`
              }
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </span>
              {!allowed ? (
                <span className="font-mono-hud text-[9px] uppercase text-slate-500 border border-slate-700 px-1 rounded-sm">
                  Lock
                </span>
              ) : item.to === '/control/admin/disputes' && openDisputes > 0 ? (
                <span className="font-mono-hud rounded-sm bg-[#F5C928]/20 border border-[#F5C928]/50 px-1.5 py-0.5 text-[10px] text-[#F9DC6D]">
                  {openDisputes}
                </span>
              ) : null}
            </NavLink>
          );
        })}

        <div className="pt-4 mt-4 border-t border-white/10 space-y-1">
          <p className="px-3 pb-1 font-hud text-[10px] uppercase tracking-[0.2em] text-slate-500">
            Live Stage Links
          </p>
          <Link
            to="/control/projector"
            className="font-hud flex items-center gap-2.5 rounded-sm px-3 py-1.5 text-xs uppercase tracking-wider text-[#5CE8FA] hover:bg-[#00D9F5]/10"
          >
            <Tv className="h-4 w-4" /> Global Projector
          </Link>
          <Link
            to="/control/finale/reveal"
            className="font-hud flex items-center gap-2.5 rounded-sm px-3 py-1.5 text-xs uppercase tracking-wider text-[#F9DC6D] hover:bg-[#F5C928]/10"
          >
            <Sparkles className="h-4 w-4" /> Finale Reveal Wall
          </Link>
        </div>
      </nav>

      <div className="p-3 border-t border-white/10 space-y-2">
        <Link
          to="/control"
          onClick={() => playSfx('navigate')}
          className="font-hud flex items-center justify-center gap-2 rounded-sm border border-white/10 bg-white/[0.02] px-3 py-1.5 text-[11px] uppercase tracking-wider text-slate-300 hover:border-[#FF343E]/45 hover:text-white transition-colors"
        >
          <ArrowLeftRight className="h-3.5 w-3.5" /> Entry Portal
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          className="font-hud w-full flex items-center justify-center gap-2 rounded-sm border border-[#FF343E]/40 bg-[#FF343E]/12 px-3 py-1.5 text-[11px] uppercase tracking-wider text-[#FF6B72] hover:bg-[#FF343E]/25 transition-colors cursor-pointer"
        >
          <LogOut className="h-3.5 w-3.5" /> End Admin Session
        </button>
      </div>
    </div>
  );

  return (
    <div className="relative min-h-screen flex bg-[#080D18]">
      <StarfieldBackground />

      <aside className="hidden lg:block lg:w-64 lg:shrink-0 sticky top-0 h-screen z-20">
        {NavContent}
      </aside>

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
              {NavContent}
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      <div className="relative z-10 flex-1 flex flex-col min-w-0">
        {/* Distinct Admin Top Command Bar */}
        <header className="sticky top-0 z-20 border-b border-[#FF343E]/30 bg-[#0B0E18]/92 backdrop-blur-md px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-sm border border-[#FF343E]/40 bg-[#FF343E]/12 p-1.5 text-[#FF6B72] cursor-pointer"
              aria-label="Open admin menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <StatusBadge variant="danger">{adminSession?.badge || 'COMMAND'}</StatusBadge>
            <div className="flex items-center gap-2 rounded-sm border border-white/10 bg-[#080D18] px-2.5 py-1">
              <span
                className={`h-2 w-2 rounded-full ${
                  roundState.status === 'frozen'
                    ? 'bg-[#FF343E] animate-ping'
                    : roundState.status === 'running'
                      ? 'bg-emerald-400 animate-pulse'
                      : 'bg-[#F5C928]'
                }`}
              />
              <span className="font-hud text-[11px] uppercase tracking-wider text-slate-300">
                R{roundState.number} • {roundState.phase}
              </span>
              <span className="font-mono-hud text-sm font-bold text-white pl-1 border-l border-white/15">
                {formatTimeMMSS(roundState.secondsLeft)}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <DemoNotice className="hidden xl:inline-flex" />
            <SoundToggle />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
