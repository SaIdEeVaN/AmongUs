import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';

const CONFETTI_PIECES = Array.from({ length: 26 }, (_, i) => ({
  id: i,
  left: `${4 + ((i * 19) % 92)}%`,
  color: i % 3 === 0 ? '#FACC15' : i % 3 === 1 ? '#00E5FF' : '#FF3B3B',
  delay: (i % 6) * 0.45,
  duration: 4.2 + (i % 4) * 0.9,
  rotateEnd: i % 2 === 0 ? 320 : -320,
}));

/**
 * Lightweight golden/cyan/red celebration confetti for the Winner Podium.
 */
export const ConfettiOverlay: React.FC = () => {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) return null;

  return (
    <div className="pointer-events-none fixed inset-0 z-20 overflow-hidden" aria-hidden="true">
      {CONFETTI_PIECES.map((piece) => (
        <motion.span
          key={piece.id}
          className="absolute top-0 h-3 w-1.5 rounded-xs"
          style={{ left: piece.left, backgroundColor: piece.color }}
          initial={{ y: -20, opacity: 0 }}
          animate={{
            y: ['0vh', '102vh'],
            opacity: [0, 0.95, 0.95, 0],
            rotate: [0, piece.rotateEnd],
          }}
          transition={{
            duration: piece.duration,
            delay: piece.delay,
            repeat: Infinity,
            ease: 'linear',
          }}
        />
      ))}
    </div>
  );
};
