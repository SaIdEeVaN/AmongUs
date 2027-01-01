import React from 'react';

const STYLES = {
  cyan: 'bg-[#00D9F5]/12 text-[#5CE8FA] border-[#00D9F5]/45',
  danger: 'bg-[#FF343E]/15 text-[#FF6B72] border-[#FF343E]/55',
  gold: 'bg-[#F5C928]/15 text-[#F9DC6D] border-[#F5C928]/50',
  success: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/50',
  warning: 'bg-amber-500/15 text-amber-300 border-amber-400/50',
  muted: 'bg-slate-700/35 text-slate-300 border-slate-500/40',
};

export function StatusBadge({ children, variant = 'cyan', pulse = false, className = '' }) {
  return (
    <span
      className={`font-hud inline-flex items-center gap-1.5 rounded-sm border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider whitespace-nowrap ${STYLES[variant] || STYLES.cyan} ${className}`}
    >
      {pulse && (
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-70" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-current" />
        </span>
      )}
      {children}
    </span>
  );
}
