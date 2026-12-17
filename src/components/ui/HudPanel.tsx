import React from 'react';

interface HudPanelProps {
  tone?: 'default' | 'cyan' | 'red' | 'gold';
  className?: string;
  children: React.ReactNode;
}

export const HudPanel: React.FC<HudPanelProps> = ({
  tone = 'default',
  className = '',
  children,
}) => {
  const toneClass = {
    default: 'hud-panel',
    cyan: 'hud-panel-cyan',
    red: 'hud-panel-red',
    gold: 'border-2 border-[#FACC15]/70 bg-[#18150E]/92 shadow-[0_6px_0_#070A12,0_0_28px_rgba(250,204,21,0.22)]',
  }[tone];

  const rivetColor =
    tone === 'red'
      ? 'bg-[#FF3B3B]'
      : tone === 'cyan'
        ? 'bg-[#00E5FF]'
        : tone === 'gold'
          ? 'bg-[#FACC15]'
          : 'bg-[#475569]';

  return (
    <div className={`relative rounded-2xl backdrop-blur-md ${toneClass} ${className}`}>
      {/* Spaceship bulkhead corner rivets */}
      <span className={`pointer-events-none absolute left-2.5 top-2.5 h-1.5 w-1.5 rounded-full opacity-75 ${rivetColor}`} />
      <span className={`pointer-events-none absolute right-2.5 top-2.5 h-1.5 w-1.5 rounded-full opacity-75 ${rivetColor}`} />
      <span className={`pointer-events-none absolute bottom-2.5 left-2.5 h-1.5 w-1.5 rounded-full opacity-75 ${rivetColor}`} />
      <span className={`pointer-events-none absolute bottom-2.5 right-2.5 h-1.5 w-1.5 rounded-full opacity-75 ${rivetColor}`} />
      {children}
    </div>
  );
};
