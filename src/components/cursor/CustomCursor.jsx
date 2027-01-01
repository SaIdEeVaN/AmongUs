import React, { useEffect, useRef, useState } from 'react';
import { useReducedMotionPref } from '../../hooks/useReducedMotionPref';

// Custom desktop cursor styled to match the crisp 2D neon-green mini crewmate
// shown in the reference image, with subtle hover/click feedback and zero particle clutter.
export function CustomCursor() {
  const reduced = useReducedMotionPref();
  const [supported, setSupported] = useState(false);
  const [visible, setVisible] = useState(false);
  const [hoverState, setHoverState] = useState('default'); // 'default' | 'pointer' | 'disabled'
  const [pressed, setPressed] = useState(false);

  const cursorRef = useRef(null);
  const posRef = useRef({ x: -100, y: -100 });
  const renderRef = useRef({ x: -100, y: -100 });
  const rafRef = useRef(null);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined;
    const finePointer = window.matchMedia('(pointer: fine) and (hover: hover)');
    const checkSupport = () => setSupported(finePointer.matches && !reduced);
    checkSupport();
    if (finePointer.addEventListener) {
      finePointer.addEventListener('change', checkSupport);
      return () => finePointer.removeEventListener('change', checkSupport);
    }
    return undefined;
  }, [reduced]);

  useEffect(() => {
    if (!supported) {
      document.body.classList.remove('custom-cursor-active');
      return undefined;
    }

    document.body.classList.add('custom-cursor-active');

    const handleMove = (e) => {
      posRef.current = { x: e.clientX, y: e.clientY };
      setVisible(true);

      const target = e.target;
      if (target && target.closest) {
        const disabledEl = target.closest('[disabled], [aria-disabled="true"]');
        const clickableEl = target.closest('a, button, [role="button"], input, select, textarea, label');
        if (disabledEl) setHoverState('disabled');
        else if (clickableEl) setHoverState('pointer');
        else setHoverState('default');
      }
    };

    const handleDown = () => setPressed(true);
    const handleUp = () => setPressed(false);
    const handleLeave = () => setVisible(false);
    const handleEnter = () => setVisible(true);

    const tick = () => {
      // Responsive tracking with very subtle smoothing
      renderRef.current.x += (posRef.current.x - renderRef.current.x) * 0.45;
      renderRef.current.y += (posRef.current.y - renderRef.current.y) * 0.45;
      if (cursorRef.current) {
        cursorRef.current.style.transform = `translate3d(${renderRef.current.x}px, ${renderRef.current.y}px, 0)`;
      }
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    window.addEventListener('pointermove', handleMove, { passive: true });
    window.addEventListener('pointerdown', handleDown, { passive: true });
    window.addEventListener('pointerup', handleUp, { passive: true });
    document.addEventListener('mouseleave', handleLeave);
    document.addEventListener('mouseenter', handleEnter);

    return () => {
      document.body.classList.remove('custom-cursor-active');
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      window.removeEventListener('pointermove', handleMove);
      window.removeEventListener('pointerdown', handleDown);
      window.removeEventListener('pointerup', handleUp);
      document.removeEventListener('mouseleave', handleLeave);
      document.removeEventListener('mouseenter', handleEnter);
    };
  }, [supported]);

  if (!supported) return null;

  const isDisabled = hoverState === 'disabled';
  const isPointer = hoverState === 'pointer';

  const bodyFill = isDisabled ? '#FF3B3E' : '#32E068';
  const bodyShade = isDisabled ? '#B81E24' : '#1BA347';
  const glowColor = isDisabled
    ? 'rgba(255, 59, 62, 0.55)'
    : isPointer
      ? 'rgba(50, 224, 104, 0.75)'
      : 'rgba(50, 224, 104, 0.42)';

  const transformStyle = pressed
    ? 'translate(-35%, -14%) scale(0.86, 0.80) rotate(-6deg)'
    : isPointer
      ? 'translate(-35%, -14%) scale(1.12) rotate(8deg)'
      : 'translate(-35%, -14%) scale(1) rotate(0deg)';

  return (
    <div
      className="no-print pointer-events-none fixed inset-0 z-[120] overflow-hidden"
      aria-hidden="true"
    >
      <div
        ref={cursorRef}
        className={`fixed left-0 top-0 transition-opacity duration-100 ${
          visible ? 'opacity-100' : 'opacity-0'
        }`}
      >
        <div
          style={{
            transform: transformStyle,
            transition: 'transform 140ms cubic-bezier(0.22, 1, 0.36, 1), filter 140ms ease',
            filter: `drop-shadow(0 0 8px ${glowColor}) drop-shadow(0 3px 6px rgba(0,0,0,0.65))`,
          }}
        >
          <svg
            width="28"
            height="34"
            viewBox="0 0 40 48"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            {/* Backpack */}
            <rect
              x="3.5"
              y="18.5"
              width="7.5"
              height="15.5"
              rx="3.2"
              fill={bodyShade}
              stroke="#070B10"
              strokeWidth="2.8"
            />
            {/* Main body silhouette */}
            <path
              d="M10.5 16C10.5 9.65 15.65 4.5 22 4.5H23.2C29.55 4.5 34.7 9.65 34.7 16V37.2C34.7 39.4 32.9 41.2 30.7 41.2H26.4C25.2 41.2 24.3 40.3 24.3 39.1V34.8H19.4V39.1C19.4 40.3 18.5 41.2 17.3 41.2H14.2C12.15 41.2 10.5 39.55 10.5 37.5V16Z"
              fill={bodyShade}
              stroke="#070B10"
              strokeWidth="2.8"
              strokeLinejoin="round"
            />
            {/* Upper bright flat-shaded lighting band */}
            <path
              d="M12.2 16C12.2 10.5 16.6 6.2 22.1 6.2H23.1C28.6 6.2 33 10.5 33 16V27.5C30.2 30.5 24.8 31.8 19.6 31.2C16.2 30.8 13.7 29.4 12.2 27.6V16Z"
              fill={bodyFill}
            />
            {/* Visor glass */}
            <rect
              x="18.2"
              y="12.2"
              width="17.8"
              height="10.4"
              rx="5.2"
              fill="#7EDFF2"
              stroke="#070B10"
              strokeWidth="2.8"
            />
            {/* Visor lower shade */}
            <path
              d="M20.2 19.5C22.4 21.1 29.2 21.6 33.8 19.3C33.3 20.5 32.1 21.2 30.8 21.2H23.4C22 21.2 20.8 20.5 20.2 19.5Z"
              fill="#3E9EB8"
            />
            {/* Visor crisp white shine */}
            <rect
              x="22"
              y="14.2"
              width="9.5"
              height="3.2"
              rx="1.6"
              fill="#E6FBFF"
              fillOpacity="0.95"
            />
          </svg>
        </div>
      </div>
    </div>
  );
}
