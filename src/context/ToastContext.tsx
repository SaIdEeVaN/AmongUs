import React, { createContext, useCallback, useContext, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CheckCircle2, AlertTriangle, Info, ShieldAlert, X } from 'lucide-react';

export type ToastTone = 'success' | 'danger' | 'cyan' | 'gold';

interface GameToastItem {
  id: string;
  title: string;
  message?: string;
  tone: ToastTone;
}

interface ToastContextValue {
  pushToast: (title: string, message?: string, tone?: ToastTone) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<GameToastItem[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback((title: string, message?: string, tone: ToastTone = 'cyan') => {
    const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev.slice(-2), { id, title, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}

      {/* Among Us HUD Notification Stack */}
      <div className="pointer-events-none fixed left-1/2 top-20 z-50 flex w-full max-w-md -translate-x-1/2 flex-col gap-2 px-4">
        <AnimatePresence>
          {toasts.map((toast) => {
            const styles = {
              success: 'border-emerald-400 bg-[#0D1E1B]/95 text-emerald-300',
              danger: 'border-[#FF3B3B] bg-[#220E14]/95 text-[#FF6B6B]',
              cyan: 'border-[#00E5FF] bg-[#0C1829]/95 text-[#00E5FF]',
              gold: 'border-[#FACC15] bg-[#1E1A0E]/95 text-[#FACC15]',
            }[toast.tone];

            const Icon =
              toast.tone === 'success'
                ? CheckCircle2
                : toast.tone === 'danger'
                  ? AlertTriangle
                  : toast.tone === 'gold'
                    ? ShieldAlert
                    : Info;

            return (
              <motion.div
                key={toast.id}
                initial={{ opacity: 0, y: -18, scale: 0.94 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -14, scale: 0.95 }}
                transition={{ duration: 0.22 }}
                className={`pointer-events-auto flex items-start justify-between gap-3 rounded-xl border-2 px-4 py-3 shadow-[0_6px_0_#070A12,0_14px_32px_rgba(0,0,0,0.65)] backdrop-blur-md ${styles}`}
              >
                <div className="flex items-start gap-2.5">
                  <Icon className="mt-0.5 h-5 w-5 shrink-0" />
                  <div>
                    <div className="font-display text-base tracking-wider uppercase">
                      {toast.title}
                    </div>
                    {toast.message && (
                      <p className="text-xs font-semibold text-[#E2E8F0]">{toast.message}</p>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => removeToast(toast.id)}
                  className="text-[#94A3B8] hover:text-white"
                  aria-label="Dismiss notification"
                >
                  <X className="h-4 w-4" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
