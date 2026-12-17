import React from 'react';

/**
 * Custom vector emblem for the AMONG US technical event header.
 */
export const AmongUsBrandMark: React.FC<{ className?: string }> = ({ className = 'w-8 h-8' }) => (
  <svg viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg" className={className}>
    <rect x="2" y="2" width="36" height="36" rx="8" fill="#151C2B" stroke="#FF3B3B" strokeWidth="1.5" />
    <path
      d="M12 15C12 10.5817 15.5817 7 20 7C24.4183 7 28 10.5817 28 15V28C28 29.6569 26.6569 31 25 31H23C21.8954 31 21 30.1046 21 29V26H19V29C19 30.1046 18.1046 31 17 31H15C13.3431 31 12 29.6569 12 28V15Z"
      fill="#FF3B3B"
    />
    <rect x="16" y="12" width="11" height="6.5" rx="3.25" fill="#00E5FF" />
    <path d="M18.5 14H24" stroke="#FFFFFF" strokeWidth="1.5" strokeLinecap="round" opacity="0.85" />
  </svg>
);
