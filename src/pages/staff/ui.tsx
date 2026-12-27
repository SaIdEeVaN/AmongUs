import React, { useEffect, useRef, useState } from 'react';
import { Scene } from './art';
import { Logo } from './crew';
import { audio } from './audio';

const ICONS: Record<string, string[]> = {
  menu: ['M3 6h18M3 12h18M3 18h18'],
  speaker: ['M11 5 6 9H3v6h3l5 4V5Z', 'M15.5 8.5a5 5 0 0 1 0 7', 'M18.5 5.5a9 9 0 0 1 0 13'],
  speakerOff: ['M11 5 6 9H3v6h3l5 4V5Z', 'M16 9l5 6', 'M21 9l-5 6'],
  clock: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z', 'M12 7v5l3 2'],
  users: ['M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1', 'M9.5 11.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z', 'M21 19v-1a4 4 0 0 0-3-3.9', 'M15 4.3a3.5 3.5 0 0 1 0 6.4'],
  user: ['M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1', 'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z'],
  lock: ['M6 11h12a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1Z', 'M8 11V8a4 4 0 0 1 8 0v3'],
  check: ['M5 12.5 10 17.5 19 7'],
  checkCircle: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z', 'M8 12.5l3 3 5-6'],
  alert: ['M12 3 2.5 20h19L12 3Z', 'M12 10v4', 'M12 17.2v.01'],
  arrow: ['M5 12h14', 'M13 6l6 6-6 6'],
  shield: ['M12 3 4.5 6v5.5c0 4.4 3.1 8.2 7.5 9.5 4.4-1.3 7.5-5.1 7.5-9.5V6L12 3Z'],
  code: ['M8 7l-5 5 5 5', 'M16 7l5 5-5 5', 'M14 4l-4 16'],
  eyeOff: ['M3 3l18 18', 'M10 5a11 11 0 0 1 12 7 17 17 0 0 1-3 4M6 7a16 16 0 0 0-4 5s3.6 7 10 7a11 11 0 0 0 5-1.2M9 10a3.2 3.2 0 0 0 4.5 4.5'],
  eye: ['M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z', 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z'],
  book: ['M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5Z', 'M8 7h7'],
  terminal: ['M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z', 'M7 10l3 2-3 2', 'M12 15h5'],
  flag: ['M5 21V4', 'M5 4h11l-2 4 2 4H5'],
  star: ['M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3Z'],
  trophy: ['M8 4h8v5a4 4 0 0 1-8 0V4Z', 'M8 6H4v1a3 3 0 0 0 3 3', 'M16 6h4v1a3 3 0 0 1-3 3', 'M12 13v4', 'M8 20h8'],
  play: ['M7 4l13 8-13 8V4Z'],
  mask: ['M3 8c3-2 6-2 9 0 3-2 6-2 9 0v4c0 4-4 7-9 8-5-1-9-4-9-8V8Z', 'M8 11l2 1.5', 'M16 11l-2 1.5'],
  x: ['M6 6l12 12', 'M18 6 6 18'],
  chevron: ['M6 15l6-6 6 6'],
  info: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z', 'M12 11v5', 'M12 7.8v.01'],
};

export function Icon({
  name,
  size = 18,
  className = '',
  strokeWidth = 2,
  style,
}: {
  name: string;
  size?: number;
  className?: string;
  strokeWidth?: number;
  style?: React.CSSProperties;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
      style={style}
      aria-hidden="true"
    >
      {(ICONS[name] || []).map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

export function Rich({ text }: { text: string }) {
  return (
    <>
      {String(text)
        .split(/(`[^`]+`)/g)
        .map((part, i) =>
          part.startsWith('`') ? (
            <code key={i} className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[.85em] text-cyan">
              {part.slice(1, -1)}
            </code>
          ) : (
            part
          ),
        )}
    </>
  );
}

export function Badge({ size = 44 }: { size?: number }) {
  return <Logo size={size} />;
}

export function Card({
  title,
  aside,
  children,
  tone = 'panel',
  className = '',
  ...rest
}: {
  title?: React.ReactNode;
  aside?: React.ReactNode;
  children?: React.ReactNode;
  tone?: 'panel' | 'cyan' | 'alarm' | 'gold';
  className?: string;
  [k: string]: any;
}) {
  const tones = { panel: 'hull', cyan: 'hull hull-cyan', alarm: 'hull hull-alarm', gold: 'hull hull-gold' };
  const titleColor = { panel: 'text-cyan', cyan: 'text-cyan', alarm: 'text-coral', gold: 'text-amber' }[tone];
  return (
    <section className={`${tones[tone]} flex flex-col gap-3 p-5 sm:p-6 ${className}`} {...rest}>
      {(title || aside) && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {title && (
            <h2 className={`m-0 font-display text-[.82rem] font-bold uppercase tracking-[.16em] ${titleColor}`}>
              {title}
            </h2>
          )}
          {aside}
        </div>
      )}
      {children}
    </section>
  );
}

export function Chip({
  children,
  tone = 'plain',
  className = '',
}: {
  children?: React.ReactNode;
  tone?: string;
  className?: string;
}) {
  const tones: Record<string, string> = {
    plain: 'bg-white/5 text-ink',
    mint: 'bg-[#0e3a25]/75 text-[#7dffb0] !border-[#2fd37a]/50',
    amber: 'bg-[#4a3a08]/75 text-[#ffd873] !border-[#ffc83d]/50',
    coral: 'bg-[#4a0f18]/75 text-[#ff9b9b] !border-[#ff5a5a]/50',
    cyan: 'bg-[#08394a]/75 text-[#aef0ff] !border-[#2ad8f7]/50',
    violet: 'bg-[#2e1f63]/75 text-[#d9ccff] !border-[#b79cff]/50',
    muted: 'bg-white/5 text-muted !border-white/10',
  };
  return <span className={`chip ${tones[tone] || tones.plain} ${className}`}>{children}</span>;
}

export function Btn({
  children,
  tone = 'primary',
  className = '',
  ...rest
}: {
  children?: React.ReactNode;
  tone?: string;
  className?: string;
  [k: string]: any;
}) {
  const tones: Record<string, string> = {
    primary: 'btn-primary',
    danger: 'btn-danger',
    ghost: 'btn-ghost',
    outline: 'btn-outline',
    outlineDanger: 'btn-outline-danger',
    yellow: 'btn-yellow',
    mint: 'btn-mint',
  };
  return (
    <button className={`btn ${tones[tone] || tones.primary} ${className}`} {...rest}>
      {children}
    </button>
  );
}

export function Mono({
  children,
  className = '',
  style,
}: {
  children?: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <span className={`font-mono ${className}`} style={style}>
      {children}
    </span>
  );
}

export function Field({
  label,
  children,
  className = '',
}: {
  label: React.ReactNode;
  children?: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={`flex flex-col gap-1.5 text-[.7rem] font-extrabold uppercase tracking-[.14em] text-muted ${className}`}>
      {label}
      {children}
    </label>
  );
}

export const inputClass = 'field';

export function Ring({
  value,
  size = 200,
  stroke = 12,
  color = '#2ad8f7',
  children,
}: {
  value: number;
  size?: number;
  stroke?: number;
  color?: string;
  children?: React.ReactNode;
}) {
  const r = (size - stroke) / 2 - 3;
  const c = 2 * Math.PI * r;
  const frac = Math.max(0, Math.min(1, value));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={`${Math.round(frac * 100)} percent`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="rgba(3,8,16,.8)" stroke="rgba(42,216,247,.25)" strokeWidth={stroke + 6} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#0e2036" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          style={{ filter: `drop-shadow(0 0 6px ${color})` }}
          strokeDasharray={c}
          strokeDashoffset={c * (1 - frac)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">{children}</div>
    </div>
  );
}

export function Timeline({
  rt,
  total = 1800,
  windows = [240, 540, 840],
  stop = 1320,
  discussion = 1500,
  voting = 1650,
}: {
  rt: number;
  total?: number;
  windows?: number[];
  stop?: number;
  discussion?: number;
  voting?: number;
}) {
  const pct = (s: number) => `${(s / total) * 100}%`;
  const marks: [number, string][] = [
    [0, '00'],
    ...windows.map((w): [number, string] => [w, String(w / 60).padStart(2, '0')]),
    [stop, '22'],
    [discussion, '25'],
    [voting, '27:30'],
  ];
  return (
    <div>
      <div className="taskbar relative" role="img" aria-label="Round timeline">
        <i style={{ width: pct(rt) }} />
        {marks.slice(1).map(([s, label]) => (
          <b key={label} className="absolute inset-y-0 w-[2px] bg-black/70" style={{ left: pct(s) }} />
        ))}
      </div>
      <div className="relative h-8 font-mono text-[11px] font-bold text-muted sm:text-xs">
        {marks.map(([s, label]) => (
          <span
            key={label}
            className={`absolute top-2 ${s === stop ? 'text-amber' : ''} ${s === discussion ? 'hidden sm:inline' : ''}`}
            title={s === stop ? 'Hard stop' : undefined}
            style={{ left: pct(s), transform: s === 0 ? 'none' : 'translateX(-50%)' }}
          >
            {label}
            {s === stop && <span className="hidden sm:inline"> stop</span>}
          </span>
        ))}
      </div>
    </div>
  );
}

export function useHold(ms: number, onDone: () => void) {
  const [progress, setProgress] = useState(0);
  const start = useRef(0);
  const frame = useRef(0);
  const done = useRef(false);
  const tick = () => {
    const p = (performance.now() - start.current) / ms;
    if (p >= 1) {
      setProgress(1);
      if (!done.current) {
        done.current = true;
        onDone();
      }
      return;
    }
    setProgress(p);
    frame.current = requestAnimationFrame(tick);
  };
  const down = () => {
    done.current = false;
    start.current = performance.now();
    frame.current = requestAnimationFrame(tick);
  };
  const up = () => {
    cancelAnimationFrame(frame.current);
    setProgress(0);
  };
  useEffect(() => () => cancelAnimationFrame(frame.current), []);
  return {
    progress,
    handlers: {
      onPointerDown: down,
      onPointerUp: up,
      onPointerLeave: up,
      onPointerCancel: up,
      onKeyDown: (e: React.KeyboardEvent) => {
        if (e.key === ' ' || e.key === 'Enter') down();
      },
      onKeyUp: (e: React.KeyboardEvent) => {
        if (e.key === ' ' || e.key === 'Enter') up();
      },
    },
  };
}

export function useToast(): [
  (message: string, tone?: 'ok' | 'err', title?: string) => void,
  React.ReactNode,
] {
  const [toast, setToast] = useState<{ message: string; tone: 'ok' | 'err'; title?: string } | null>(null);
  const timer = useRef(0);
  const show = (message: string, tone: 'ok' | 'err' = 'ok', title?: string) => {
    setToast({ message, tone, title });
    audio.play(tone === 'err' ? 'err' : 'ok');
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setToast(null), 4200);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const err = toast?.tone === 'err';
  const view = toast ? (
    <div
      role="status"
      className={`pop fixed bottom-24 left-1/2 z-[60] flex w-[min(92vw,430px)] -translate-x-1/2 items-start gap-3 px-4 py-3 max-md:bottom-40 md:bottom-8 ${err ? 'hull hull-alarm' : 'hull hull-cyan'}`}
    >
      <Icon name={err ? 'alert' : 'checkCircle'} size={22} className={`mt-0.5 ${err ? 'text-coral' : 'text-mint'}`} />
      <div className="min-w-0">
        <div className={`font-title text-lg leading-none tracking-wide ${err ? 'text-coral' : 'text-mint'}`}>
          {toast.title || (err ? 'HOLD ON' : 'DONE')}
        </div>
        <div className="mt-1 text-sm font-bold text-ink">{toast.message}</div>
      </div>
      <button type="button" onClick={() => setToast(null)} className="ml-auto text-muted hover:text-ink" aria-label="Dismiss">
        <Icon name="x" size={16} />
      </button>
    </div>
  ) : null;
  return [show, view];
}

export function Login({
  title,
  subtitle,
  fields,
  onSubmit,
  error,
  hint,
  kicker = 'Sign in',
  children,
  scene = 'bay',
}: {
  title: string;
  subtitle?: string;
  fields: [string, string, string, string?][];
  onSubmit: (values: Record<string, string>) => Promise<void> | void;
  error?: string;
  hint?: React.ReactNode;
  kicker?: string;
  children?: React.ReactNode;
  scene?: string;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setVisible(false);
    try {
      await onSubmit(values);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Scene variant={scene} crew />
      <main className="relative mx-auto flex min-h-[calc(100svh-4rem)] w-full max-w-md flex-col justify-center gap-5 px-5 py-10">
        <div className="hull hull-cyan rise flex flex-col gap-5 p-7">
          <div className="text-center">
            <div className="kicker">{kicker}</div>
            <h1 className="title mt-2 text-4xl">
              <span className="skew">{title}</span>
            </h1>
            {subtitle && <p className="m-0 mt-3 text-sm font-semibold text-muted">{subtitle}</p>}
          </div>
          <form className="flex flex-col gap-4" onSubmit={(e) => void submit(e)} aria-busy={busy}>
            {fields.map(([name, label, type, mode]) => {
              const secret = type === 'password';
              const id = `login-${name}`;
              return (
                <div key={id} className="grid gap-1.5">
                  <label htmlFor={id} className="text-[.7rem] font-extrabold uppercase tracking-[.14em] text-muted">
                    {label}
                  </label>
                  <div className="login-field">
                    <Icon name={secret ? 'lock' : name === 'code' ? 'users' : 'user'} size={17} />
                    <input
                      id={id}
                      name={name}
                      className={inputClass}
                      type={secret && visible ? 'text' : type}
                      autoComplete={name === 'username' ? 'username' : name === 'password' ? 'current-password' : 'off'}
                      autoCapitalize={name === 'code' ? 'characters' : 'none'}
                      spellCheck={false}
                      inputMode={mode as any}
                      value={values[name] || ''}
                      onChange={(e) => setValues({ ...values, [name]: e.target.value })}
                      required
                    />
                    {secret && (
                      <button
                        type="button"
                        aria-label={`${visible ? 'Hide' : 'Show'} ${label}`}
                        aria-controls={id}
                        onClick={() => setVisible(!visible)}
                      >
                        <Icon name={visible ? 'eyeOff' : 'eye'} size={19} />
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
            {error && (
              <div role="alert" className="rounded-[10px] border border-[#ff5a5a]/60 bg-[#4a0f18]/80 px-3 py-2 text-sm font-bold text-[#ffb0b0]">
                {error}
              </div>
            )}
            <Btn type="submit" disabled={busy}>
              {busy ? (
                'Signing in…'
              ) : (
                <>
                  Sign in <Icon name="arrow" size={16} className="ml-1 inline" />
                </>
              )}
            </Btn>
          </form>
          {children}
          {hint && (
            <p className="m-0 flex items-center gap-2 border-t border-white/10 pt-4 text-sm font-bold text-muted">
              <Icon name="info" size={16} className="text-cyan" />
              {hint}
            </p>
          )}
        </div>
      </main>
    </>
  );
}
