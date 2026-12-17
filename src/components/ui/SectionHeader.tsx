import React from 'react';

interface SectionHeaderProps {
  code: string;
  title: string;
  subtitle?: string;
  accent?: 'red' | 'cyan';
}

export const SectionHeader: React.FC<SectionHeaderProps> = ({
  code,
  title,
  subtitle,
  accent = 'cyan',
}) => {
  const accentColor = accent === 'red' ? 'text-[#FF3B3B]' : 'text-[#00E5FF]';
  const barColor = accent === 'red' ? 'bg-[#FF3B3B]' : 'bg-[#00E5FF]';

  return (
    <div className="mb-8">
      <div className="mb-2 flex items-center gap-3">
        <span className={`font-heading text-xs font-bold tracking-[0.22em] uppercase ${accentColor}`}>
          {code} // SECTOR BRIEFING
        </span>
        <span className={`h-0.5 flex-1 max-w-[120px] rounded-full ${barColor} opacity-50`} />
      </div>
      <h2 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-[#E2E8F0] sm:text-4xl">
        {title}
      </h2>
      {subtitle && <p className="mt-2 max-w-2xl text-sm text-[#94A3B8] sm:text-base">{subtitle}</p>}
    </div>
  );
};
