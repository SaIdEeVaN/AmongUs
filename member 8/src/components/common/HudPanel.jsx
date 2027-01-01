import React from 'react';
import { motion } from 'framer-motion';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

export function HudPanel({
  children,
  className = '',
  variant = 'default', // 'default' | 'danger' | 'gold' | 'subtle'
  corners = true,
  animate = true,
  delay = 0,
  ...props
}) {
  const reduced = useReducedMotionPref();

  const variantClass =
    variant === 'danger'
      ? 'hud-panel-danger hud-corners-danger'
      : variant === 'gold'
        ? 'hud-panel-gold hud-corners-gold'
        : variant === 'subtle'
          ? 'bg-[#0B1120]/75 border border-white/10'
          : 'hud-panel';

  const classes = `rounded-md ${variantClass} ${corners && variant !== 'subtle' ? 'hud-corners' : ''} ${className}`;

  if (!animate || reduced) {
    return (
      <div className={classes} {...props}>
        {children}
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: [0.22, 1, 0.36, 1] }}
      className={classes}
      {...props}
    >
      {children}
    </motion.div>
  );
}
