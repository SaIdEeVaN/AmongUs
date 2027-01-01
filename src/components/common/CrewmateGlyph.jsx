import React from 'react';

export function CrewmateGlyph({ color = '#00D9F5', size = 28, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M9 21h5v13h-3.2A1.8 1.8 0 0 1 9 32.2V21Z"
        fill={color}
        fillOpacity="0.65"
        stroke="#080D18"
        strokeWidth="1.5"
      />
      <path
        d="M14 16.5C14 10.7 18.6 6 24.4 6h1.2C31.4 6 36 10.7 36 16.5v19.7c0 2.1-1.7 3.8-3.8 3.8H29v-5.2h-7V40h-4.2A3.8 3.8 0 0 1 14 36.2V16.5Z"
        fill={color}
        stroke="#080D18"
        strokeWidth="1.5"
      />
      <rect x="21" y="13.5" width="16.5" height="9.2" rx="4.6" fill="#B8F3FF" stroke="#080D18" strokeWidth="1.5" />
      <rect x="24.5" y="15.3" width="8.5" height="2.6" rx="1.3" fill="#FFFFFF" fillOpacity="0.88" />
    </svg>
  );
}
