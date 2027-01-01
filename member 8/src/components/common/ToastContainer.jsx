import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CheckCircle2, AlertTriangle, Info, ShieldAlert, X } from 'lucide-react';
import { useEvent } from '../../context/EventContext';

const META = {
  success: { icon: CheckCircle2, border: 'border-emerald-400/60', accent: 'text-emerald-300', bg: 'bg-[#081A17]/95' },
  warning: { icon: AlertTriangle, border: 'border-[#F5C928]/60', accent: 'text-[#F9DC6D]', bg: 'bg-[#1B1609]/95' },
  danger: { icon: ShieldAlert, border: 'border-[#FF343E]/70', accent: 'text-[#FF6B72]', bg: 'bg-[#210A0E]/95' },
  info: { icon: Info, border: 'border-[#00D9F5]/55', accent: 'text-[#00D9F5]', bg: 'bg-[#081421]/95' },
};

export function ToastContainer() {
  const { toasts, dismissToast } = useEvent();

  return (
    <div
      className="no-print fixed bottom-4 right-4 z-[90] flex flex-col gap-2.5 w-[min(92vw,360px)] pointer-events-none"
      aria-live="polite"
    >
      <AnimatePresence>
        {toasts.map((toast) => {
          const style = META[toast.variant] || META.info;
          const Icon = style.icon;
          return (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, x: 40, scale: 0.96 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 40, scale: 0.96 }}
              transition={{ duration: 0.22 }}
              className={`pointer-events-auto flex items-start gap-3 rounded-sm border px-3.5 py-3 shadow-2xl backdrop-blur-md ${style.border} ${style.bg}`}
            >
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${style.accent}`} />
              <div className="flex-1 min-w-0">
                {toast.title && (
                  <p className={`font-hud text-xs font-bold uppercase tracking-wider ${style.accent}`}>
                    {toast.title}
                  </p>
                )}
                <p className="text-xs text-slate-200 leading-relaxed">{toast.message}</p>
              </div>
              <button
                type="button"
                onClick={() => dismissToast(toast.id)}
                className="text-slate-400 hover:text-white transition-colors cursor-pointer"
                aria-label="Dismiss notification"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
