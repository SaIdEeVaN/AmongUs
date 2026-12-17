import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';

interface FloatingAstronautsProps {
  mode?: 'space' | 'patrol';
}

/**
 * Lightweight animated character elements operating independently from the
 * backdrop image (drifting space crew or walking patrol crewmates).
 */
export const FloatingAstronauts: React.FC<FloatingAstronautsProps> = ({ mode = 'space' }) => {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) return null;

  if (mode === 'patrol') {
    return (
      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-10 hidden overflow-hidden md:block">
        <motion.div
          initial={{ x: '-10vw' }}
          animate={{ x: '108vw' }}
          transition={{ duration: 24, repeat: Infinity, ease: 'linear' }}
          className="inline-block opacity-85"
        >
          <CrewmateSprite variant="lime" pose="walk" className="h-16 w-14" />
        </motion.div>
      </div>
    );
  }

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <motion.div
        animate={{
          x: ['-6vw', '104vw'],
          y: ['14%', '28%', '16%'],
          rotate: [0, 360],
        }}
        transition={{ duration: 36, repeat: Infinity, ease: 'linear' }}
        className="absolute top-12 hidden opacity-45 lg:block"
      >
        <CrewmateSprite variant="violet" pose="floating" className="h-14 w-12" />
      </motion.div>
    </div>
  );
};
