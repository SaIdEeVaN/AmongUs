import React, { useId } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { SuitColor } from '@/types';

interface CrewmateSpriteProps {
  variant?: SuitColor;
  facing?: 'left' | 'right';
  pose?: 'idle' | 'walk' | 'impostor-shh' | 'ghost' | 'winner' | 'floating';
  selected?: boolean;
  className?: string;
}

const SUIT_PALETTE: Record<
  SuitColor,
  { base: string; dark: string; highlight: string; glow: string }
> = {
  red: { base: '#E51C23', dark: '#8A0B12', highlight: '#FF6B6B', glow: 'rgba(255, 59, 59, 0.55)' },
  cyan: { base: '#00D8F6', dark: '#007C94', highlight: '#80F3FF', glow: 'rgba(0, 229, 255, 0.55)' },
  lime: { base: '#4ADE80', dark: '#15803D', highlight: '#86EFAC', glow: 'rgba(74, 222, 128, 0.45)' },
  amber: { base: '#F59E0B', dark: '#B45309', highlight: '#FCD34D', glow: 'rgba(245, 158, 11, 0.45)' },
  violet: { base: '#A855F7', dark: '#6B21A8', highlight: '#D8B4FE', glow: 'rgba(168, 85, 247, 0.45)' },
  orange: { base: '#F97316', dark: '#C2410C', highlight: '#FDBA74', glow: 'rgba(249, 115, 22, 0.45)' },
  blue: { base: '#3B82F6', dark: '#1D4ED8', highlight: '#93C5FD', glow: 'rgba(59, 130, 246, 0.45)' },
  pink: { base: '#EC4899', dark: '#9D174D', highlight: '#F9A8D4', glow: 'rgba(236, 72, 153, 0.45)' },
  emerald: { base: '#10B981', dark: '#047857', highlight: '#6EE7B7', glow: 'rgba(16, 185, 129, 0.45)' },
  gold: { base: '#EAB308', dark: '#A16207', highlight: '#FEF08A', glow: 'rgba(234, 179, 8, 0.55)' },
  teal: { base: '#14B8A6', dark: '#0F766E', highlight: '#5EEAD4', glow: 'rgba(20, 184, 166, 0.45)' },
  slate: { base: '#CBD5E1', dark: '#64748B', highlight: '#F8FAFC', glow: 'rgba(203, 213, 225, 0.4)' },
};

/**
 * Animated Among Us-style vector character supporting idle breathing,
 * walking leg cycles, visor reflections, floating ejection, and winner bounce.
 */
export const CrewmateSprite: React.FC<CrewmateSpriteProps> = ({
  variant = 'cyan',
  facing = 'right',
  pose = 'idle',
  selected = false,
  className = 'w-44 h-52',
}) => {
  const uid = useId().replace(/:/g, '');
  const reduceMotion = useReducedMotion();
  const palette = SUIT_PALETTE[variant];
  const visorBase = '#8ED8F8';
  const visorDark = '#3B82A6';
  const isGhost = pose === 'ghost';
  const isWalking = pose === 'walk';

  const flipTransform = facing === 'left' ? 'scale(-1, 1) translate(-220, 0)' : undefined;

  const wrapperAnimate = reduceMotion
    ? undefined
    : pose === 'winner'
      ? { y: [0, -10, 0], scale: [1, 1.03, 1] }
      : pose === 'floating'
        ? { y: [0, -12, 0], rotate: [-4, 4, -4] }
        : pose === 'walk'
          ? { y: [0, -4, 0, -4, 0] }
          : { y: [0, -3, 0] };

  const wrapperTransition = reduceMotion
    ? undefined
    : pose === 'winner'
      ? { duration: 1.4, repeat: Infinity, ease: 'easeInOut' as const }
      : pose === 'floating'
        ? { duration: 4.5, repeat: Infinity, ease: 'easeInOut' as const }
        : pose === 'walk'
          ? { duration: 0.75, repeat: Infinity, ease: 'easeInOut' as const }
          : { duration: 3.2, repeat: Infinity, ease: 'easeInOut' as const };

  return (
    <motion.div
      animate={wrapperAnimate}
      transition={wrapperTransition}
      className={`relative inline-flex items-center justify-center ${className}`}
    >
      {selected && (
        <motion.div
          animate={reduceMotion ? undefined : { scale: [1, 1.08, 1], opacity: [0.65, 1, 0.65] }}
          transition={{ duration: 1.4, repeat: Infinity }}
          className="pointer-events-none absolute -inset-1.5 rounded-2xl border-2 border-[#00E5FF] shadow-[0_0_20px_rgba(0,229,255,0.55)]"
        />
      )}

      <svg
        viewBox="0 0 220 265"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="h-full w-full"
        style={{
          opacity: isGhost ? 0.56 : 1,
          filter: `drop-shadow(0 14px 22px rgba(0,0,0,0.72)) drop-shadow(0 0 18px ${palette.glow})`,
        }}
        aria-label={`${variant} Among Us character`}
      >
        <defs>
          <linearGradient id={`body-${uid}`} x1="40" y1="24" x2="170" y2="230" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={palette.highlight} />
            <stop offset="32%" stopColor={palette.base} />
            <stop offset="100%" stopColor={palette.dark} />
          </linearGradient>

          <linearGradient id={`pack-${uid}`} x1="20" y1="75" x2="72" y2="180" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={palette.base} />
            <stop offset="100%" stopColor={palette.dark} />
          </linearGradient>

          <linearGradient id={`visor-${uid}`} x1="92" y1="54" x2="172" y2="112" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#E0F7FF" />
            <stop offset="38%" stopColor={visorBase} />
            <stop offset="100%" stopColor={visorDark} />
          </linearGradient>

          <radialGradient id={`floor-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={palette.glow} />
            <stop offset="100%" stopColor="rgba(0,0,0,0)" />
          </radialGradient>
        </defs>

        {!isGhost && pose !== 'floating' && (
          <ellipse cx="114" cy="246" rx="68" ry="13" fill={`url(#floor-${uid})`} />
        )}

        <g transform={flipTransform}>
          {pose === 'winner' && (
            <path
              d="M92 28L102 6L122 20L138 2L152 20L168 8L164 30H92Z"
              fill="#FACC15"
              stroke="#090D16"
              strokeWidth="4.5"
              strokeLinejoin="round"
            />
          )}

          {/* Backpack */}
          <path
            d="M36 88C36 74.7452 46.7452 64 60 64H74V176H54C44.0589 176 36 167.941 36 158V88Z"
            fill={`url(#pack-${uid})`}
            stroke="#090D16"
            strokeWidth="6.5"
            strokeLinejoin="round"
          />
          <path
            d="M44 88C44 80 50 74 58 74H65"
            stroke={palette.highlight}
            strokeWidth="3.5"
            strokeLinecap="round"
            opacity="0.7"
          />

          {/* Main Body & Animated Walking Legs */}
          {isGhost ? (
            <path
              d="M66 96C66 52.9218 92.8629 24 128 24C163.137 24 184 52.9218 184 96V208C174 195 162 216 149 205C136 194 124 218 110 205C96 192 80 214 66 202V96Z"
              fill={`url(#body-${uid})`}
              stroke="#090D16"
              strokeWidth="6.5"
              strokeLinejoin="round"
            />
          ) : (
            <g>
              {/* Left Leg */}
              <motion.g
                animate={
                  isWalking && !reduceMotion ? { rotate: [-14, 14, -14], y: [0, -3, 0] } : undefined
                }
                transition={{ duration: 0.75, repeat: Infinity, ease: 'easeInOut' }}
                style={{ originX: '92px', originY: '190px' }}
              >
                <rect
                  x="70"
                  y="186"
                  width="44"
                  height="54"
                  rx="16"
                  fill={palette.dark}
                  stroke="#090D16"
                  strokeWidth="6.5"
                />
              </motion.g>

              {/* Right Leg */}
              <motion.g
                animate={
                  isWalking && !reduceMotion ? { rotate: [14, -14, 14], y: [-3, 0, -3] } : undefined
                }
                transition={{ duration: 0.75, repeat: Infinity, ease: 'easeInOut' }}
                style={{ originX: '156px', originY: '190px' }}
              >
                <rect
                  x="134"
                  y="186"
                  width="44"
                  height="54"
                  rx="16"
                  fill={palette.base}
                  stroke="#090D16"
                  strokeWidth="6.5"
                />
              </motion.g>

              {/* Upper Torso */}
              <path
                d="M66 96C66 52.9218 92.8629 24 128 24C163.137 24 184 52.9218 184 96V184C184 196 176 203 163 203H85C72 203 66 195 66 183V96Z"
                fill={`url(#body-${uid})`}
                stroke="#090D16"
                strokeWidth="6.5"
                strokeLinejoin="round"
              />
            </g>
          )}

          {/* Helmet Highlight */}
          <path
            d="M84 58C95 38 114 32 136 33C152 34 164 43 171 57"
            stroke={palette.highlight}
            strokeWidth="4.5"
            strokeLinecap="round"
            opacity="0.78"
          />

          {/* Visor + Animated Specular Reflection */}
          <rect
            x="96"
            y="58"
            width="82"
            height="46"
            rx="22"
            fill={`url(#visor-${uid})`}
            stroke="#090D16"
            strokeWidth="6"
          />
          <g className="animate-visor-shimmer">
            <path
              d="M114 68H154C160 68 164 72 164 76C164 78 160 80 154 80H114C108 80 105 78 105 75C105 71 108 68 114 68Z"
              fill="#FFFFFF"
              opacity="0.78"
            />
            <ellipse cx="160" cy="88" rx="6" ry="3.5" fill="#FFFFFF" opacity="0.48" />
          </g>

          {!isGhost && (
            <path
              d="M78 166C95 178 148 179 172 166"
              stroke={palette.dark}
              strokeWidth="4"
              strokeLinecap="round"
              opacity="0.5"
            />
          )}

          {pose === 'impostor-shh' && (
            <g>
              <rect
                x="146"
                y="102"
                width="20"
                height="38"
                rx="10"
                fill={palette.base}
                stroke="#090D16"
                strokeWidth="5"
              />
              <circle cx="156" cy="108" r="7" fill={palette.highlight} opacity="0.65" />
            </g>
          )}
        </g>
      </svg>
    </motion.div>
  );
};
