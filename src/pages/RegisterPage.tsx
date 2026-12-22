import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { CheckCircle2, ArrowRight, Users, Building2, Phone, Mail, Check } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { Team, ZoneId } from '@/types';

const GAME_INPUT =
  'w-full rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/92 px-3.5 py-2.5 text-sm font-semibold text-[#E2E8F0] ring-1 ring-inset ring-[#324261] outline-none transition focus:border-[#00E5FF] focus:ring-[#00E5FF]/40';

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { teams, registerTeam } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [teamName, setTeamName] = useState('');
  const [p1Name, setP1Name] = useState('');
  const [p1Email, setP1Email] = useState('');
  const [p2Name, setP2Name] = useState('');
  const [p2Email, setP2Email] = useState('');
  const [college, setCollege] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [preferredZone, setPreferredZone] = useState<ZoneId>('E');
  const [agreedFairPlay, setAgreedFairPlay] = useState(true);
  const [error, setError] = useState('');
  const [createdTeam, setCreatedTeam] = useState<Team | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!teamName.trim() || !p1Name.trim() || !p2Name.trim() || !college.trim()) {
      setError('Please complete Team Name, both Participant Names, and College / Institution.');
      return;
    }
    if (!p1Email.includes('@') || !p2Email.includes('@')) {
      setError('Please enter valid email addresses for both squad members.');
      return;
    }
    if (p1Name.trim().toLowerCase() === p2Name.trim().toLowerCase()) {
      setError('Participant 1 and Participant 2 must be two distinct members.');
      return;
    }
    if (contactPhone.trim().length < 7) {
      setError('Please provide a valid contact phone number.');
      return;
    }
    if (!agreedFairPlay) {
      setError('Please accept the Fair-Play Isolation & Sandboxed Code Pact.');
      return;
    }

    const team = registerTeam({
      teamName,
      p1Name,
      p1Email,
      p2Name,
      p2Email,
      college,
      contactPhone,
      preferredZone,
    });
    playSfx('taskComplete');
    pushToast('SQUAD ENROLLED!', `Assigned ID ${team.id} in Zone ${team.zone}`, 'success');
    setCreatedTeam(team);
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-xl flex-1 items-center justify-center px-4 py-10 sm:px-6">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full"
        >
          <HudPanel tone="cyan" className="p-6 sm:p-8">
            {!createdTeam ? (
              <>
                <div className="text-center">
                  <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#00E5FF]">
                    Screen 02 · Squad Enrollment
                  </span>
                  <h1 className="font-display game-title-stroke mt-1 text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
                    Team Registration
                  </h1>
                  <p className="mt-1.5 text-xs font-medium text-[#94A3B8] sm:text-sm">
                    Register your two-member team for the 5-round technical event
                  </p>
                </div>

                {error && (
                  <div className="mt-4 rounded-xl border-2 border-[#FF3B3B] bg-[#FF3B3B]/15 px-3.5 py-2.5 text-xs font-semibold text-[#FF8A8A]">
                    {error}
                  </div>
                )}

                <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="sm:col-span-2">
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Team Name
                      </label>
                      <input
                        type="text"
                        value={teamName}
                        onChange={(e) => setTeamName(e.target.value)}
                        placeholder="e.g. ByteBandits"
                        className={GAME_INPUT}
                      />
                    </div>

                    <div>
                      <label className="font-heading mb-1 block text-xs font-bold uppercase tracking-wider text-[#94A3B8]">
                        Preferred Zone
                      </label>
                      <select
                        value={preferredZone}
                        onChange={(e) => {
                          playSfx('click');
                          setPreferredZone(e.target.value as ZoneId);
                        }}
                        className={GAME_INPUT}
                      >
                        {(['A', 'B', 'C', 'D', 'E'] as ZoneId[]).map((z) => {
                          const count = teams.filter((t) => t.zone === z).length;
                          return (
                            <option key={z} value={z}>
                              Zone {z} ({count}/12)
                            </option>
                          );
                        })}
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
                        value={p1Name}
                        onChange={(e) => setP1Name(e.target.value)}
                        placeholder="Participant 1 Name"
                        className={GAME_INPUT}
                      />
                      <div className="relative">
                        <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="email"
                          value={p1Email}
                          onChange={(e) => setP1Email(e.target.value)}
                          placeholder="p1@example.com"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Participant 2 */}
                  <div className="rounded-xl border-2 border-[#070A12] bg-[#0E1424]/85 p-3.5 ring-1 ring-inset ring-[#243047]">
                    <div className="font-heading mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#00E5FF]">
                      <Users className="h-3.5 w-3.5" />
                      Participant 2 (Co-Pilot)
                    </div>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        type="text"
                        value={p2Name}
                        onChange={(e) => setP2Name(e.target.value)}
                        placeholder="Participant 2 Name"
                        className={GAME_INPUT}
                      />
                      <div className="relative">
                        <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                        <input
                          type="email"
                          value={p2Email}
                          onChange={(e) => setP2Email(e.target.value)}
                          placeholder="p2@example.com"
                          className={`${GAME_INPUT} pl-9`}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="relative">
                      <Building2 className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                      <input
                        type="text"
                        value={college}
                        onChange={(e) => setCollege(e.target.value)}
                        placeholder="College / Institution"
                        className={`${GAME_INPUT} pl-9`}
                      />
                    </div>
                    <div className="relative">
                      <Phone className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
                      <input
                        type="tel"
                        value={contactPhone}
                        onChange={(e) => setContactPhone(e.target.value)}
                        placeholder="Phone (555-0100)"
                        className={`${GAME_INPUT} pl-9`}
                      />
                    </div>
                  </div>

                  {/* Custom Game Checkbox */}
                  <button
                    type="button"
                    onClick={() => {
                      playSfx('click');
                      setAgreedFairPlay((v) => !v);
                    }}
                    className="flex w-full items-center gap-3 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A]/85 px-3.5 py-2.5 text-left text-xs text-[#94A3B8] ring-1 ring-inset ring-[#243047]"
                  >
                    <span
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border-2 border-[#070A12] transition ${
                        agreedFairPlay
                          ? 'bg-[#00E5FF] text-[#070A12]'
                          : 'bg-[#151C2B] text-transparent'
                      }`}
                    >
                      <Check className="h-3.5 w-3.5 stroke-[3]" />
                    </span>
                    <span>
                      We accept the fair-play protocol (approved reversible sabotage only, no
                      cross-zone tampering).
                    </span>
                  </button>

                  <TacticalButton type="submit" variant="primary" size="lg" className="w-full">
                    Register Team
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>

                  <div className="flex items-center justify-between pt-1 text-xs text-[#94A3B8]">
                    <span>Already registered?</span>
                    <Link to="/login" className="font-bold text-[#00E5FF] hover:underline">
                      Proceed to Login →
                    </Link>
                  </div>
                </form>
              </>
            ) : (
              <div className="py-4 text-center">
                <div className="flex justify-center">
                  <CrewmateSprite variant="cyan" pose="winner" className="h-28 w-24" />
                </div>
                <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-emerald-400/50 bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  {DEMO_MODE ? 'Demo Registration Confirmed' : 'Registration Confirmed'}
                </div>
                <h2 className="font-display mt-2 text-3xl uppercase tracking-wide text-[#E2E8F0]">
                  Welcome, {createdTeam.name}
                </h2>
                <p className="mt-1.5 text-xs text-[#94A3B8]">
                  Your squad has been enrolled in Zone {createdTeam.zone}. Save your
                  credentials below. They are stored in this browser only:
                </p>

                <div className="mt-5 grid grid-cols-2 gap-3 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] p-4 text-left ring-1 ring-inset ring-[#324261]">
                  <div>
                    <div className="text-[10px] font-bold uppercase tracking-wider text-[#94A3B8]">
                      Assigned Team ID
                    </div>
                    <div className="font-mono mt-0.5 text-xl font-bold text-[#00E5FF]">
                      {createdTeam.id}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase tracking-wider text-[#94A3B8]">
                      Access Code
                    </div>
                    <div className="font-mono mt-0.5 text-xl font-bold text-[#FF3B3B]">
                      {createdTeam.accessCode}
                    </div>
                  </div>
                </div>

                <div className="mt-6 flex flex-wrap justify-center gap-3">
                  <TacticalButton
                    variant="primary"
                    size="md"
                    onClick={() => navigate('/lobby')}
                  >
                    Enter Zone {createdTeam.zone} Lobby
                    <ArrowRight className="h-4 w-4" />
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="md"
                    onClick={() => setCreatedTeam(null)}
                  >
                    Register Another Team
                  </TacticalButton>
                </div>
              </div>
            )}
          </HudPanel>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
