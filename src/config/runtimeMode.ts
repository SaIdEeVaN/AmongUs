export type AppRuntimeMode = 'demo' | 'production';

const rawMode = (import.meta.env.VITE_APP_MODE || 'demo').toLowerCase();

export const RUNTIME_CONFIG = {
  mode: (rawMode === 'production' ? 'production' : 'demo') as AppRuntimeMode,
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:4000/api/v1',
  socketUrl: import.meta.env.VITE_SOCKET_URL || 'http://localhost:4000',
  // Strictly isolated storage keys so demo state never leaks into production sessions
  demoStorageKey: 'among_us_platform_demo_v1',
  prodTokenKey: 'among_us_prod_token_v1',
} as const;

export function isProductionMode(): boolean {
  return RUNTIME_CONFIG.mode === 'production';
}
