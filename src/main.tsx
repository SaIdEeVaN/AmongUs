import React from 'react';
import ReactDOM from 'react-dom/client';
import '@fontsource-variable/fredoka';
import '@fontsource-variable/nunito';
import '@fontsource/bangers';
import '@fontsource/jetbrains-mono';
import './index.css';
import App from './App';
import { ErrorBoundary } from '@/components/ui/ErrorBoundary';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>,
);
