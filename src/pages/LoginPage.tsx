import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { KeyRound, UserCheck, ShieldAlert, ArrowRight, Eye, EyeOff, Info } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api, session, StoredStaffSession, StoredTeamSession } from '@/services/liveApi';

const GAME_INPUT =
  'w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/92 px-3.5 py-2.5 text-sm font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] outline-none transition focus:border-[#00E5FF]';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { health } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [mode, setMode] = useState<'participant' | 'staff'>('participant');
  const [teamCode, setTeamCode] = useState('');
  const [pin, setPin] = useState('');
  const [staffUser, setStaffUser] = useState('');
  const [staffPassword, setStaffPassword] = useState('');
  const [showSecret, setShowSecret] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError('');
    setBusy(true);

    try {
      if (mode === 'participant') {
        const res = await api<StoredTeamSession>('/api/login', {
          method: 'POST',
          kind: 'login',
          body: { code: teamCode.trim(), pin: pin.trim() },
        });
        session.set('team', { token: res.token, team: res.team });
        playSfx('taskComplete');
        pushToast('AIRLOCK GRANTED', `Authenticated Team ${res.team.id}`, 'cyan');
        navigate('/lobby');
        return;
      }

      const staffRes = await api<StoredStaffSession>('/api/staff/login', {
        method: 'POST',
        kind: 'login',
        body: { username: staffUser.trim(), password: staffPassword },
      });
      session.set('staff', staffRes);
      playSfx('taskComplete');
      pushToast('COMMAND DECK ONLINE', `Signed in as ${staffRes.username}`, 'gold');
      navigate(staffRes.role === 'moderator' ? '/mod' : '/admin');
    } catch (err: any) {
      playSfx('err');
      setError(err?.message || 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-lg flex-1 items-center justify-center px-4 py-12 sm:px-6">
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="w-full">
          <HudPanel tone={mode === 'staff' ? 'red' : 'cyan'} className="p-6 sm:p-9">
            <div className="text-center">
              <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Screen 03 · Airlock Authentication
              </span>
              <h1 className="font-display game-title-stroke mt-1 text-4xl uppercase tracking-wider text-[#E2E8F0]">
                {mode === 'participant' ? 'Team Login' : 'Staff Login'}
              </h1>
              <p className="mt-1.5 text-xs text-[#94A3B8]">
                {mode === 'participant'
                  ? 'Use the team code and 4-digit PIN from your team card.'
                  : 'Authorized moderators (mod1–mod5), MC, judges, and event admins only.'}
              </p>
            </div>

            {/* Team | Staff Toggle */}
            <div className="mt-6 grid grid-cols-2 gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] p-1.5">
              <button
                type="button"
                onClick={() => {
                  playSfx('click');
                  setMode('participant');
                  setShowSecret(false);
                  setError('');
                }}
                className={`font-heading flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold uppercase tracking-wider transition ${
                  mode === 'participant'
                    ? 'bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]'
                    : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <UserCheck className="h-4 w-4" />
                Team
              </button>
              <button
                type="button"
                onClick={() => {
                  playSfx('click');
                  setMode('staff');
                  setShowSecret(false);
                  setError('');
                }}
                className={`font-heading flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold uppercase tracking-wider transition ${
                  mode === 'staff'
                    ? 'bg-[#00E5FF] text-[#070A12] shadow-[0_3px_0_#0E7490]'
                    : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <ShieldAlert className="h-4 w-4" />
                Staff / Admin
              </button>
            </div>

            {error && (
              <div
                role="alert"
                className="mt-4 rounded-xl border-2 border-[#FF3B3B] bg-[#FF3B3B]/15 px-3.5 py-2.5 text-xs font-semibold text-[#FF8A8A]"
              >
                {error}
              </div>
            )}

            <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
              {mode === 'participant' ? (
                <>
                  <div>
                    <label
                      htmlFor="login-code"
                      className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]"
                    >
                      Team Code
                    </label>
                    <input
                      id="login-code"
                      type="text"
                      required
                      autoCapitalize="characters"
                      spellCheck={false}
                      value={teamCode}
                      onChange={(e) => setTeamCode(e.target.value)}
                      placeholder="e.g. T05"
                      className={GAME_INPUT}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="login-pin"
                      className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]"
                    >
                      PIN
                    </label>
                    <div className="relative">
                      <KeyRound className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                      <input
                        id="login-pin"
                        type={showSecret ? 'text' : 'password'}
                        inputMode="numeric"
                        required
                        value={pin}
                        onChange={(e) => setPin(e.target.value)}
                        placeholder="4-digit team PIN"
                        className={`${GAME_INPUT} pl-9 pr-11`}
                      />
                      <button
                        type="button"
                        aria-label={showSecret ? 'Hide PIN' : 'Show PIN'}
                        onClick={() => setShowSecret((v) => !v)}
                        className="absolute right-2.5 top-2 rounded p-1 text-[#94A3B8] hover:text-[#00E5FF]"
                      >
                        {showSecret ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label
                      htmlFor="login-username"
                      className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]"
                    >
                      Staff Username
                    </label>
                    <input
                      id="login-username"
                      type="text"
                      required
                      autoComplete="username"
                      value={staffUser}
                      onChange={(e) => setStaffUser(e.target.value)}
                      placeholder="admin, mc, judge1, mod1..mod5"
                      className={GAME_INPUT}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="login-password"
                      className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]"
                    >
                      Password
                    </label>
                    <div className="relative">
                      <ShieldAlert className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#FF3B3B]" />
                      <input
                        id="login-password"
                        type={showSecret ? 'text' : 'password'}
                        autoComplete="current-password"
                        required
                        value={staffPassword}
                        onChange={(e) => setStaffPassword(e.target.value)}
                        placeholder="Staff password"
                        className={`${GAME_INPUT} pl-9 pr-11`}
                      />
                      <button
                        type="button"
                        aria-label={showSecret ? 'Hide Password' : 'Show Password'}
                        onClick={() => setShowSecret((v) => !v)}
                        className="absolute right-2.5 top-2 rounded p-1 text-[#94A3B8] hover:text-[#00E5FF]"
                      >
                        {showSecret ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                  </div>
                </>
              )}

              <TacticalButton
                type="submit"
                variant={mode === 'staff' ? 'accent' : 'primary'}
                size="lg"
                disabled={busy}
                className="w-full"
              >
                {busy
                  ? 'Signing in…'
                  : mode === 'staff'
                    ? 'Enter Command Deck'
                    : 'Enter Airlock Lobby'}
                <ArrowRight className="h-4 w-4" />
              </TacticalButton>
            </form>

            {mode === 'participant' && health.registration !== false && (
              <p className="mt-4 text-center text-xs text-[#94A3B8]">
                No team yet?{' '}
                <Link to="/register" className="font-semibold text-[#00E5FF] underline">
                  Register one →
                </Link>
              </p>
            )}

            {health.demo && mode === 'participant' && (
              <p className="mt-4 flex items-center gap-2 border-t border-[#243047] pt-3 text-xs font-semibold text-[#94A3B8]">
                <Info className="h-4 w-4 shrink-0 text-[#00E5FF]" />
                Showcase server active: try team T05 with PIN 1005.
              </p>
            )}
          </HudPanel>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
