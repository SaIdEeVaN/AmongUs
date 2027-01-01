import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Shield, ArrowLeft, KeyRound, AlertCircle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { ADMIN_ROLES } from '../../services/permissions';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { SoundToggle } from '../../components/common/SoundToggle';
import { DemoNotice } from '../../components/common/DemoNotice';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EVENT_META } from '../../data/mockData';

export function AdminLogin() {
  const { loginAdmin } = useAuth();
  const { addToast } = useEvent();
  const { playSfx } = useSound();
  const navigate = useNavigate();
  const location = useLocation();

  const [roleId, setRoleId] = useState('HEAD_GM');
  const [displayName, setDisplayName] = useState(ADMIN_ROLES.HEAD_GM.label);
  const [token, setToken] = useState('');
  const [error, setError] = useState('');

  const rolesList = Object.values(ADMIN_ROLES);

  const handleRoleSelect = (id) => {
    setRoleId(id);
    setDisplayName(ADMIN_ROLES[id].label);
    setError('');
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!displayName.trim()) {
      setError('Enter an operator name to continue.');
      playSfx('reject');
      return;
    }
    const session = loginAdmin({ roleId, displayName });
    playSfx('approve');
    addToast(`Command Bridge unlocked as ${session.adminRoleLabel}.`, 'success', 'Admin Session');
    const redirectTo = location.state?.from?.startsWith('/control/admin')
      ? location.state.from
      : '/control/admin';
    navigate(redirectTo, { replace: true });
  };

  return (
    <div className="relative min-h-screen flex flex-col justify-between p-5 bg-[#050811]">
      <div className="pointer-events-none fixed inset-0 z-0 room-backdrop" aria-hidden="true" />
      <div
        className="pointer-events-none fixed inset-0 z-0"
        style={{
          background:
            'radial-gradient(ellipse 65% 65% at 50% 50%, rgba(5,8,17,0.74) 0%, rgba(5,8,17,0.6) 100%)',
        }}
        aria-hidden="true"
      />

      <div className="relative z-10 flex items-center justify-between max-w-5xl mx-auto w-full rounded-full border border-white/12 bg-[#060913]/82 backdrop-blur-md px-4 py-2">
        <div className="flex items-center gap-3">
          <Link
            to="/control"
            onClick={() => playSfx('navigate')}
            className="font-hud inline-flex items-center gap-1.5 text-xs uppercase tracking-wider text-slate-300 hover:text-[#FF6B72] transition-colors"
          >
            <ArrowLeft className="h-4 w-4" /> Staff Entry
          </Link>
          <span className="text-slate-700 hidden sm:inline">|</span>
          <span className="font-display-italic text-base text-white hidden sm:inline tracking-wide">
            <Link to="/control">{EVENT_META.title}</Link>
          </span>
        </div>
        <SoundToggle />
      </div>

      <div className="relative z-10 flex-1 flex items-center justify-center py-8">
        <HudPanel variant="danger" className="w-full max-w-xl p-7 sm:p-8">
          <div className="flex items-center gap-3 mb-5">
            <div className="flex h-12 w-12 items-center justify-center rounded-sm border border-[#FF343E]/55 bg-[#FF343E]/15 text-[#FF343E]">
              <Shield className="h-6 w-6" />
            </div>
            <div>
              <p className="font-hud text-[10px] font-semibold uppercase tracking-[0.22em] text-[#FF6B72]">
                Restricted Command Access
              </p>
              <h1 className="font-display-italic text-3xl text-white">Admin Console Sign-In</h1>
            </div>
          </div>

          <p className="text-xs text-slate-300 mb-5 leading-relaxed">
            Choose a staff role profile to preview configurable permission boundaries across the
            Head Game Master, MC, and Chief Judge interfaces.
          </p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <label className="block font-hud text-[11px] uppercase tracking-wider text-slate-300">
                Staff Clearance Role
              </label>
              {rolesList.map((role) => {
                const active = role.id === roleId;
                return (
                  <button
                    key={role.id}
                    type="button"
                    onClick={() => {
                      playSfx('click');
                      handleRoleSelect(role.id);
                    }}
                    className={`w-full rounded-sm border px-3.5 py-3 text-left transition-all cursor-pointer ${
                      active
                        ? 'border-[#FF343E] bg-[#FF343E]/14 shadow-[0_0_20px_rgba(255,52,62,0.2)]'
                        : 'border-white/10 bg-[#080D18]/80 hover:border-[#FF343E]/45'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-hud text-sm font-bold text-white">{role.label}</span>
                      <StatusBadge variant={role.id === 'HEAD_GM' ? 'danger' : role.id === 'JUDGE' ? 'gold' : 'cyan'}>
                        {role.badge}
                      </StatusBadge>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">{role.description}</p>
                  </button>
                );
              })}
            </div>

            <div>
              <label
                htmlFor="admin-name"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-300 mb-1.5"
              >
                Staff Operator Name
              </label>
              <input
                id="admin-name"
                type="text"
                value={displayName}
                onChange={(e) => {
                  setDisplayName(e.target.value);
                  setError('');
                }}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3.5 py-2.5 text-sm text-white focus:border-[#FF343E] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="admin-token"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-300 mb-1.5"
              >
                Command Token <span className="text-slate-500">(optional in simulation)</span>
              </label>
              <input
                id="admin-token"
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="No secrets stored in frontend"
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3.5 py-2.5 font-mono-hud text-sm text-white focus:border-[#FF343E] focus:outline-none"
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-sm border border-[#FF343E]/50 bg-[#FF343E]/12 px-3 py-2 text-xs text-[#FF6B72]">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <NeonButton type="submit" variant="solidDanger" size="lg" className="w-full" sfx="click">
              <KeyRound className="h-4 w-4" />
              Enter Admin Command Bridge
            </NeonButton>
          </form>

          <div className="mt-5 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
            <DemoNotice label="Frontend simulation — backend auth pending" />
            <Link
              to="/control/moderator/login"
              className="font-hud text-[11px] uppercase tracking-wider text-slate-400 hover:text-[#00D9F5]"
            >
              Switch to Moderator Login →
            </Link>
          </div>
        </HudPanel>
      </div>

      <div className="h-4" />
    </div>
  );
}
