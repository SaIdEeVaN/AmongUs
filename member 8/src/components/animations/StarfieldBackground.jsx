import React, { useMemo } from 'react';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';
import room from '../../assets/room.jpg';
import winners from '../../assets/winners.jpg';

const IMAGES = { room, winners };

export function StarfieldBackground({ intensity = 'normal', image = 'room' }) {
  const reduced = useReducedMotionPref();

  const stars = useMemo(() => {
    const count = intensity === 'high' ? 68 : 44;
    return Array.from({ length: count }, (_, idx) => {
      const seed = (idx * 9301 + 49297) % 233280;
      const rand1 = seed / 233280;
      const rand2 = ((idx * 4231 + 17291) % 233280) / 233280;
      const rand3 = ((idx * 7919 + 8123) % 233280) / 233280;
      return {
        id: idx,
        left: `${(rand1 * 100).toFixed(2)}%`,
        top: `${(rand2 * 100).toFixed(2)}%`,
        size: rand3 > 0.82 ? 3 : rand3 > 0.45 ? 2 : 1.5,
        opacity: 0.25 + rand3 * 0.65,
        tint: idx % 11 === 0 ? '#00D9F5' : idx % 17 === 0 ? '#F5C928' : '#F5F5F5',
        duration: `${4 + (idx % 6) * 1.4}s`,
        delay: `${(idx % 7) * 0.55}s`,
      };
    });
  }, [intensity]);

  return (
    <div
      className="no-print pointer-events-none fixed inset-0 z-0 overflow-hidden"
      aria-hidden="true"
    >
      <div
        className="absolute inset-0 bg-cover bg-center"
        style={{ backgroundImage: `url(${IMAGES[image]})` }}
      />
      <div className={`absolute inset-0 ${image === 'winners' ? 'bg-black/15' : 'bg-black/45'}`} />

      {/* Subtle command grid */}
      <div className="absolute inset-0 hud-grid-bg opacity-65" />

      {/* Ambient left-red / right-cyan spaceship corridor glows matching reference */}
      <div
        className={`absolute top-1/4 -left-24 h-[460px] w-[460px] rounded-full bg-[#FF343E]/12 blur-[120px] ${
          reduced ? '' : 'animate-drift'
        }`}
      />
      <div
        className={`absolute top-1/4 -right-24 h-[460px] w-[460px] rounded-full bg-[#00D9F5]/12 blur-[120px] ${
          reduced ? '' : 'animate-drift'
        }`}
        style={{ animationDelay: '-7s' }}
      />

      {/* Starfield particles */}
      {stars.map((s) => (
        <span
          key={s.id}
          className="absolute rounded-full"
          style={{
            left: s.left,
            top: s.top,
            width: s.size,
            height: s.size,
            backgroundColor: s.tint,
            opacity: s.opacity,
            boxShadow: s.size >= 3 ? `0 0 8px ${s.tint}` : 'none',
            animation: reduced ? 'none' : `pulse ${s.duration} ease-in-out ${s.delay} infinite`,
          }}
        />
      ))}
    </div>
  );
}
