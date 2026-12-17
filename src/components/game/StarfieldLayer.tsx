import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';

const STAR_ROWS = Array.from({ length: 28 }, (_, i) => ({
  id: i,
  top: `${(i * 37) % 96}%`,
  size: i % 3 === 0 ? 3 : i % 2 === 0 ? 2 : 1.5,
  duration: 6 + (i % 5) * 2.2,
  delay: (i % 7) * 0.6,
  opacity: i % 3 === 0 ? 0.9 : 0.55,
}));

/**
 * Animated deep-space parallax starfield used during the space ejection sequence.
 */
export const StarfieldLayer: React.FC = () => {
  const reduceMotion = useReducedMotion();

  return (
    <div className="pointer-events-none fixed inset-0 z-[1] overflow-hidden" aria-hidden="true">
      {STAR_ROWS.map((star) => (
        <motion.span
          key={star.id}
          className="absolute rounded-full bg-white"
          style={{
            top: star.top,
            width: star.size,
            height: star.size,
            opacity: star.opacity,
            boxShadow: star.size > 2 ? '0 0 8px rgba(0, 229, 255, 0.8)' : undefined,
          }}
          initial={{ x: '105vw' }}
          animate={reduceMotion ? { x: `${(star.id * 19) % 90}vw` } : { x: ['105vw', '-8vw'] }}
          transition={
            reduceMotion
              ? undefined
              : {
                  duration: star.duration,
                  delay: star.delay,
                  repeat: Infinity,
                  ease: 'linear',
                }
          }
        />
      ))}
    </div>
  );
};
