import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { KeyRound, UserCheck, ShieldAlert, ArrowRight, Eye, EyeOff } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import {
  liveApi,
  liveSession,
  type ApiError,
  type StaffSessionInfo,
  type TeamSessionInfo,
} from '@/services/liveClient';

const GAME_INPUT =
  'w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/92 px-3.5 py-2.5 text-sm font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] outline-none transition focus:border-[#00E5FF]';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const wantsAdmin = (useLocation().state as { mode?: string } | null)?.mode === 'admin';
  const [mode, setMode] = useState<'participant' | 'admin'>(wantsAdmin ? 'admin' : 'participant');
  const [teamId, setTeamId] = useState('');
  const [accessCode, setAccessCode] = useState('');
  const [staffUser, setStaffUser] = useState('');
  const [staffPassword, setStaffPassword] = useState('');
  const [showSecret, setShowSecret] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hintOpen, setHintOpen] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError('');

    if (mode === 'participant') {
      const code = teamId.trim().toUpperCase();
      const pin = accessCode.trim();
      if (!code || !pin) {
        setError('Please enter both Team Code and PIN.');
        return;
      }
      setBusy(true);
      try {
        const res = await liveApi<TeamSessionInfo>('/api/login', {
          method: 'POST',
          kind: 'public',
          body: { code, pin },
        });
        liveSession.set('team', { token: res.token, team: res.team });
        playSfx('taskComplete');
        pushToast('AIRLOCK GRANTED', `Authenticated Team ${res.team.id}`, 'cyan');
        navigate('/lobby');
      } catch (err) {
        const apiErr = err as ApiError;
        setError(
          apiErr.status && apiErr.status < 502
            ? apiErr.message
            : 'Game server is unreachable. Check your connection and try again.',
        );
      } finally {
        setBusy(false);
      }
      return;
    }

    const username = staffUser.trim();
    if (!username || !staffPassword) {
      setError('Please enter both staff username and password.');
      return;
    }
    setBusy(true);
    try {
      const res = await liveApi<StaffSessionInfo>('/api/staff/login', {
        method: 'POST',
        kind: 'public',
        body: { username, password: staffPassword },
      });
      liveSession.set('staff', {
        token: res.token,
        username: res.username || username,
        role: res.role,
        zone: res.zone ?? null,
      });
      playSfx('taskComplete');
      pushToast(
        res.role === 'moderator' ? `ZONE ${res.zone ?? ''} CONSOLE` : 'COMMAND DECK ONLINE',
        `Signed in as ${res.username || username} (${res.role})`,
        'gold',
      );
      navigate(res.role === 'moderator' ? '/mod' : '/admin');
    } catch (err) {
      const apiErr = err as ApiError;
      setError(
        apiErr.status && apiErr.status < 502
          ? apiErr.message
          : 'Game server is unreachable. Check your connection and try again.',
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-lg flex-1 items-center justify-center px-4 py-12 sm:px-6">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full"
        >
          <HudPanel tone={mode === 'admin' ? 'red' : 'cyan'} className="p-6 sm:p-9">
            <div className="text-center">
              <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                Airlock Authentication
              </span>
              <h1 className="font-display game-title-stroke mt-1 text-4xl uppercase tracking-wider text-[#E2E8F0]">
                Login
              </h1>
            </div>

            <div className="mt-6 grid grid-cols-2 gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] p-1.5">
              <button
                type="button"
                onClick={() => {
                  playSfx('click');
                  setMode('participant');
                  setError('');
                  setShowSecret(false);
                }}
                className={`font-heading flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold uppercase tracking-wider transition ${
                  mode === 'participant'
                    ? 'bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]'
                    : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <UserCheck className="h-4 w-4" />
                Participant
              </button>
              <button
                type="button"
                onClick={() => {
                  playSfx('click');
                  setMode('admin');
                  setError('');
                  setShowSecret(false);
                }}
                className={`font-heading flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold uppercase tracking-wider transition ${
                  mode === 'admin'
                    ? 'bg-[#00E5FF] text-[#070A12] shadow-[0_3px_0_#0E7490]'
                    : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <ShieldAlert className="h-4 w-4" />
                Staff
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

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {mode === 'participant' ? (
                <>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      Team Code
                    </label>
                    <input
                      type="text"
                      value={teamId}
                      onChange={(e) => setTeamId(e.target.value)}
                      placeholder="Issued on registration (e.g. T01)"
                      aria-label="Team Code"
                      autoComplete="username"
                      className={GAME_INPUT}
                    />
                  </div>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      6-Digit PIN
                    </label>
                    <div className="relative">
                      <KeyRound className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                      <input
                        type={showSecret ? 'text' : 'password'}
                        value={accessCode}
                        onChange={(e) => setAccessCode(e.target.value)}
                        placeholder="Enter server-issued PIN"
                        aria-label="PIN"
                        autoComplete="current-password"
                        className={`${GAME_INPUT} pl-9 pr-10`}
                      />
                      <button
                        type="button"
                        onClick={() => setShowSecret((v) => !v)}
                        aria-label={showSecret ? 'Hide PIN' : 'Show PIN'}
                        className="absolute right-3 top-2.5 text-[#94A3B8] hover:text-[#22D3EE]"
                      >
                        {showSecret ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      Staff Username
                    </label>
                    <input
                      type="text"
                      value={staffUser}
                      onChange={(e) => setStaffUser(e.target.value)}
                      placeholder="admin, mod1–mod5, mc, judge1"
                      aria-label="Staff username"
                      autoComplete="username"
                      className={GAME_INPUT}
                    />
                  </div>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      Staff Password
                    </label>
                    <div className="relative">
                      <ShieldAlert className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#FF3B3B]" />
                      <input
                        type={showSecret ? 'text' : 'password'}
                        value={staffPassword}
                        onChange={(e) => setStaffPassword(e.target.value)}
                        placeholder="Enter organizer password"
                        aria-label="Staff password"
                        autoComplete="current-password"
                        className={`${GAME_INPUT} pl-9 pr-10 focus:border-[#FF3B3B]`}
                      />
                      <button
                        type="button"
                        onClick={() => setShowSecret((v) => !v)}
                        aria-label={showSecret ? 'Hide password' : 'Show password'}
                        className="absolute right-3 top-2.5 text-[#94A3B8] hover:text-[#FF6B6B]"
                      >
                        {showSecret ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                  </div>
                </>
              )}

              <TacticalButton
                type="submit"
                variant={mode === 'participant' ? 'primary' : 'accent'}
                size="lg"
                className="w-full"
                disabled={busy}
              >
                {busy
                  ? 'Authenticating...'
                  : mode === 'participant'
                    ? 'Login to Zone'
                    : 'Enter Staff Command'}
                <ArrowRight className="h-4 w-4" />
              </TacticalButton>
            </form>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-2 text-xs text-[#94A3B8]">
              <button
                type="button"
                onClick={() => setHintOpen((p) => !p)}
                className="hover:text-[#00E5FF]"
              >
                Forgot PIN?
              </button>
              <Link to="/register" className="font-bold text-[#00E5FF] hover:underline">
                New Squad? Register →
              </Link>
            </div>

            {hintOpen && (
              <p className="mt-2 rounded-lg border border-[#243047] bg-[#151C2B] px-3 py-2 text-xs text-[#94A3B8]">
                Your Team Code and 6-digit PIN were issued by the server on registration. Ask an
                organizer at the check-in desk if you misplaced your credentials.
              </p>
            )}
          </HudPanel>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
