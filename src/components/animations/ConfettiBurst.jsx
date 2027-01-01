import React, { useMemo } from 'react';
import { motion } from 'framer-motion';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

export function ConfettiBurst({ active = false }) {
  const reduced = useReducedMotionPref();

  const pieces = useMemo(() => {
    const colors = ['#F5C928', '#00D9F5', '#FFFFFF', '#10B981', '#FF343E'];
    return Array.from({ length: 42 }, (_, idx) => {
      const rand1 = ((idx * 3793 + 1117) % 1000) / 1000;
      const rand2 = ((idx * 6121 + 4339) % 1000) / 1000;
      return {
        id: idx,
        left: `${(rand1 * 96 + 2).toFixed(1)}%`,
        color: colors[idx % colors.length],
        size: 6 + (idx % 5) * 2,
        delay: rand2 * 2.4,
        duration: 3.4 + (idx % 4) * 0.7,
        rotate: idx % 2 === 0 ? 360 : -360,
        drift: (rand1 - 0.5) * 90,
      };
    });
  }, []);

  if (!active || reduced) return null;

  return (
    <div
      className="no-print pointer-events-none fixed inset-0 z-20 overflow-hidden"
      aria-hidden="true"
    >
      {pieces.map((p) => (
        <motion.span
          key={p.id}
          initial={{ y: -30, x: 0, opacity: 0.95, rotate: 0 }}
          animate={{ y: '105vh', x: p.drift, opacity: [0.95, 0.95, 0], rotate: p.rotate }}
          transition={{
            duration: p.duration,
            delay: p.delay,
            repeat: Infinity,
            ease: 'linear',
          }}
          className="absolute top-0 rounded-[1px]"
          style={{
            left: p.left,
            width: p.size,
            height: p.size * 0.55,
            backgroundColor: p.color,
            boxShadow: `0 0 8px ${p.color}88`,
          }}
        />
      ))}
    </div>
  );
}
