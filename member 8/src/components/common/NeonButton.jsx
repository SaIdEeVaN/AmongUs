import React from 'react';
import { motion } from 'framer-motion';
import { useSound } from '../../context/SoundContext';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

const VARIANTS = {
  cyan: 'bg-[#00D9F5]/12 text-[#00D9F5] border-[#00D9F5]/55 hover:bg-[#00D9F5]/22 hover:border-[#00D9F5] hover:shadow-[0_0_22px_rgba(0,217,245,0.35)]',
  solidCyan: 'bg-[#00D9F5] text-[#050911] border-[#00D9F5] hover:bg-[#3CE6FA] hover:shadow-[0_0_26px_rgba(0,217,245,0.5)] font-bold',
  danger: 'bg-[#FF343E]/15 text-[#FF6B72] border-[#FF343E]/65 hover:bg-[#FF343E]/25 hover:border-[#FF343E] hover:shadow-[0_0_24px_rgba(255,52,62,0.38)]',
  solidDanger: 'bg-[#FF343E] text-white border-[#FF343E] hover:bg-[#FF515A] hover:shadow-[0_0_28px_rgba(255,52,62,0.55)] font-bold',
  gold: 'bg-[#F5C928]/15 text-[#F9DC6D] border-[#F5C928]/60 hover:bg-[#F5C928]/25 hover:border-[#F5C928] hover:shadow-[0_0_22px_rgba(245,201,40,0.32)]',
  solidGold: 'bg-[#F5C928] text-[#080D18] border-[#F5C928] hover:bg-[#FAD652] hover:shadow-[0_0_26px_rgba(245,201,40,0.45)] font-bold',
  emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/55 hover:bg-emerald-500/25 hover:border-emerald-300 hover:shadow-[0_0_20px_rgba(16,185,129,0.28)]',
  ghost: 'bg-white/[0.03] text-slate-200 border-white/15 hover:bg-white/[0.08] hover:border-[#00D9F5]/45 hover:text-white',
};

const SIZES = {
  sm: 'px-3 py-1.5 text-xs gap-1.5',
  md: 'px-4 py-2 text-sm gap-2',
  lg: 'px-6 py-3 text-base gap-2.5',
};

export function NeonButton({
  children,
  variant = 'cyan',
  size = 'md',
  className = '',
  disabled = false,
  sfx = 'click',
  onClick,
  type = 'button',
  ...props
}) {
  const { playSfx } = useSound();
  const reduced = useReducedMotionPref();

  const handleClick = (e) => {
    if (disabled) return;
    if (sfx) playSfx(sfx);
    if (onClick) onClick(e);
  };

  return (
    <motion.button
      type={type}
      disabled={disabled}
      onClick={handleClick}
      whileHover={!disabled && !reduced ? { y: -1 } : undefined}
      whileTap={!disabled && !reduced ? { scale: 0.97 } : undefined}
      transition={{ duration: 0.14 }}
      className={`font-hud inline-flex items-center justify-center rounded-sm border uppercase tracking-wider transition-all duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#00D9F5]/70 ${VARIANTS[variant] || VARIANTS.cyan} ${SIZES[size] || SIZES.md} ${disabled ? 'opacity-40 cursor-not-allowed pointer-events-none' : 'cursor-pointer'} ${className}`}
      {...props}
    >
      {children}
    </motion.button>
  );
}
