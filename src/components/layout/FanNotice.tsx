import React from 'react';
import { DEMO_MODE } from '@/config/runtimeMode';

/** Shown under every page (App.tsx). Same wording as the event portal. */
export const FanNotice: React.FC = () => (
  <div
    className={`relative z-10 border-t border-[#243047]/60 bg-[#080B14] px-4 pt-5 text-center text-xs leading-relaxed text-[#94A3B8] sm:px-6 ${
      DEMO_MODE ? 'pb-20' : 'pb-5' // room for the floating demo bar
    }`}
  >
    Unofficial fan event. Among Us is a trademark of Innersloth LLC. This event is independent of
    Innersloth and has no official endorsement.
  </div>
);
