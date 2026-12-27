import React from 'react';
import { motion } from 'framer-motion';

export type BackgroundScene =
  | 'bridge'
  | 'corridor'
  | 'lobby'
  | 'crewmate'
  | 'impostor'
  | 'meeting'
  | 'elimination'
  | 'podium';

interface SpaceshipBridgeBackgroundProps {
  variant?: 'default' | 'crewmate' | 'impostor' | 'meeting' | 'victory';
  scene?: BackgroundScene;
  scrim?: 'none' | 'light' | 'medium' | 'heavy';
}

export const SCENE_URL_MAP: Record<BackgroundScene, string> = {
  bridge: '/assets/backgrounds/hero-background.webp',
  corridor: '/assets/backgrounds/corridor.webp',
  lobby: '/assets/backgrounds/lobby.webp',
  crewmate: '/assets/backgrounds/crewmate.webp',
  impostor: '/assets/backgrounds/impostor.webp',
  meeting: '/assets/backgrounds/meeting-room.webp',
  elimination: '/assets/backgrounds/elimination.webp',
  podium: '/assets/backgrounds/podium.webp',
};

const PARTICLES = [
  { left: '14%', top: '26%', delay: 0, dur: 6 },
  { left: '26%', top: '68%', delay: 1.1, dur: 7 },
  { left: '44%', top: '36%', delay: 0.6, dur: 5.5 },
  { left: '58%', top: '72%', delay: 2.0, dur: 6.5 },
  { left: '72%', top: '28%', delay: 1.4, dur: 7.5 },
  { left: '84%', top: '58%', delay: 0.4, dur: 6.2 },
];

/**
 * Full-screen fixed background layer positioned at z-0 (above body #0B0F1A,
 * below relative z-10 page content) so supplied artwork is always visible.
 */
export const SpaceshipBridgeBackground: React.FC<SpaceshipBridgeBackgroundProps> = ({
  variant = 'default',
  scene = 'bridge',
  scrim = 'light',
}) => {
  const imageSrc = SCENE_URL_MAP[scene];

  const scrimClass = {
    none: 'bg-transparent',
    light: 'bg-[#070B14]/15',
    medium: 'bg-[#070B14]/32',
    heavy: 'bg-[#070B14]/52',
  }[scrim];

  const variantWash = {
    default: 'from-[#FF3B3B]/8 via-transparent to-[#00E5FF]/8',
    crewmate: 'from-[#00E5FF]/14 via-transparent to-[#00E5FF]/14',
    impostor: 'from-[#FF3B3B]/18 via-transparent to-[#FF3B3B]/14',
    meeting: 'from-[#FF3B3B]/14 via-transparent to-[#FF3B3B]/14',
    victory: 'from-[#FACC15]/12 via-transparent to-[#00E5FF]/10',
  }[variant];

  const particleColor =
    variant === 'impostor' || variant === 'meeting'
      ? '#FF3B3B'
      : variant === 'victory'
        ? '#FACC15'
        : '#00E5FF';

  return (
    <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#0B0F1A]">
      <img
        src={imageSrc}
        alt=""
        aria-hidden="true"
        loading="eager"
        decoding="async"
        className="h-full w-full select-none object-cover object-center"
      />

      {/* Light edge-preserving scrim */}
      <div className={`absolute inset-0 ${scrimClass}`} />
      <div className={`absolute inset-0 bg-gradient-to-r ${variantWash}`} />

      {PARTICLES.map((p, idx) => (
        <motion.span
          key={idx}
          className="absolute h-1 w-1 rounded-full"
          style={{
            left: p.left,
            top: p.top,
            backgroundColor: idx % 2 === 0 ? particleColor : '#E2E8F0',
            boxShadow: `0 0 8px ${particleColor}`,
          }}
          animate={{ y: [0, -16, 0], opacity: [0.2, 0.85, 0.2] }}
          transition={{ duration: p.dur, delay: p.delay, repeat: Infinity, ease: 'easeInOut' }}
        />
      ))}

      <div className="scanlines absolute inset-0 opacity-20" />
    </div>
  );
};
