import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Radio, ArrowLeft, ShieldCheck, AlertCircle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { SoundToggle } from '../../components/common/SoundToggle';
import { DemoNotice } from '../../components/common/DemoNotice';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';
import { EVENT_META } from '../../data/mockData';

export function ModeratorLogin() {
  const { zones, addToast } = useEvent();
  const { loginModerator } = useAuth();
  const { playSfx } = useSound();
  const navigate = useNavigate();
  const location = useLocation();

  const [zoneId, setZoneId] = useState(zones[0].id);
  const [displayName, setDisplayName] = useState(zones[0].moderatorName);
  const [passcode, setPasscode] = useState('');
  const [error, setError] = useState('');

  const handleZoneChange = (nextId) => {
    setZoneId(nextId);
    const z = zones.find((item) => item.id === nextId);
    if (z) setDisplayName(z.moderatorName);
    setError('');
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!displayName.trim()) {
      setError('Enter a moderator callsign or operator name.');
      playSfx('reject');
      return;
    }
    // Simulated frontend login only — no real authentication or secret verification
    const session = loginModerator({ zoneId, displayName });
    playSfx('approve');
    addToast(`Entered ${session.zoneName} console as ${session.displayName}.`, 'success', 'Zone Assigned');
    const redirectTo = location.state?.from?.startsWith('/control/moderator')
      ? location.state.from
      : '/control/moderator';
    navigate(redirectTo, { replace: true });
  };

  return (
    <div className="relative min-h-screen flex flex-col justify-between p-5 bg-[#050811]">
      <div className="pointer-events-none fixed inset-0 z-0 room-backdrop" aria-hidden="true" />
      <div
        className="pointer-events-none fixed inset-0 z-0"
        style={{
          background:
            'radial-gradient(ellipse 65% 65% at 50% 50%, rgba(5,8,17,0.72) 0%, rgba(5,8,17,0.58) 100%)',
        }}
        aria-hidden="true"
      />

      <div className="relative z-10 flex items-center justify-between max-w-5xl mx-auto w-full rounded-full border border-white/12 bg-[#060913]/82 backdrop-blur-md px-4 py-2">
        <div className="flex items-center gap-3">
          <Link
            to="/control"
            onClick={() => playSfx('navigate')}
            className="font-hud inline-flex items-center gap-1.5 text-xs uppercase tracking-wider text-slate-300 hover:text-[#00D9F5] transition-colors"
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
        <HudPanel className="w-full max-w-xl p-7 sm:p-8">
          <div className="flex items-center gap-3 mb-5">
            <div className="flex h-12 w-12 items-center justify-center rounded-sm border border-[#00D9F5]/50 bg-[#00D9F5]/12 text-[#00D9F5]">
              <Radio className="h-6 w-6" />
            </div>
            <div>
              <p className="font-hud text-[10px] font-semibold uppercase tracking-[0.22em] text-[#00D9F5]">
                Simulated Zone Access
              </p>
              <h1 className="font-display-italic text-3xl text-white">Moderator Sign-In</h1>
            </div>
          </div>

          <p className="text-xs text-slate-400 mb-5 leading-relaxed">
            Select your assigned deck station. Once signed in, all queues, clues, back-channel feeds,
            and voting controls are scoped exclusively to that single zone.
          </p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block font-hud text-[11px] uppercase tracking-wider text-slate-300 mb-2">
                Assigned Zone Station
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {zones.map((z) => {
                  const active = z.id === zoneId;
                  return (
                    <button
                      key={z.id}
                      type="button"
                      onClick={() => {
                        playSfx('click');
                        handleZoneChange(z.id);
                      }}
                      className={`flex items-center gap-2.5 rounded-sm border px-3 py-2.5 text-left transition-all cursor-pointer ${
                        active
                          ? 'border-[#00D9F5] bg-[#00D9F5]/14 shadow-[0_0_16px_rgba(0,217,245,0.2)]'
                          : 'border-white/10 bg-[#080D18]/80 hover:border-[#00D9F5]/45'
                      }`}
                    >
                      <CrewmateGlyph color={z.color} size={22} />
                      <div className="min-w-0">
                        <p className="font-hud text-sm font-semibold text-white truncate">{z.name}</p>
                        <p className="font-mono-hud text-[10px] text-slate-400 truncate">
                          {z.code} • {z.deck}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label
                htmlFor="mod-name"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-300 mb-1.5"
              >
                Moderator Name / Callsign
              </label>
              <input
                id="mod-name"
                type="text"
                value={displayName}
                onChange={(e) => {
                  setDisplayName(e.target.value);
                  setError('');
                }}
                placeholder="e.g. Capt. Elena Voss"
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3.5 py-2.5 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="mod-passcode"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-300 mb-1.5"
              >
                Station Passcode <span className="text-slate-500">(optional in simulation)</span>
              </label>
              <input
                id="mod-passcode"
                type="password"
                value={passcode}
                onChange={(e) => setPasscode(e.target.value)}
                placeholder="Demo mode — leave blank or enter any note"
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3.5 py-2.5 font-mono-hud text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-sm border border-[#FF343E]/50 bg-[#FF343E]/12 px-3 py-2 text-xs text-[#FF6B72]">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <NeonButton type="submit" variant="solidCyan" size="lg" className="w-full" sfx="click">
              <ShieldCheck className="h-4 w-4" />
              Initialize Zone Console
            </NeonButton>
          </form>

          <div className="mt-5 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
            <DemoNotice label="Simulated login — not real auth" />
            <Link
              to="/control/admin/login"
              className="font-hud text-[11px] uppercase tracking-wider text-slate-400 hover:text-[#FF6B72]"
            >
              Switch to Admin Login →
            </Link>
          </div>
        </HudPanel>
      </div>

      <div className="h-4" />
    </div>
  );
}
