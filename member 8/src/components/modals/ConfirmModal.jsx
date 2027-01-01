import React, { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle, ShieldAlert, X } from 'lucide-react';
import { NeonButton } from '../common/NeonButton';

export function ConfirmModal({
  open,
  title,
  message,
  confirmLabel = 'Confirm Action',
  cancelLabel = 'Cancel',
  variant = 'danger', // 'danger' | 'warning' | 'cyan'
  requirePhrase = null,
  phraseValue = '',
  onPhraseChange = null,
  onConfirm,
  onClose,
}) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const phraseMismatch = requirePhrase && phraseValue.trim().toUpperCase() !== requirePhrase.toUpperCase();
  const Icon = variant === 'danger' ? ShieldAlert : AlertTriangle;
  const accentText =
    variant === 'danger' ? 'text-[#FF6B72]' : variant === 'warning' ? 'text-[#F9DC6D]' : 'text-[#00D9F5]';
  const borderClass =
    variant === 'danger'
      ? 'border-[#FF343E]/65 shadow-[0_0_50px_rgba(255,52,62,0.22)]'
      : variant === 'warning'
        ? 'border-[#F5C928]/60 shadow-[0_0_40px_rgba(245,201,40,0.18)]'
        : 'border-[#00D9F5]/55 shadow-[0_0_40px_rgba(0,217,245,0.2)]';

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-modal-title"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-[#04070D]/80 backdrop-blur-sm"
            onClick={onClose}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.94, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            className={`relative z-10 w-full max-w-md rounded-md border bg-[#0D1424] p-6 ${borderClass}`}
          >
            <button
              type="button"
              onClick={onClose}
              aria-label="Close modal"
              className="absolute right-4 top-4 text-slate-400 hover:text-white transition-colors cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>

            <div className="flex items-start gap-3 mb-4">
              <div
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-sm border border-current/40 bg-current/10 ${accentText}`}
              >
                <Icon className="h-5 w-5" />
              </div>
              <div>
                <p className={`font-hud text-[10px] font-bold uppercase tracking-[0.2em] ${accentText}`}>
                  Confirmation Required
                </p>
                <h2 id="confirm-modal-title" className="font-display-italic text-2xl text-white mt-0.5">
                  {title}
                </h2>
              </div>
            </div>

            <div className="text-sm text-slate-300 leading-relaxed mb-5">{message}</div>

            {requirePhrase && (
              <div className="mb-5">
                <label className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Type <span className="text-white font-bold">{requirePhrase}</span> to authorize
                </label>
                <input
                  type="text"
                  value={phraseValue}
                  onChange={(e) => onPhraseChange && onPhraseChange(e.target.value)}
                  placeholder={requirePhrase}
                  className="w-full rounded-sm border border-white/20 bg-[#080D18] px-3 py-2 font-mono-hud text-sm text-white focus:border-[#FF343E] focus:outline-none"
                />
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5">
              <NeonButton variant="ghost" size="sm" onClick={onClose} sfx="click">
                {cancelLabel}
              </NeonButton>
              <NeonButton
                variant={variant === 'danger' ? 'solidDanger' : variant === 'warning' ? 'solidGold' : 'solidCyan'}
                size="sm"
                disabled={Boolean(phraseMismatch)}
                sfx={variant === 'danger' ? 'alarm' : 'approve'}
                onClick={() => {
                  onConfirm();
                  onClose();
                }}
              >
                {confirmLabel}
              </NeonButton>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
