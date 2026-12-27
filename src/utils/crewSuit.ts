import type { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = [
  'red',
  'blue',
  'emerald',
  'pink',
  'orange',
  'gold',
  'slate',
  'violet',
  'amber',
  'cyan',
  'lime',
  'teal',
];

export function teamSuitColor(teamId?: string | null): SuitColor {
  const n = parseInt(String(teamId || '').replace(/\D/g, ''), 10);
  const idx = Number.isFinite(n) && n > 0 ? (n - 1) % SUIT_CYCLE.length : 0;
  return SUIT_CYCLE[idx];
}
