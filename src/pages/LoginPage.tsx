import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { KeyRound, UserCheck, ShieldAlert, ArrowRight, Sparkles } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';

const GAME_INPUT =
  'w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/92 px-3.5 py-2.5 text-sm font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] outline-none transition focus:border-[#00E5FF]';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { loginParticipant, loginAdmin } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const wantsAdmin = (useLocation().state as { mode?: string } | null)?.mode === 'admin';
  const [mode, setMode] = useState<'participant' | 'admin'>(wantsAdmin ? 'admin' : 'participant');
  const [teamId, setTeamId] = useState(DEMO_MODE ? 'A01' : '');
  const [accessCode, setAccessCode] = useState(DEMO_MODE ? 'AMONG-A01' : '');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPasscode, setAdminPasscode] = useState(DEMO_MODE ? 'ADMIN-2026' : '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hintOpen, setHintOpen] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (mode === 'participant') {
      if (!teamId.trim() || !accessCode.trim()) {
        setError('Please enter both Team ID and Access Code.');
        return;
      }
      const res = loginParticipant(teamId, accessCode);
      if (!res.ok) {
        setError(res.error || 'Authentication failed.');
        return;
      }
      playSfx('taskComplete');
      pushToast('AIRLOCK GRANTED', `Authenticated Team ${teamId.toUpperCase()}`, 'cyan');
      navigate('/lobby');
      return;
    }

    if (!adminPasscode || (!DEMO_MODE && !adminEmail.trim())) {
      setError(DEMO_MODE ? 'Please enter the passcode.' : 'Please enter your email and password.');
      return;
    }
    setBusy(true);
    const res = await loginAdmin(adminPasscode, adminEmail);
    setBusy(false);
    if (!res.ok) {
      setError(res.error || 'Admin verification failed.');
      return;
    }
    playSfx('taskComplete');
    pushToast('COMMAND DECK ONLINE', 'Organizer access verified', 'gold');
    navigate('/admin');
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
                Screen 03 · Airlock Authentication
              </span>
              <h1 className="font-display game-title-stroke mt-1 text-4xl uppercase tracking-wider text-[#E2E8F0]">
                Login
              </h1>
            </div>

            {/* Participant | Admin Game Toggle */}
            <div className="mt-6 grid grid-cols-2 gap-1.5 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] p-1.5">
              <button
                type="button"
                onClick={() => {
                  playSfx('click');
                  setMode('participant');
                  setError('');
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
                }}
                className={`font-heading flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-bold uppercase tracking-wider transition ${
                  mode === 'admin'
                    ? 'bg-[#00E5FF] text-[#070A12] shadow-[0_3px_0_#0E7490]'
                    : 'text-[#94A3B8] hover:text-[#E2E8F0]'
                }`}
              >
                <ShieldAlert className="h-4 w-4" />
                Admin
              </button>
            </div>

            {error && (
              <div className="mt-4 rounded-xl border-2 border-[#FF3B3B] bg-[#FF3B3B]/15 px-3.5 py-2.5 text-xs font-semibold text-[#FF8A8A]">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {mode === 'participant' ? (
                <>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      Team ID
                    </label>
                    <input
                      type="text"
                      value={teamId}
                      onChange={(e) => setTeamId(e.target.value)}
                      placeholder="e.g. A01"
                      aria-label="Team ID"
                      autoComplete="username"
                      className={GAME_INPUT}
                    />
                  </div>
                  <div>
                    <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                      Access Code
                    </label>
                    <div className="relative">
                      <KeyRound className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                      <input
                        type="password"
                        value={accessCode}
                        onChange={(e) => setAccessCode(e.target.value)}
                        placeholder="From your registration"
                        aria-label="Access code"
                        autoComplete="current-password"
                        className={`${GAME_INPUT} pl-9`}
                      />
                    </div>
                  </div>
                </>
              ) : (
                <div>
                  {!DEMO_MODE && (
                    <div className="mb-4">
                      <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Organizer Email
                      </label>
                      <input
                        type="email"
                        value={adminEmail}
                        onChange={(e) => setAdminEmail(e.target.value)}
                        placeholder="you@example.com"
                        aria-label="Organizer email"
                        autoComplete="username"
                        className={GAME_INPUT}
                      />
                    </div>
                  )}
                  <label className="font-heading mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                    {DEMO_MODE ? 'Organizer Command Passcode' : 'Organizer Password'}
                  </label>
                  <div className="relative">
                    <ShieldAlert className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#FF3B3B]" />
                    <input
                      type="password"
                      value={adminPasscode}
                      onChange={(e) => setAdminPasscode(e.target.value)}
                      placeholder={DEMO_MODE ? 'ADMIN-2026' : 'Password'}
                      aria-label="Organizer passcode"
                      autoComplete="current-password"
                      className={`${GAME_INPUT} pl-9 focus:border-[#FF3B3B]`}
                    />
                  </div>
                </div>
              )}

              <TacticalButton
                type="submit"
                variant={mode === 'participant' ? 'primary' : 'accent'}
                size="lg"
                className="w-full"
                disabled={busy}
              >
                {mode === 'participant' ? 'Login to Zone' : 'Enter Admin Command'}
                <ArrowRight className="h-4 w-4" />
              </TacticalButton>
            </form>

            {/* Demo Quick-Fill Credentials */}
            {DEMO_MODE && (
              <div className="mt-6 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/85 p-3.5 ring-1 ring-inset ring-[#243047]">
                <div className="font-heading mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#00E5FF]">
                  <Sparkles className="h-3.5 w-3.5" />
                  One-Click Demo Credentials
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      playSfx('click');
                      setMode('participant');
                      setTeamId('A01');
                      setAccessCode('AMONG-A01');
                      setError('');
                    }}
                    className="rounded-lg border border-[#00E5FF]/50 bg-[#00E5FF]/15 px-2.5 py-1 text-xs font-bold text-[#00E5FF] hover:bg-[#00E5FF]/25"
                  >
                    Team A01
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      playSfx('click');
                      setMode('participant');
                      setTeamId('A04');
                      setAccessCode('AMONG-A04');
                      setError('');
                    }}
                    className="rounded-lg border border-[#00E5FF]/50 bg-[#00E5FF]/15 px-2.5 py-1 text-xs font-bold text-[#00E5FF] hover:bg-[#00E5FF]/25"
                  >
                    Team A04
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      playSfx('click');
                      setMode('admin');
                      setAdminPasscode('ADMIN-2026');
                      setError('');
                    }}
                    className="rounded-lg border border-amber-400/50 bg-amber-500/15 px-2.5 py-1 text-xs font-bold text-amber-300 hover:bg-amber-500/25"
                  >
                    Admin (ADMIN-2026)
                  </button>
                </div>
              </div>
            )}

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-[#94A3B8]">
              <button
                type="button"
                onClick={() => setHintOpen((p) => !p)}
                className="hover:text-[#00E5FF]"
              >
                Forgot Access Code?
              </button>
              <Link to="/register" className="font-bold text-[#00E5FF] hover:underline">
                New Squad? Register →
              </Link>
            </div>

            {hintOpen && (
              <p className="mt-2 rounded-lg border border-[#243047] bg-[#151C2B] px-3 py-2 text-xs text-[#94A3B8]">
                {DEMO_MODE ? (
                  <>
                    In demo mode, every team access code follows{' '}
                    <code className="font-mono text-[#00E5FF]">AMONG-&lt;TEAM_ID&gt;</code> (or enter{' '}
                    <code className="font-mono text-[#00E5FF]">DEMO</code>).
                  </>
                ) : (
                  'Your access code was shown once, after you registered. Ask an organizer for help.'
                )}
              </p>
            )}
          </HudPanel>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
