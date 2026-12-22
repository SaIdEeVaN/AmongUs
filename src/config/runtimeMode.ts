/**
 * True in `npm run dev` and in a build made with VITE_APP_MODE=demo. Every demo shortcut (demo codes,
 * persona switcher, simulated votes, quick-fill sign-in) sits behind this constant. It is a build-time
 * literal, so the bundler drops the gated code from a production build.
 */
export const DEMO_MODE: boolean = __DEMO_MODE__;

export const RUNTIME_CONFIG = {
  /** The prototype's own API (server/src), used only for organizer sign-in in a production build. */
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '',
  // Separate storage keys, so demo state never reaches a production build on the same address.
  // The version changes when the sample data does: saved copies would keep the old text.
  stateStorageKey: DEMO_MODE ? 'among_us_platform_demo_v2' : 'among_us_platform_state_v2',
  prodTokenKey: 'among_us_prod_token_v1',
} as const;
