import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Users,
  User,
  GraduationCap,
  Mail,
  Phone,
  ChevronRight,
  Check,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Loader2,
  KeyRound,
  type LucideIcon,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { apiUrl, liveSession } from '@/services/liveClient';
import battleCardFrame from '@/assets/register/battle-card-frame.webp';
import regRedCrewmate from '@/assets/register/reg-red-crewmate.webp';
import regCyanCrewmate from '@/assets/register/reg-cyan-crewmate.webp';
import './registerBattleCard.css';

interface RegistrationResponse {
  token: string;
  team: { id: string; name: string; zone?: number | null };
  pin: string;
  zone?: number | null;
  zone_name?: string | null;
}

interface HealthInfo {
  registration?: boolean;
  registration_code?: boolean;
}

interface FieldErrors {
  teamName?: string;
  member1?: string;
  college1?: string;
  member2?: string;
  college2?: string;
  email?: string;
  phone?: string;
  code?: string;
  consent?: string;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const useIsDesktop = (): boolean => {
  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.matchMedia('(min-width: 1024px)').matches : true,
  );
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1024px)');
    const onChange = (e: MediaQueryListEvent) => setIsDesktop(e.matches);
    setIsDesktop(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return isDesktop;
};

interface TerminalFieldProps {
  id: string;
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  icon: LucideIcon;
  accent?: 'neutral' | 'red' | 'cyan';
  type?: 'text' | 'email' | 'tel';
  inputMode?: React.HTMLAttributes<HTMLInputElement>['inputMode'];
  autoComplete?: string;
  maxLength?: number;
  error?: string;
}

const TerminalField: React.FC<TerminalFieldProps> = ({
  id,
  label,
  placeholder,
  value,
  onChange,
  icon: Icon,
  accent = 'neutral',
  type = 'text',
  inputMode,
  autoComplete,
  maxLength,
  error,
}) => {
  const labelColor =
    accent === 'red'
      ? 'text-[#FCA5A5]'
      : accent === 'cyan'
        ? 'text-[#A5F3FC]'
        : 'text-[#E2E8F0]';
  const dotColor =
    accent === 'red' ? '#FF4D4D' : accent === 'cyan' ? '#22D3EE' : '#67E8F9';
  const starColor =
    accent === 'cyan' ? 'text-[#22D3EE]' : 'text-[#FF4747]';

  return (
    <div className="min-w-0">
      <label
        htmlFor={id}
        className={`font-heading mb-0.5 block truncate text-[9.5px] font-bold uppercase tracking-[0.09em] sm:text-[10px] ${labelColor}`}
      >
        {label} <span className={starColor}>*</span>
      </label>
      <div
        data-invalid={error ? 'true' : undefined}
        className={`bc-term-shell bc-term-shell-${accent}`}
      >
        <div className="bc-term-inner">
          <span aria-hidden="true" className="bc-term-icon">
            <Icon strokeWidth={2.1} className="h-3.5 w-3.5" />
          </span>
          <input
            id={id}
            type={type}
            inputMode={inputMode}
            autoComplete={autoComplete}
            maxLength={maxLength}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder={placeholder}
            aria-invalid={!!error}
            aria-describedby={error ? `${id}-err` : undefined}
            className="bc-term-input"
          />
          <span
            aria-hidden="true"
            className="bc-term-pulse-dot"
            style={{ backgroundColor: dotColor, boxShadow: `0 0 6px ${dotColor}` }}
          />
        </div>
      </div>
      {error && (
        <p id={`${id}-err`} role="alert" className="bc-err-tag">
          <AlertCircle className="h-2.5 w-2.5 shrink-0" />
          <span className="truncate">{error}</span>
        </p>
      )}
    </div>
  );
};

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { playSfx } = useSound();
  const { pushToast } = useToast();
  const isDesktop = useIsDesktop();

  const [teamName, setTeamName] = useState('');
  const [member1, setMember1] = useState('');
  const [college1, setCollege1] = useState('');
  const [member2, setMember2] = useState('');
  const [college2, setCollege2] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [consent, setConsent] = useState(true);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [busy, setBusy] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formNotice, setFormNotice] = useState<{
    tone: 'error' | 'pending' | 'closed';
    text: string;
  } | null>(null);
  const [confirmed, setConfirmed] = useState<RegistrationResponse | null>(null);

  // Check live backend registration status on mount (never mocks success if offline)
  useEffect(() => {
    const controller = new AbortController();
    fetch(apiUrl('/api/health'), { cache: 'no-store', signal: controller.signal })
      .then(async (res) => {
        const ct = res.headers.get('content-type') || '';
        if (!res.ok || !ct.includes('application/json')) throw new Error('unavailable');
        const data = (await res.json()) as HealthInfo & { ok?: boolean };
        if (data.ok !== true || typeof data.registration !== 'boolean') {
          throw new Error('unavailable');
        }
        setHealth(data);
        setBackendStatus('online');
        if (data.registration === false) {
          setFormNotice({
            tone: 'closed',
            text: 'Registration is closed. If your team is already registered, sign in with your team code and PIN.',
          });
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setBackendStatus('offline');
        }
      });
    return () => controller.abort();
  }, []);

  const registrationClosed = backendStatus === 'online' && health?.registration === false;
  const requiresInviteCode = backendStatus === 'online' && !!health?.registration_code;

  const normalizePhone = (raw: string): string =>
    raw.trim().replace(/[^\d+]/g, '').replace(/(?!^)\+/g, '');

  const validate = (): FieldErrors => {
    const errs: FieldErrors = {};
    const name = teamName.trim();
    const m1 = member1.trim();
    const c1 = college1.trim();
    const m2 = member2.trim();
    const c2 = college2.trim();
    const mail = email.trim();
    const digits = normalizePhone(phone).replace(/\+/g, '');

    if (name.length < 2 || name.length > 40) {
      errs.teamName = '2–40 chars required';
    }
    if (!m1 || m1.length > 40) {
      errs.member1 = 'Enter full name';
    }
    if (c1.length < 2 || c1.length > 100) {
      errs.college1 = 'Enter college name';
    }
    if (!m2 || m2.length > 40) {
      errs.member2 = 'Enter full name';
    } else if (m1 && m1.toLowerCase() === m2.toLowerCase()) {
      errs.member2 = 'Must be distinct';
    }
    if (c2.length < 2 || c2.length > 100) {
      errs.college2 = 'Enter college name';
    }
    if (!mail || !EMAIL_RE.test(mail) || mail.length > 120) {
      errs.email = 'Enter valid email';
    }
    // Matches server/amongus/lobby.py phone check (7 to 15 digits)
    if (!/^\d{7,15}$/.test(digits)) {
      errs.phone = 'Enter 7–15 digit number';
    }
    if (requiresInviteCode && !inviteCode.trim()) {
      errs.code = 'Invite code required';
    }
    if (!consent) {
      errs.consent = 'Accept fair-play protocol to register.';
    }
    return errs;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || registrationClosed) return;

    setFormNotice(null);
    const errs = validate();
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) {
      playSfx('click');
      return;
    }

    setBusy(true);
    try {
      const c1 = college1.trim();
      const c2 = college2.trim();
      // Do NOT silently discard per-member colleges or mobile number, and do NOT fabricate `tier`.
      // Backend compatibility changes required in server/amongus/lobby.py & db.py are reported separately.
      const payload: Record<string, unknown> = {
        name: teamName.trim(),
        members: [member1.trim(), member2.trim()],
        colleges: [c1, c2],
        college: c1.toLowerCase() === c2.toLowerCase() ? c1 : `${c1} / ${c2}`,
        emails: [email.trim().toLowerCase()],
        phone: normalizePhone(phone),
        consent,
      };
      if (requiresInviteCode) {
        payload.code = inviteCode.trim();
      }

      const res = await fetch(apiUrl('/api/register'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const ct = res.headers.get('content-type') || '';
      if (!ct.includes('application/json')) {
        setBackendStatus('offline');
        setFormNotice({
          tone: 'pending',
          text: 'Backend /api/register is not connected here. No fake team code or credentials were generated.',
        });
        return;
      }

      const body = (await res.json()) as Partial<RegistrationResponse> & { error?: string };
      if (!res.ok) {
        const retryAfter = res.headers.get('retry-after');
        const message = body.error || `Registration failed (HTTP ${res.status}).`;
        setFormNotice({
          tone: 'error',
          text:
            res.status === 429 && retryAfter
              ? `${message} Try again in ${retryAfter}s.`
              : message,
        });
        return;
      }

      if (!body.token || !body.team?.id || !body.pin) {
        setFormNotice({
          tone: 'error',
          text: 'Server returned an incomplete registration response. Please try again.',
        });
        return;
      }

      // Persist the server-issued team session immediately so even if the user navigates
      // via the top nav strip or refreshes, they stay authenticated as their new team.
      liveSession.set('team', { token: body.token, team: body.team });
      setConfirmed(body as RegistrationResponse);
      setTeamName('');
      setMember1('');
      setCollege1('');
      setMember2('');
      setCollege2('');
      setEmail('');
      setPhone('');
      setInviteCode('');
      setFieldErrors({});
      playSfx('taskComplete');
      pushToast('CREW REGISTERED', `Confirmed team code ${body.team.id}`, 'success');
    } catch {
      setBackendStatus('offline');
      setFormNotice({
        tone: 'pending',
        text: 'Backend /api/register is unreachable — submission pending server integration. No credentials generated.',
      });
    } finally {
      setBusy(false);
    }
  };

  const enterLobby = () => {
    if (!confirmed) return;
    liveSession.set('team', { token: confirmed.token, team: confirmed.team });
    navigate('/lobby');
  };

  const clearErr = (k: keyof FieldErrors) => {
    if (fieldErrors[k]) setFieldErrors((prev) => ({ ...prev, [k]: undefined }));
  };

  const formFields = (
    <div className="space-y-1.5">
      {requiresInviteCode && (
        <TerminalField
          id="reg-code"
          label="Event Invite Code"
          placeholder="Enter organizer invite code"
          value={inviteCode}
          onChange={(v) => {
            setInviteCode(v);
            clearErr('code');
          }}
          icon={KeyRound}
          autoComplete="off"
          maxLength={40}
          error={fieldErrors.code}
        />
      )}

      {/* 1. Team Name */}
      <TerminalField
        id="reg-team-name"
        label="Team Name"
        placeholder="Enter squad designation (2–40 chars)"
        value={teamName}
        onChange={(v) => {
          setTeamName(v);
          clearErr('teamName');
        }}
        icon={Users}
        maxLength={40}
        error={fieldErrors.teamName}
      />

      {/* 2 & 3. Crew Member 01 Pod — Crimson Red Accent */}
      <section aria-label="Crew Member 01" className="bc-crew-pod bc-crew-pod-red">
        <div className="mb-1 flex items-center justify-between">
          <span className="bc-pod-badge font-heading text-[#FF8585]">
            <span
              aria-hidden="true"
              className="bc-pod-dot bg-[#FF4747] shadow-[0_0_6px_rgba(255,59,59,0.9)]"
            />
            Crew Member 01
          </span>
          <span className="font-mono text-[8.5px] font-semibold uppercase tracking-[0.14em] text-[#FCA5A5]/65">
            Unit-01 // Red
          </span>
        </div>
        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 sm:gap-2">
          <TerminalField
            id="reg-member-1"
            label="Full Name"
            placeholder="First member name"
            value={member1}
            onChange={(v) => {
              setMember1(v);
              clearErr('member1');
            }}
            icon={User}
            accent="red"
            autoComplete="name"
            maxLength={40}
            error={fieldErrors.member1}
          />
          <TerminalField
            id="reg-college-1"
            label="College Name"
            placeholder="Member 01 college"
            value={college1}
            onChange={(v) => {
              setCollege1(v);
              clearErr('college1');
            }}
            icon={GraduationCap}
            accent="red"
            autoComplete="organization"
            maxLength={100}
            error={fieldErrors.college1}
          />
        </div>
      </section>

      {/* 4 & 5. Crew Member 02 Pod — Cyan Accent */}
      <section aria-label="Crew Member 02" className="bc-crew-pod bc-crew-pod-cyan">
        <div className="mb-1 flex items-center justify-between">
          <span className="bc-pod-badge font-heading text-[#67E8F9]">
            <span
              aria-hidden="true"
              className="bc-pod-dot bg-[#22D3EE] shadow-[0_0_6px_rgba(0,229,255,0.9)]"
            />
            Crew Member 02
          </span>
          <span className="font-mono text-[8.5px] font-semibold uppercase tracking-[0.14em] text-[#A5F3FC]/65">
            Unit-02 // Cyan
          </span>
        </div>
        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 sm:gap-2">
          <TerminalField
            id="reg-member-2"
            label="Full Name"
            placeholder="Second member name"
            value={member2}
            onChange={(v) => {
              setMember2(v);
              clearErr('member2');
            }}
            icon={User}
            accent="cyan"
            autoComplete="off"
            maxLength={40}
            error={fieldErrors.member2}
          />
          <TerminalField
            id="reg-college-2"
            label="College Name"
            placeholder="Member 02 college"
            value={college2}
            onChange={(v) => {
              setCollege2(v);
              clearErr('college2');
            }}
            icon={GraduationCap}
            accent="cyan"
            autoComplete="off"
            maxLength={100}
            error={fieldErrors.college2}
          />
        </div>
      </section>

      {/* 6 & 7. Team Contact Email & Mobile Number */}
      <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 sm:gap-2">
        <TerminalField
          id="reg-email"
          label="Contact Email"
          placeholder="team@college.edu"
          type="email"
          value={email}
          onChange={(v) => {
            setEmail(v);
            clearErr('email');
          }}
          icon={Mail}
          autoComplete="email"
          maxLength={120}
          error={fieldErrors.email}
        />
        <TerminalField
          id="reg-phone"
          label="Contact Mobile No."
          placeholder="+91 98765 43210"
          type="tel"
          inputMode="tel"
          value={phone}
          onChange={(v) => {
            setPhone(v);
            clearErr('phone');
          }}
          icon={Phone}
          autoComplete="tel"
          maxLength={20}
          error={fieldErrors.phone}
        />
      </div>

      {/* Compact Fair-Play Protocol Consent (required by server/amongus/lobby.py) */}
      <div className="pt-0">
        <label className="flex cursor-pointer items-center gap-2 text-[9.5px] font-medium text-[#CBD5E1] sm:text-[10px]">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => {
              setConsent(e.target.checked);
              clearErr('consent');
            }}
            className="sr-only"
          />
          <span
            aria-hidden="true"
            className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded border transition ${
              consent
                ? 'border-[#22D3EE] bg-[#00E5FF] text-[#06101B]'
                : 'border-[#475569] bg-[#0A101C] text-transparent'
            }`}
          >
            <Check className="h-2.5 w-2.5 stroke-[3]" />
          </span>
          <span>Accept fair-play protocol. Zone is assigned automatically by organizers.</span>
        </label>
        {fieldErrors.consent && (
          <p role="alert" className="bc-err-tag pl-5">
            <AlertCircle className="h-2.5 w-2.5 shrink-0" />
            <span>{fieldErrors.consent}</span>
          </p>
        )}
      </div>

      {formNotice && (
        <div
          role={formNotice.tone === 'error' ? 'alert' : 'status'}
          className={`flex items-start gap-2 rounded-md border px-2.5 py-1.5 text-[10px] font-semibold leading-snug ${
            formNotice.tone === 'error'
              ? 'border-[#FF4747]/70 bg-[#3B0E16]/90 text-[#FFB3B3]'
              : 'border-amber-400/55 bg-[#2B1F06]/90 text-[#FDE68A]'
          }`}
        >
          <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
          <span>{formNotice.text}</span>
        </div>
      )}
    </div>
  );

  const confirmedPanel = confirmed && (
    <div
      className="flex h-full flex-col items-center justify-center px-4 py-6 text-center"
      aria-live="polite"
    >
      <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/55 bg-emerald-500/15 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Registration Confirmed
      </div>
      <h2 className="font-display game-title-stroke mt-2 text-3xl uppercase tracking-wider text-[#F8FAFC] sm:text-4xl">
        Welcome, <span className="text-[#FF3B3B]">{confirmed.team.name}</span>
      </h2>
      <p className="mt-1.5 max-w-md text-xs text-[#CBD5E1]">
        {confirmed.zone
          ? `Assigned to Zone ${confirmed.zone}${confirmed.zone_name ? ` · ${confirmed.zone_name}` : ''}.`
          : 'Your zone will be assigned at check-in.'}{' '}
        Save your official server-issued team code and PIN.
      </p>
      <div className="mt-5 grid w-full max-w-sm grid-cols-2 gap-3 rounded-lg border border-[#334155] bg-[#070C16]/95 p-4 text-left">
        <div>
          <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">
            Team Code
          </div>
          <div className="font-mono mt-0.5 text-2xl font-bold text-[#22D3EE]">
            {confirmed.team.id}
          </div>
        </div>
        <div>
          <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">
            PIN
          </div>
          <div className="font-mono mt-0.5 text-2xl font-bold tracking-[0.2em] text-[#FF4242]">
            {confirmed.pin}
          </div>
        </div>
      </div>
      <div className="mt-5 flex flex-wrap justify-center gap-3">
        <button type="button" onClick={enterLobby} className="bc-submit-shell h-11 px-6">
          <span className="bc-submit-btn font-heading px-5 text-xs font-extrabold uppercase tracking-widest">
            Enter Lobby
            <ChevronRight className="h-4 w-4" />
          </span>
        </button>
        <button
          type="button"
          onClick={() => setConfirmed(null)}
          className="font-heading rounded-lg border border-[#3C4D68] bg-[#0E1523]/90 px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#E2E8F0] transition hover:border-[#22D3EE] hover:text-[#22D3EE]"
        >
          Register Another
        </button>
      </div>
    </div>
  );

  const submitButtonContent = busy ? (
    <>
      <Loader2 className="h-4 w-4 animate-spin" />
      <span>REGISTERING...</span>
    </>
  ) : registrationClosed ? (
    <span>REGISTRATION CLOSED</span>
  ) : (
    <>
      <Users className="h-5 w-5" />
      <span>REGISTER CREW</span>
      <ChevronRight className="h-5 w-5" />
    </>
  );

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      {/* Preserved existing registration page background with visible Red & Cyan seated crewmates */}
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto flex w-full max-w-[1440px] flex-1 flex-col items-center justify-center px-3 py-3 sm:px-5 lg:py-2.5">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: 'easeOut' }}
          className="flex w-full flex-col items-center"
        >
          {isDesktop ? (
            /* ================= DESKTOP & LARGE TABLET (lg+): EXACT 3D METALLIC BATTLE CARD ================= */
            <form onSubmit={handleSubmit} noValidate aria-busy={busy} className="bc-stage">
              {/* Hollow Smoked Glass Viewport strictly inside frame */}
              <div aria-hidden="true" className="bc-glass-core">
                <div className="bc-fog-left absolute inset-y-0 left-0 w-[45%]" />
              </div>

              {/* Real Extracted Transparent 3D Metallic Armor Frame */}
              <img
                src={battleCardFrame}
                alt=""
                draggable={false}
                className="pointer-events-none absolute inset-0 z-10 h-full w-full select-none object-fill"
              />

              {/* Top CREW REGISTRATION Metallic Plate Label */}
              <div className="pointer-events-none absolute inset-x-0 top-[2.6%] z-20 text-center">
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.28em] text-[#E2E8F0] xl:text-[12px]">
                  Crew Registration
                </span>
              </div>

              {confirmed ? (
                <div className="absolute inset-x-[6%] bottom-[16%] top-[10%] z-20">
                  {confirmedPanel}
                </div>
              ) : (
                <>
                  {/* Bangers Heading & Subtitle */}
                  <div className="pointer-events-none absolute inset-x-0 top-[9.4%] z-20 text-center">
                    <h1 className="font-display game-title-stroke text-[40px] uppercase leading-none tracking-[0.06em] text-[#F8FAFC] xl:text-[46px]">
                      ASSEMBLE YOUR <span className="text-[#FF3B3B]">CREW</span>
                    </h1>
                    <p className="font-heading mt-1 text-[11px] font-semibold uppercase tracking-[0.34em] text-[#E2E8F0]/90 xl:text-[12px]">
                      Register Your 2-Member Team
                    </p>
                  </div>

                  {/* Left Realistic 3D Crewmates with Subtle Breathing Idle Motion */}
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute bottom-[14.6%] left-[4.8%] z-20 h-[51%] w-[38%]"
                  >
                    <img
                      src={regCyanCrewmate}
                      alt=""
                      draggable={false}
                      className="bc-idle-cyan absolute bottom-[2%] right-[11%] h-[78%] w-auto select-none object-contain drop-shadow-[0_10px_22px_rgba(0,229,255,0.3)]"
                    />
                    <img
                      src={regRedCrewmate}
                      alt=""
                      draggable={false}
                      className="bc-idle-red absolute bottom-0 left-[2%] h-[96%] w-auto select-none object-contain drop-shadow-[0_12px_26px_rgba(255,42,42,0.36)]"
                    />
                  </div>

                  {/* Right Interactive Spaceship Terminal Form Deck */}
                  <div className="absolute bottom-[19.8%] left-[42.5%] right-[6.6%] top-[19.8%] z-20 flex flex-col justify-center">
                    {formFields}
                  </div>

                  {/* Bottom Center Red Illuminated Mechanical REGISTER CREW Button */}
                  <div className="absolute bottom-[5.0%] left-1/2 z-20 h-[10.8%] w-[36.2%] -translate-x-1/2">
                    <div className="bc-submit-shell h-full w-full">
                      <button
                        type="submit"
                        disabled={busy || registrationClosed}
                        className="bc-submit-btn font-heading text-[18px] font-extrabold uppercase tracking-[0.09em] xl:text-[20px]"
                      >
                        {submitButtonContent}
                      </button>
                    </div>
                  </div>
                </>
              )}
            </form>
          ) : (
            /* ================= TABLET & MOBILE (< lg): RESPONSIVE STACKED BATTLE CARD ================= */
            <form
              onSubmit={handleSubmit}
              noValidate
              aria-busy={busy}
              className="bc-mobile-shell w-full max-w-[680px]"
            >
              <div className="bc-mobile-inner p-4 sm:p-6">
                <div className="mb-2 text-center">
                  <span className="font-heading inline-block rounded-full border border-[#3C4D68] bg-[#101828] px-3.5 py-0.5 text-[10px] font-bold uppercase tracking-[0.26em] text-[#E2E8F0]">
                    Crew Registration
                  </span>
                </div>

                {confirmed ? (
                  confirmedPanel
                ) : (
                  <>
                    <div className="text-center">
                      <h1 className="font-display game-title-stroke text-3xl uppercase leading-none tracking-[0.06em] text-[#F8FAFC] sm:text-4xl">
                        ASSEMBLE YOUR <span className="text-[#FF3B3B]">CREW</span>
                      </h1>
                      <p className="font-heading mt-1 text-[10px] font-semibold uppercase tracking-[0.24em] text-[#CBD5E1] sm:text-[11px]">
                        Register Your 2-Member Team
                      </p>
                    </div>

                    {/* Compact Realistic 3D Crewmate Showcase */}
                    <div
                      aria-hidden="true"
                      className="bc-fog-mobile relative mx-auto my-2 flex h-[120px] w-full max-w-[260px] items-end justify-center sm:h-[140px]"
                    >
                      <img
                        src={regRedCrewmate}
                        alt=""
                        draggable={false}
                        className="bc-idle-red -mr-3 h-[114px] w-auto select-none object-contain sm:h-[134px]"
                      />
                      <img
                        src={regCyanCrewmate}
                        alt=""
                        draggable={false}
                        className="bc-idle-cyan -ml-3 h-[98px] w-auto select-none object-contain sm:h-[114px]"
                      />
                    </div>

                    {formFields}

                    <div className="bc-submit-shell mt-5 h-12 w-full">
                      <button
                        type="submit"
                        disabled={busy || registrationClosed}
                        className="bc-submit-btn font-heading text-sm font-extrabold uppercase tracking-[0.1em] sm:text-base"
                      >
                        {submitButtonContent}
                      </button>
                    </div>
                  </>
                )}
              </div>
            </form>
          )}

          {/* Subtle footer link + honest backend status line */}
          <div className="mt-2.5 flex flex-wrap items-center justify-center gap-x-3 gap-y-1 text-center text-xs text-[#CBD5E1]">
            <Link
              to="/login"
              className="rounded-full border border-[#334155]/80 bg-[#070B14]/85 px-3 py-0.5 font-semibold text-[#22D3EE] transition hover:border-[#22D3EE]/70 hover:text-[#67E8F9]"
            >
              Already registered? Proceed to Login →
            </Link>
            {backendStatus === 'offline' && (
              <span className="rounded-full border border-amber-400/45 bg-[#2B1F06]/90 px-2.5 py-0.5 text-[10px] font-semibold text-[#FDE68A]">
                Backend /api/register pending connection
              </span>
            )}
          </div>
        </motion.div>
      </main>

      <Footer />
    </div>
  );
};
