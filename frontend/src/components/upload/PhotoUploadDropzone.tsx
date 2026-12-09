import React, { useRef, useState } from 'react';
import { UploadCloud, Camera, Trash2, RefreshCw, ShieldCheck, CheckCircle2, AlertCircle } from 'lucide-react';

const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_SIZE_BYTES = 10 * 1024 * 1024;

interface PhotoUploadDropzoneProps {
  file: File | null;
  previewUrl: string | null;
  consentConfirmed: boolean;
  onConsentChange: (val: boolean) => void;
  onFileSelect: (file: File | null) => void;
  error?: string | null;
  compact?: boolean;
}

export function PhotoUploadDropzone({
  file,
  previewUrl,
  consentConfirmed,
  onConsentChange,
  onFileSelect,
  error,
  compact = false,
}: PhotoUploadDropzoneProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const validateAndAccept = (candidate: File | null | undefined) => {
    if (!candidate) return;
    setLocalError(null);
    if (!ACCEPTED_TYPES.includes(candidate.type)) {
      setLocalError('Unsupported format. Please upload a JPG, JPEG, PNG, or WebP photograph.');
      return;
    }
    if (candidate.size > MAX_SIZE_BYTES) {
      setLocalError('File exceeds the 10 MB maximum size limit.');
      return;
    }
    onFileSelect(candidate);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    validateAndAccept(e.dataTransfer.files?.[0]);
  };

  const displayError = localError || error;

  const uploadZone = (
    <div className="space-y-4">
      <input
        ref={fileInputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        className="hidden"
        aria-label="Upload portrait photograph"
        onChange={(e) => validateAndAccept(e.target.files?.[0])}
      />
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/*"
        capture="user"
        className="hidden"
        aria-label="Capture portrait with camera"
        onChange={(e) => validateAndAccept(e.target.files?.[0])}
      />

      {!previewUrl ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          role="button"
          tabIndex={0}
          onClick={() => fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          className={`group flex cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed px-6 py-12 text-center transition-all ${
            dragging
              ? 'border-[#A78BFA] bg-[#A78BFA]/10 shadow-glow'
              : 'border-border bg-card/70 hover:border-[#A78BFA]/60 hover:bg-card'
          }`}
        >
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-[#A78BFA]/20 to-[#6366F1]/20 text-[#C4B5FD] ring-1 ring-[#A78BFA]/30 transition-transform group-hover:scale-105">
            <UploadCloud className="h-8 w-8" />
          </div>
          <h3 className="mt-5 font-display text-lg font-bold text-foreground">
            Drag & drop your portrait photo here
          </h3>
          <p className="mt-1.5 text-xs text-muted">
            Supported formats: JPG, JPEG, PNG, WebP • Maximum file size: 10 MB
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                fileInputRef.current?.click();
              }}
              className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-xs sm:text-sm"
            >
              <UploadCloud className="h-4 w-4" /> Browse Files
            </button>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                cameraInputRef.current?.click();
              }}
              className="inline-flex items-center gap-2 rounded-xl border border-border bg-elevated px-5 py-2.5 text-xs font-semibold text-foreground hover:border-[#A78BFA]/60 transition-colors sm:text-sm"
            >
              <Camera className="h-4 w-4 text-[#A78BFA]" /> Take a Photo
            </button>
          </div>
        </div>
      ) : (
        <div className="rounded-3xl border border-[#A78BFA]/40 bg-card p-5 shadow-card">
          <div className="overflow-hidden rounded-2xl border border-border bg-surface">
            <img
              src={previewUrl}
              alt="Uploaded portrait preview"
              className="mx-auto max-h-[380px] w-full object-contain"
            />
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#22C55E]/15 px-2.5 py-0.5 text-[11px] font-semibold text-[#22C55E]">
                <CheckCircle2 className="h-3.5 w-3.5" /> Portrait Ready
              </span>
              <p className="mt-1 text-xs text-muted">
                {file?.name || 'Selected Portrait'}
                {file ? ` • ${(file.size / (1024 * 1024)).toFixed(2)} MB` : ''}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-elevated px-3.5 py-2 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Replace Photo
              </button>
              <button
                type="button"
                onClick={() => onFileSelect(null)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-danger/35 bg-danger/10 px-3.5 py-2 text-xs font-semibold text-danger hover:bg-danger/20"
              >
                <Trash2 className="h-3.5 w-3.5" /> Remove Photo
              </button>
            </div>
          </div>
        </div>
      )}

      {displayError && (
        <div role="alert" className="flex items-start gap-2.5 rounded-2xl border border-danger/40 bg-danger/10 p-3.5 text-xs sm:text-sm text-danger">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{displayError}</span>
        </div>
      )}

      {/* Privacy Notice & Explicit Consent Checkbox */}
      <div className="rounded-2xl border border-border bg-card/80 p-4">
        <div className="flex items-center gap-2 text-xs font-semibold text-foreground">
          <ShieldCheck className="h-4 w-4 text-[#22C55E]" /> Privacy Notice & Processing Consent
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-muted">
          Your photograph is stored privately, accessed exclusively via short-lived signed URLs, and
          never shared publicly. Delete it anytime in one click.
        </p>
        <label className="mt-3 flex cursor-pointer items-start gap-2.5 text-xs text-foreground">
          <input
            type="checkbox"
            checked={consentConfirmed}
            onChange={(e) => onConsentChange(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-border accent-[#A78BFA]"
          />
          <span>
            I confirm this is my own photograph or I have explicit consent from the person depicted to process it.
          </span>
        </label>
      </div>
    </div>
  );

  if (compact) return uploadZone;

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="lg:col-span-7">{uploadZone}</div>

      {/* Right Column: Example Suitable Portrait + Quality Guidelines */}
      <div className="lg:col-span-5">
        <div className="h-full rounded-3xl border border-border bg-card p-5">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-bold text-foreground">Photo Quality Guidelines</h4>
            <span className="rounded-full bg-[#A78BFA]/15 px-2.5 py-0.5 text-[10px] font-semibold text-[#C4B5FD]">
              Example Portrait
            </span>
          </div>

          <div className="mt-4 overflow-hidden rounded-2xl border border-border bg-surface">
            <div className="relative aspect-[4/4]">
              <img
                src="/assets/demo/hero-original.jpg"
                alt="Example of a well-lit front-facing portrait"
                className="h-full w-full object-cover"
              />
              <span className="absolute bottom-2.5 left-2.5 rounded-full bg-black/75 px-3 py-1 text-[10px] font-semibold text-[#22C55E] backdrop-blur-md">
                ✓ Ideal Lighting & Framing (Example)
              </span>
            </div>
          </div>

          <ul className="mt-4 space-y-2 text-xs text-muted">
            {[
              'Good lighting — even, natural front light without heavy shadows',
              'Front-facing photograph — neutral head posture facing the camera',
              'Clearly visible face — full head, hairline, and ears unobstructed',
              'One person only — solo portrait with no other faces in frame',
              'Minimal obstructions — remove hats, heavy hoods, or sunglasses',
            ].map((tip) => (
              <li key={tip} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#A78BFA]" />
                <span>{tip}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
