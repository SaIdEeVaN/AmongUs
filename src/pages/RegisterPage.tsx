import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { CheckCircle2, ArrowRight, Users, Building2, Phone, Mail, Check, KeyRound } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api, session } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

const GAME_INPUT =
  'w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/92 px-3.5 py-2.5 text-sm font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] outline-none transition focus:border-[#00E5FF] focus:ring-[#00E5FF]/40';

interface RegisterResult {
  token: string;
  pin: string;
  zone?: number | null;
  zone_name?: string | null;
  team: {
    id: string;
    name: string;
    zone?: number | null;
    tier?: string;
  };
}

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { health } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [code, setCode] = useState('');
  const [teamName, setTeamName] = useState('');
  const [tier, setTier] = useState<'beginner' | 'intermediate' | 'advanced' | ''>('');
  const [p1Name, setP1Name] = useState('');
  const [p1Email, setP1Email] = useState('');
  const [p2Name, setP2Name] = useState('');
  const [p2Email, setP2Email] = useState('');
  const [college, setCollege] = useState('');
  const [phone, setPhone] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState<RegisterResult | null>(null);

  const open = health.registration !== false;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || !open) return;
    setError('');

    if (!teamName.trim() || !tier || !p1Name.trim() || !p2Name.trim()) {
      setError('Complete Team Name, Skill Tier, and both Participant Names.');
      return;
    }
    if (![p1Email, p2Email, phone].some((v) => v.trim())) {
      setError('Enter at least one contact email address or phone number.');
      return;
    }
    if (!consent) {
      setError('Please accept the Fair-Play Protocol & Sandboxed Code Pact.');
      return;
    }

    setBusy(true);
    try {
      const r = await api<RegisterResult>('/api/register', {
        method: 'POST',
        kind: 'login',
        body: {
          name: teamName.trim(),
          tier,
          members: [p1Name.trim(), p2Name.trim()],
          emails: [p1Email.trim(), p2Email.trim()].filter(Boolean),
          phone: phone.trim(),
          code: code.trim(),
          college: college.trim(),
          consent,
        },
      });
      setDone(r);
      window.scrollTo({ top: 0, behavior: 'instant' });
      playSfx('taskComplete');
      pushToast(
        'SQUAD ENROLLED!',
        `Assigned Team ${r.team.id}${r.zone ? ` · Zone ${r.zone}` : ''}`,
        'success',
      );
    } catch (err: any) {
      playSfx('err');
      setError(err?.message || 'Registration failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleEnterLobby = () => {
    if (!done) return;
    session.set('team', { token: done.token, team: done.team });
    navigate('/lobby');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-xl flex-1 items-center justify-center px-4 py-10 sm:px-6">
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="w-full">
          <HudPanel tone="cyan" className="p-6 sm:p-8">
            {done ? (
              <div className="flex flex-col items-center text-center" aria-live="polite">
                <CrewmateSprite
                  variant={teamSuitColor(done.team.id)}
                  pose="winner"
                  className="h-32 w-28"
                />
                <span className="font-heading mt-2 inline-flex items-center gap-1.5 rounded-full border border-emerald-400/50 bg-emerald-950/70 px-3.5 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Registration Confirmed
                </span>
                <h1 className="font-display game-title-stroke mt-3 text-4xl uppercase tracking-wider text-white">
                  Welcome, {done.team.name}
                </h1>
                <p className="mt-2 max-w-md text-xs text-[#94A3B8] sm:text-sm">
                  {done.zone
                    ? `Your squad is assigned to Zone ${done.zone}${done.zone_name ? ` (${done.zone_name})` : ''}.`
                    : 'Zones are assigned by organizers before Round 1 to balance skill tiers across every room.'}{' '}
                  Save your team code and 4-digit PIN right now — you need both to sign in again.
                </p>

                <dl className="mt-5 grid w-full grid-cols-2 gap-px overflow-hidden rounded-xl border-2 border-[#070A12] bg-[#243047]">
                  <div className="bg-[#0B0F1A] p-4 text-left">
                    <dt className="text-[11px] font-bold uppercase tracking-wider text-[#94A3B8]">
                      Team Code
                    </dt>
                    <dd className="mt-1 font-mono text-2xl font-extrabold text-[#00E5FF]">
                      {done.team.id}
                    </dd>
                  </div>
                  <div className="bg-[#0B0F1A] p-4 text-left">
                    <dt className="text-[11px] font-bold uppercase tracking-wider text-[#94A3B8]">
                      One-Time PIN
                    </dt>
                    <dd className="mt-1 font-mono text-2xl font-extrabold tracking-[0.2em] text-[#FF3B3B]">
                      {done.pin}
                    </dd>
                  </div>
                </dl>

                <div className="mt-6 flex w-full flex-col gap-2.5">
                  <TacticalButton variant="primary" size="lg" className="w-full" onClick={handleEnterLobby}>
                    Enter the Lobby
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    className="w-full"
                    onClick={() => {
                      setDone(null);
                      setCode('');
                      setTeamName('');
                      setTier('');
                      setP1Name('');
                      setP1Email('');
                      setP2Name('');
                      setP2Email('');
                      setCollege('');
                      setPhone('');
                      setConsent(false);
                    }}
                  >
                    Register Another Team
                  </TacticalButton>
                </div>
              </div>
            ) : (
              <>
                <div className="text-center">
                  <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                    Screen 02 · Squad Enrollment
                  </span>
                  <h1 className="font-display game-title-stroke mt-1 text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                    Team Registration
                  </h1>
                  <p className="mt-1.5 text-xs font-medium text-[#94A3B8] sm:text-sm">
                    Two players per team. Include at least one email address or phone number.
                  </p>
                </div>

                {!open && (
                  <div
                    role="status"
                    className="mt-4 rounded-xl border-2 border-amber-500/60 bg-[#3A2C08]/85 px-4 py-3 text-xs font-bold text-amber-200"
                  >
                    Registration is closed. If your team is already enrolled,{' '}
                    <Link to="/login" className="underline">
                      sign in
                    </Link>{' '}
                    with your Team Code and PIN.
                  </div>
                )}

                {error && (
                  <div
                    role="alert"
                    className="mt-4 rounded-xl border-2 border-[#FF3B3B] bg-[#FF3B3B]/15 px-3.5 py-2.5 text-xs font-semibold text-[#FF8A8A]"
                  >
                    {error}
                  </div>
                )}

                <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
                  {health.registration_code && (
                    <div>
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Event Invitation Code
                      </label>
                      <div className="relative">
                        <KeyRound className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#00E5FF]" />
                        <input
                          type="text"
                          required
                          autoComplete="off"
                          maxLength={40}
                          value={code}
                          onChange={(e) => setCode(e.target.value)}
                          placeholder="From your organizers"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  )}

                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="sm:col-span-2">
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Team Name
                      </label>
                      <input
                        type="text"
                        required
                        minLength={2}
                        maxLength={40}
                        value={teamName}
                        onChange={(e) => setTeamName(e.target.value)}
                        placeholder="e.g. ByteBandits"
                        className={GAME_INPUT}
                      />
                    </div>

                    <div>
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Skill Tier
                      </label>
                      <select
                        required
                        value={tier}
                        onChange={(e) => {
                          playSfx('click');
                          setTier(e.target.value as 'beginner' | 'intermediate' | 'advanced');
                        }}
                        className={GAME_INPUT}
                      >
                        <option value="" disabled>
                          Choose…
                        </option>
                        <option value="beginner">Beginner</option>
                        <option value="intermediate">Intermediate</option>
                        <option value="advanced">Advanced</option>
                      </select>
                    </div>
                  </div>

                  {/* Participant 1 */}
                  <div className="rounded-xl border-2 border-[#070A12] bg-[#0E1424]/85 p-3.5 ring-1 ring-inset ring-[#243047]">
                    <div className="font-heading mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#00E5FF]">
                      <Users className="h-3.5 w-3.5" />
                      Participant 1 (Squad Lead)
                    </div>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        type="text"
                        required
                        maxLength={40}
                        aria-label="Participant 1 (squad lead) name"
                        value={p1Name}
                        onChange={(e) => setP1Name(e.target.value)}
                        placeholder="Name"
                        className={GAME_INPUT}
                      />
                      <div className="relative">
                        <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="email"
                          maxLength={120}
                          aria-label="Participant 1 (squad lead) e-mail"
                          value={p1Email}
                          onChange={(e) => setP1Email(e.target.value)}
                          placeholder="name@college.edu"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Participant 2 */}
                  <div className="rounded-xl border-2 border-[#070A12] bg-[#0E1424]/85 p-3.5 ring-1 ring-inset ring-[#243047]">
                    <div className="font-heading mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#FF6B6B]">
                      <Users className="h-3.5 w-3.5" />
                      Participant 2 (Co-Pilot)
                    </div>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        type="text"
                        required
                        maxLength={40}
                        aria-label="Participant 2 (co-pilot) name"
                        value={p2Name}
                        onChange={(e) => setP2Name(e.target.value)}
                        placeholder="Name"
                        className={GAME_INPUT}
                      />
                      <div className="relative">
                        <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="email"
                          maxLength={120}
                          aria-label="Participant 2 (co-pilot) e-mail"
                          value={p2Email}
                          onChange={(e) => setP2Email(e.target.value)}
                          placeholder="name@college.edu"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        College (Optional)
                      </label>
                      <div className="relative">
                        <Building2 className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="text"
                          maxLength={60}
                          value={college}
                          onChange={(e) => setCollege(e.target.value)}
                          placeholder="College or institution"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>

                    <div>
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Contact Phone
                      </label>
                      <div className="relative">
                        <Phone className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="tel"
                          inputMode="tel"
                          autoComplete="tel"
                          maxLength={20}
                          value={phone}
                          onChange={(e) => setPhone(e.target.value)}
                          placeholder="+91 98765 43210"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Game-Styled Fair Play Consent */}
                  <button
                    type="button"
                    role="checkbox"
                    aria-checked={consent}
                    onClick={() => {
                      playSfx('click');
                      setConsent((v) => !v);
                    }}
                    className="flex w-full items-start gap-3 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/85 p-3 text-left text-xs text-[#94A3B8] ring-1 ring-inset ring-[#243047]"
                  >
                    <span
                      className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border-2 ${
                        consent
                          ? 'border-[#00E5FF] bg-[#00E5FF] text-[#070A12]'
                          : 'border-[#324261] bg-[#151C2B]'
                      }`}
                    >
                      {consent && <Check className="h-3.5 w-3.5 stroke-[3]" />}
                    </span>
                    <span>
                      We have read the rules and agree to fair play. Zones are assigned automatically
                      by skill tier, and we will only use approved reversible sabotage within our zone.
                    </span>
                  </button>

                  <TacticalButton
                    type="submit"
                    variant="primary"
                    size="lg"
                    disabled={busy || !open}
                    className="w-full"
                  >
                    {busy ? 'Registering Squad…' : 'Register Team'}
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                </form>

                <p className="mt-4 text-center text-xs text-[#94A3B8]">
                  Already registered?{' '}
                  <Link to="/login" className="font-semibold text-[#00E5FF] underline">
                    Team login →
                  </Link>
                </p>
              </>
            )}
          </HudPanel>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
