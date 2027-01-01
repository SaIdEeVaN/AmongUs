import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

export function AnimatedDigits({ value, className = '' }) {
  const reduced = useReducedMotionPref();
  const str = String(value);

  if (reduced) {
    return <span className={`font-mono-hud ${className}`}>{str}</span>;
  }

  return (
    <span className={`font-mono-hud inline-flex items-center justify-center ${className}`}>
      {str.split('').map((char, idx) => (
        <span
          key={`${idx}-${char === ':' ? 'sep' : 'dig'}`}
          className="relative inline-flex justify-center overflow-hidden"
          style={{ minWidth: char === ':' ? '0.35em' : '0.62em' }}
        >
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.span
              key={char}
              initial={{ y: '45%', opacity: 0 }}
              animate={{ y: '0%', opacity: 1 }}
              exit={{ y: '-45%', opacity: 0 }}
              transition={{ duration: 0.2, ease: 'easeOut' }}
              className="inline-block"
            >
              {char}
            </motion.span>
          </AnimatePresence>
        </span>
      ))}
    </span>
  );
}
