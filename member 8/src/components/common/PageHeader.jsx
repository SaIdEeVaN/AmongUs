import React from 'react';

export function PageHeader({ eyebrow, title, subtitle, actions, className = '' }) {
  return (
    <div className={`flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between mb-6 ${className}`}>
      <div>
        {eyebrow && (
          <p className="font-hud text-[11px] font-semibold uppercase tracking-[0.22em] text-[#00D9F5] mb-1">
            {eyebrow}
          </p>
        )}
        <h1 className="font-display-italic text-3xl sm:text-4xl text-white leading-none tracking-wide">
          {title}
        </h1>
        {subtitle && <p className="text-sm text-slate-400 mt-1.5 max-w-2xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
