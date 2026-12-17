import React from 'react';
import { motion } from 'framer-motion';
import { useSound } from '@/context/SoundContext';

interface TacticalButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'accent' | 'ghost' | 'gold';
  size?: 'sm' | 'md' | 'lg';
  children: React.ReactNode;
}

/**
 * Among Us-inspired thick-outlined game button with dimensional bevel shadow,
 * animated hover lift, press squish, and Web Audio click SFX.
 */
export const TacticalButton: React.FC<TacticalButtonProps> = ({
  variant = 'primary',
  size = 'md',
  className = '',
  children,
  onClick,
  ...props
}) => {
  const { playSfx } = useSound();

  const variantClasses = {
    primary:
      'bg-[#FF3B3B] text-white border-[2.5px] border-[#070A12] shadow-[0_4px_0_#7F1D1D,0_10px_22px_rgba(255,59,59,0.4)] hover:bg-[#FF5252] active:shadow-[0_1px_0_#7F1D1D]',
    accent:
      'bg-[#0E2238] text-[#00E5FF] border-[2.5px] border-[#00E5FF] shadow-[0_4px_0_#073B4C,0_10px_22px_rgba(0,229,255,0.28)] hover:bg-[#00E5FF]/20 active:shadow-[0_1px_0_#073B4C]',
    ghost:
      'bg-[#182134] text-[#E2E8F0] border-[2.5px] border-[#070A12] ring-1 ring-inset ring-[#3B4D70] shadow-[0_4px_0_#070A12] hover:bg-[#212D45] hover:text-[#00E5FF] active:shadow-[0_1px_0_#070A12]',
    gold:
      'bg-[#FACC15] text-[#070A12] border-[2.5px] border-[#070A12] shadow-[0_4px_0_#854D0E,0_10px_22px_rgba(250,204,21,0.35)] hover:bg-[#FDE047] active:shadow-[0_1px_0_#854D0E]',
  }[variant];

  const sizeClasses = {
    sm: 'px-3.5 py-1.5 text-xs',
    md: 'px-5 py-2.5 text-sm',
    lg: 'px-7 py-3.5 text-base sm:text-lg',
  }[size];

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    playSfx('click');
    onClick?.(e);
  };

  return (
    <motion.button
      whileHover={{ y: -2, scale: 1.015 }}
      whileTap={{ y: 2, scale: 0.97 }}
      onClick={handleClick}
      className={`font-heading relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-xl font-bold uppercase tracking-wider transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${variantClasses} ${sizeClasses} ${className}`}
      {...(props as any)}
    >
      <span className="pointer-events-none absolute inset-x-2 top-0.5 h-1 rounded-full bg-white/20" />
      {children}
    </motion.button>
  );
};
