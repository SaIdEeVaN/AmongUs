import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';

const AIRLOCK_ROUTES = [
  '/role-reveal/crewmate',
  '/role-reveal/impostor',
  '/voting',
  '/elimination',
  '/leaderboard',
];

/**
 * Fast, responsive spaceship airlock doors & radar scan transition on key game phase shifts.
 */
export const AirlockTransition: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();
  const reduceMotion = useReducedMotion();
  const [doorOpenTrigger, setDoorOpenTrigger] = useState(0);

  const isAirlockRoute = AIRLOCK_ROUTES.includes(location.pathname);
  const isDangerTheme =
    location.pathname.includes('impostor') ||
    location.pathname.includes('voting') ||
    location.pathname.includes('elimination');

  useEffect(() => {
    if (isAirlockRoute && !reduceMotion) {
      setDoorOpenTrigger((n) => n + 1);
    }
  }, [location.pathname, isAirlockRoute, reduceMotion]);

  return (
    <div className="relative min-h-screen">
      {/* Fast Airlock Door Overlay */}
      <AnimatePresence mode="wait">
        {isAirlockRoute && !reduceMotion && doorOpenTrigger > 0 && (
          <motion.div
            key={`airlock-${location.pathname}-${doorOpenTrigger}`}
            initial={{ opacity: 1 }}
            animate={{ opacity: 0 }}
            transition={{ duration: 0.48, delay: 0.2 }}
            className="pointer-events-none fixed inset-0 z-50 flex overflow-hidden"
            aria-hidden="true"
          >
            {/* Left Bulkhead Door */}
            <motion.div
              initial={{ x: '0%' }}
              animate={{ x: '-105%' }}
              transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
              className="relative h-full w-1/2 border-r-4 border-[#070A12] bg-[#0D1322] shadow-[inset_-12px_0_32px_rgba(0,0,0,0.85)]"
            >
              <div
                className={`absolute right-3 top-0 h-full w-1.5 ${
                  isDangerTheme ? 'bg-[#FF3B3B]' : 'bg-[#00E5FF]'
                }`}
              />
            </motion.div>

            {/* Right Bulkhead Door */}
            <motion.div
              initial={{ x: '0%' }}
              animate={{ x: '105%' }}
              transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
              className="relative h-full w-1/2 border-l-4 border-[#070A12] bg-[#0D1322] shadow-[inset_12px_0_32px_rgba(0,0,0,0.85)]"
            >
              <div
                className={`absolute left-3 top-0 h-full w-1.5 ${
                  isDangerTheme ? 'bg-[#FF3B3B]' : 'bg-[#00E5FF]'
                }`}
              />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Smooth Content Fade */}
      <motion.div
        key={location.pathname}
        initial={reduceMotion ? false : { opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.22 }}
      >
        {children}
      </motion.div>
    </div>
  );
};
