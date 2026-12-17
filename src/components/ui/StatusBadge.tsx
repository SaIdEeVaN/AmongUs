import React from 'react';

interface StatusBadgeProps {
  label: string;
  tone?: 'ready' | 'waiting' | 'danger' | 'cyan' | 'neutral';
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ label, tone = 'neutral' }) => {
  const styles = {
    ready: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-400',
    waiting: 'border-amber-500/40 bg-amber-500/10 text-amber-400',
    danger: 'border-[#FF3B3B]/45 bg-[#FF3B3B]/15 text-[#FF6B6B]',
    cyan: 'border-[#00E5FF]/45 bg-[#00E5FF]/15 text-[#00E5FF]',
    neutral: 'border-[#324261] bg-[#151C2B] text-[#94A3B8]',
  }[tone];

  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2 py-0.5 text-[11px] font-bold uppercase tracking-wider ${styles}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
};
