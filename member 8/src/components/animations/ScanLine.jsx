import React from 'react';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

export function ScanLine({ color = '#00D9F5', className = '' }) {
  const reduced = useReducedMotionPref();
  if (reduced) return null;

  return (
    <div
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
      aria-hidden="true"
    >
      <div
        className="animate-scan-line h-16 w-full"
        style={{
          background: `linear-gradient(180deg, transparent 0%, ${color}18 50%, transparent 100%)`,
        }}
      />
    </div>
  );
}
