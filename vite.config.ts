import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig(({ mode }) => {
  // One switch for every demo shortcut: `npm run dev`, or an explicit VITE_APP_MODE=demo.
  // It is a compile-time constant, so a production build does not even contain the demo codes.
  // VITE_APP_MODE=production turns the shortcuts off in the dev server too.
  const { VITE_APP_MODE: appMode = '' } = loadEnv(mode, '.', 'VITE_');
  if (!['', 'demo', 'production'].includes(appMode)) {
    throw new Error(`VITE_APP_MODE must be "demo" or "production", not "${appMode}".`);
  }
  const demo = appMode ? appMode === 'demo' : mode === 'development';

  return {
    plugins: [react(), tailwindcss()],
    define: { __DEMO_MODE__: JSON.stringify(demo) },
    resolve: {
      alias: {
        '@': '/src',
      },
    },
    server: {
      port: 5173,
      proxy: {
        '/api': 'http://127.0.0.1:8000',
        '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
      },
    },
  };
});
