import React, { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Download, X } from 'lucide-react';
import { BeforeAfterSlider } from './BeforeAfterSlider';

interface ImageComparisonModalProps {
  open: boolean;
  originalUrl: string;
  generatedUrl: string;
  hairstyleName: string;
  isMock?: boolean;
  onDownload?: () => void;
  onClose: () => void;
}

export function ImageComparisonModal({
  open,
  originalUrl,
  generatedUrl,
  hairstyleName,
  isMock,
  onDownload,
  onClose,
}: ImageComparisonModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[80] flex items-center justify-center bg-black/85 p-4 backdrop-blur-md sm:p-6"
          role="dialog"
          aria-modal="true"
          aria-label={`Before and after comparison for ${hairstyleName}`}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            className="relative max-h-[94vh] w-full max-w-4xl overflow-y-auto rounded-3xl border border-border bg-card p-5 shadow-card sm:p-6"
          >
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#A78BFA]">
                  Interactive Comparison
                </span>
                <h2 className="font-display text-xl font-bold text-foreground">{hairstyleName}</h2>
              </div>
              <div className="flex items-center gap-2">
                {onDownload && (
                  <button
                    type="button"
                    onClick={onDownload}
                    className="accent-button inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </button>
                )}
                <button
                  type="button"
                  aria-label="Close comparison modal"
                  onClick={onClose}
                  className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated text-muted hover:text-foreground"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            <BeforeAfterSlider
              originalUrl={originalUrl}
              generatedUrl={generatedUrl}
              hairstyleName={hairstyleName}
              isMock={isMock}
            />
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
