import React from 'react';
import { motion } from 'framer-motion';

interface GameTaskBarProps {
  label?: string;
  completed: number;
  total: number;
  tone?: 'green' | 'cyan' | 'red';
}

/**
 * Among Us HUD segmented task completion gauge.
 */
export const GameTaskBar: React.FC<GameTaskBarProps> = ({
  label = 'Total Tasks Completed',
  completed,
  total,
  tone = 'green',
}) => {
  const safeTotal = Math.max(1, total);
  const pct = Math.min(100, Math.round((completed / safeTotal) * 100));

  const fillColor =
    tone === 'red' ? 'bg-[#FF3B3B]' : tone === 'cyan' ? 'bg-[#00E5FF]' : 'bg-[#22C55E]';

  return (
    <div className="rounded-xl border-2 border-[#070A12] bg-[#0E1525]/95 px-3.5 py-2 shadow-[0_4px_0_#070A12] ring-1 ring-inset ring-[#2A3854]">
      <div className="mb-1.5 flex items-center justify-between gap-4 text-[11px] font-bold uppercase tracking-wider text-[#E2E8F0]">
        <span className="font-heading">{label}</span>
        <span className="font-mono text-[#00E5FF]">
          {completed}/{total} ({pct}%)
        </span>
      </div>
      <div className="relative h-4 w-full overflow-hidden rounded-md border-2 border-[#070A12] bg-[#161F33]">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.45, ease: 'easeOut' }}
          className={`h-full ${fillColor}`}
        />
        {/* Segmented divider notches */}
        <div className="pointer-events-none absolute inset-0 grid grid-cols-5">
          {[0, 1, 2, 3, 4].map((seg) => (
            <div key={seg} className="border-r border-[#070A12]/70 last:border-r-0" />
          ))}
        </div>
      </div>
    </div>
  );
};
