import React from 'react';
import { Database } from 'lucide-react';

export function DemoNotice({ label = 'Local simulation mode — sample data only', className = '' }) {
  return (
    <div
      className={`no-print inline-flex items-center gap-1.5 rounded-sm border border-[#F5C928]/35 bg-[#F5C928]/8 px-2.5 py-1 font-mono-hud text-[10px] uppercase tracking-wider text-[#F9DC6D] ${className}`}
    >
      <Database className="h-3 w-3 shrink-0" />
      <span>{label}</span>
    </div>
  );
}
