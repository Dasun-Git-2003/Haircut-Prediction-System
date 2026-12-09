import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { CheckCircle2, Loader2, Sparkles, AlertCircle, XCircle, ArrowLeft, RefreshCw } from 'lucide-react';
import { PhotoUploadDropzone } from '@/components/upload/PhotoUploadDropzone';
import { LandmarkOverlayPanel } from '@/components/analysis/LandmarkOverlayCanvas';
import { DEFAULT_PREFERENCES, PreferencesForm } from '@/components/hairstyles/PreferencesForm';
import { extractErrorMessage, resolveApiImageUrl, studioApi } from '@/services/api';
import { useToast } from '@/context/ToastContext';
import type { AnalysisResponse, FaceShape, GenerationStatusResponse, UserPreferences } from '@/types';

const STEPS = [
  { id: 1, title: 'Upload Photo' },
  { id: 2, title: 'Face Analysis' },
  { id: 3, title: 'Preferences' },
  { id: 4, title: 'Generate' },
  { id: 5, title: 'Results' },
];

export function StudioWizardPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { notify } = useToast();
  const preselectedHairstyleId = searchParams.get('hairstyleId');

  const [step, setStep] = useState(1);
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences>(DEFAULT_PREFERENCES);
  const [recommendationCount, setRecommendationCount] = useState(2);

  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [genStatus, setGenStatus] = useState<GenerationStatusResponse | null>(null);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  // Poll live backend generation status during Step 4 (revealing completed images progressively)
  useEffect(() => {
    if (step !== 4 || !sessionId) return;
    let active = true;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const status = await studioApi.getGenerationStatus(sessionId);
        if (!active) return;
        setGenStatus(status);
        if (['COMPLETED', 'PARTIALLY_COMPLETED', 'FAILED', 'CANCELLED'].includes(status.generation_status)) {
          if (status.generation_status === 'COMPLETED' || status.generation_status === 'PARTIALLY_COMPLETED') {
            window.setTimeout(() => {
              if (active) navigate(`/results/${sessionId}`);
            }, 900);
          }
          return;
        }
        timer = window.setTimeout(poll, 1400);
      } catch (err) {
        if (active) setError(extractErrorMessage(err));
      }
    };

    poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [step, sessionId, navigate]);

  const handleUploadAndAnalyze = async () => {
    if (!file) {
      setError('Please select or capture a portrait photograph first.');
      return;
    }
    if (!consent) {
      setError('Please confirm permission to upload and process this photograph.');
      return;
    }
    setError(null);
    setBusy(true);
    try {
      setBusyLabel('Validating photograph & detecting single face...');
      const uploaded = await studioApi.uploadImage(file, consent);
      setSessionId(uploaded.session_id);

      setBusyLabel('Extracting 478 MediaPipe landmarks & hair characteristics...');
      const analyzed = await studioApi.runAnalysis(uploaded.session_id);
      setAnalysis(analyzed);
      setStep(2);
      notify('success', 'Face Analysis Complete', `Estimated face shape: ${analyzed.face_shape || 'Reviewed'}`);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not analyze photograph.'));
    } finally {
      setBusy(false);
      setBusyLabel('');
    }
  };

  const handleSaveAnalysis = async (patch: {
    face_shape: FaceShape;
    hair_analysis: {
      hair_type: string;
      hair_length: string;
      hair_colour: string;
      hair_volume: string;
      current_style: string;
    };
  }) => {
    if (!sessionId) return;
    setError(null);
    setBusy(true);
    try {
      const updated = await studioApi.patchAnalysis(sessionId, patch);
      setAnalysis(updated);
      setStep(3);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleRunRecommendationsAndTryOn = async (selectedPrefs: UserPreferences) => {
    if (!sessionId) return;
    setError(null);
    setBusy(true);
    try {
      setStep(4);
      setBusyLabel('Creating personalized hairstyle recommendations...');
      await studioApi.patchAnalysis(sessionId, { user_preferences: selectedPrefs });

      if (preselectedHairstyleId) {
        await studioApi.createRecommendations(sessionId, {
          count: Math.max(2, recommendationCount),
          user_preferences: selectedPrefs,
          exclude_hairstyle_ids: [preselectedHairstyleId],
        });
        await studioApi.startGeneration(sessionId, { hairstyle_ids: [preselectedHairstyleId] });
        await studioApi.startGeneration(sessionId, {});
      } else {
        await studioApi.createRecommendations(sessionId, {
          count: Math.max(2, recommendationCount),
          user_preferences: selectedPrefs,
        });
        await studioApi.startGeneration(sessionId, {});
      }
      setBusyLabel('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to start hairstyle generation.'));
      setStep(3);
    } finally {
      setBusy(false);
    }
  };

  const handleRetryFromStep4 = async () => {
    if (!sessionId) return;
    setError(null);
    try {
      await studioApi.retryGeneration(sessionId);
      setGenStatus(null);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      {/* 5-Step Horizontal Progress Stepper */}
      <ol className="mb-8 grid grid-cols-5 gap-1.5 sm:gap-3" aria-label="Analysis progress">
        {STEPS.map((s) => {
          const done = step > s.id;
          const active = step === s.id;
          return (
            <li
              key={s.id}
              className={`flex items-center gap-2 rounded-2xl border px-2.5 py-2.5 text-[11px] font-semibold transition-all sm:px-3.5 sm:text-xs ${
                active
                  ? 'border-[#A78BFA] bg-gradient-to-r from-[#A78BFA]/20 to-[#6366F1]/15 text-foreground shadow-sm'
                  : done
                  ? 'border-[#22C55E]/40 bg-[#22C55E]/10 text-[#22C55E]'
                  : 'border-border bg-card text-muted'
              }`}
            >
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                  done
                    ? 'bg-[#22C55E] text-[#09090B]'
                    : active
                    ? 'bg-gradient-to-br from-[#A78BFA] to-[#6366F1] text-white'
                    : 'bg-elevated text-muted'
                }`}
              >
                {done ? '✓' : s.id}
              </span>
              <span className="hidden truncate sm:inline">{s.title}</span>
            </li>
          );
        })}
      </ol>

      {error && (
        <div role="alert" className="mb-6 flex items-start gap-2.5 rounded-2xl border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <AnimatePresence mode="wait">
        {/* STEP 1 — UPLOAD PHOTO */}
        {step === 1 && (
          <motion.div
            key="step-1"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.25 }}
            className="space-y-6"
          >
            <div>
              <span className="text-xs font-bold uppercase tracking-[0.16em] text-[#A78BFA]">
                Step 01 of 05
              </span>
              <h1 className="mt-1 font-display text-3xl font-bold text-foreground">
                Let's Start with Your Photo
              </h1>
              <p className="mt-1.5 text-sm text-muted">
                Upload a clear photograph so our AI can discover hairstyles that suit you.
              </p>
              {preselectedHairstyleId && (
                <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-[#A78BFA]/15 px-3 py-1 text-xs font-medium text-[#C4B5FD]">
                  <Sparkles className="h-3.5 w-3.5" /> Selected style ({preselectedHairstyleId}) will be applied alongside personalized matches
                </p>
              )}
            </div>

            <PhotoUploadDropzone
              file={file}
              previewUrl={previewUrl}
              consentConfirmed={consent}
              onConsentChange={setConsent}
              onFileSelect={(f) => {
                setError(null);
                setFile(f);
              }}
            />

            <div className="flex justify-end">
              <button
                type="button"
                disabled={!file || !consent || busy}
                onClick={handleUploadAndAnalyze}
                className="accent-button inline-flex items-center gap-2 rounded-2xl px-7 py-3.5 text-sm"
              >
                {busy ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {busyLabel || 'Analyzing...'}
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" /> Analyze My Face
                  </>
                )}
              </button>
            </div>
          </motion.div>
        )}

        {/* STEP 2 — AI FACE ANALYSIS */}
        {step === 2 && analysis && (
          <motion.div
            key="step-2"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.25 }}
            className="space-y-6"
          >
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-[#A78BFA]">
                  Step 02 of 05
                </span>
                <h1 className="mt-1 font-display text-3xl font-bold text-foreground">
                  Discover What Makes Your Features Unique
                </h1>
                <p className="mt-1.5 text-sm text-muted">
                  Review your facial proportion measurements and detected hair profile. Adjust anything before choosing preferences.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setStep(1)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-card px-3.5 py-2 text-xs font-semibold text-muted hover:text-foreground"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Change Photo
              </button>
            </div>

            <LandmarkOverlayPanel
              analysis={analysis}
              onSaveEdits={handleSaveAnalysis}
              saving={busy}
            />

            <div className="rounded-2xl border border-[#A78BFA]/25 bg-[#A78BFA]/5 p-5 text-xs leading-relaxed text-muted">
              <strong className="text-foreground">How this analysis helps recommend hairstyles:</strong>{' '}
              Normalized jawline, cheekbone, and forehead ratios guide where volume or tapering creates visual balance, while your natural hair texture and length ensure suggested cuts are realistic and achievable.
            </div>
          </motion.div>
        )}

        {/* STEP 3 — PREFERENCES */}
        {step === 3 && (
          <motion.div
            key="step-3"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.25 }}
            className="space-y-5"
          >
            <button
              type="button"
              onClick={() => setStep(2)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-foreground"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Face Analysis
            </button>
            <PreferencesForm
              value={preferences}
              onChange={setPreferences}
              recommendationCount={recommendationCount}
              onRecommendationCountChange={setRecommendationCount}
              onSubmit={handleRunRecommendationsAndTryOn}
              onSkip={() => handleRunRecommendationsAndTryOn(DEFAULT_PREFERENCES)}
              submitting={busy}
              submitLabel="Generate My New Look"
            />
          </motion.div>
        )}

        {/* STEP 4 — LIVE AI GENERATION STUDIO */}
        {step === 4 && (
          <motion.div
            key="step-4"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.25 }}
            className="rounded-3xl border border-border bg-card p-6 sm:p-10"
          >
            <div className="text-center">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#A78BFA]/35 bg-[#A78BFA]/10 px-3.5 py-1 text-xs font-semibold text-[#C4B5FD]">
                <Sparkles className="h-3.5 w-3.5 animate-pulse" />
                {genStatus?.generation_status === 'COMPLETED'
                  ? 'Virtual Try-On Complete'
                  : 'AI Virtual Try-On In Progress'}
              </span>
              <h1 className="mt-4 font-display text-2xl font-bold text-foreground sm:text-3xl">
                We're creating your new look. Great style takes a moment.
              </h1>
              <p className="mt-2 text-sm text-muted">
                {busyLabel || genStatus?.current_stage || 'Applying personalized hairstyles directly onto your original portrait...'}
              </p>
            </div>

            {/* Three-Card Live Progress Stage: Center Original with Scanning Border + Flanking Progressive Result Slots */}
            <div className="mt-8 grid items-center gap-6 md:grid-cols-3">
              {/* Progressive Slot 1 */}
              {(() => {
                const img0 = genStatus?.generated_images?.[0];
                return (
                  <div className="overflow-hidden rounded-3xl border border-border bg-surface p-3">
                    <div className="relative aspect-[3/4] overflow-hidden rounded-2xl bg-elevated">
                      {img0?.image_url ? (
                        <img
                          src={resolveApiImageUrl(img0.image_url)}
                          alt={img0.hairstyle_name}
                          className="h-full w-full object-cover"
                        />
                      ) : img0?.generation_status === 'FAILED' ? (
                        <div className="flex h-full flex-col items-center justify-center p-4 text-center">
                          <XCircle className="h-7 w-7 text-danger" />
                          <p className="mt-2 text-xs text-danger">{img0.error_message || 'Generation failed'}</p>
                        </div>
                      ) : (
                        <div className="skeleton-shimmer flex h-full flex-col items-center justify-center p-4 text-center">
                          <Loader2 className="h-6 w-6 animate-spin text-[#A78BFA]" />
                          <p className="mt-2.5 text-xs font-medium text-muted">Applying Hairstyle 01...</p>
                        </div>
                      )}
                    </div>
                    <p className="mt-2.5 truncate text-center text-xs font-semibold text-foreground">
                      {img0?.hairstyle_name || 'Recommended Style 01'}
                    </p>
                  </div>
                );
              })()}

              {/* Center Original Portrait with Animated Violet Scanning Line */}
              <div className="overflow-hidden rounded-3xl border-2 border-[#A78BFA]/60 bg-surface p-3 shadow-glow">
                <div className="relative aspect-[3/4] overflow-hidden rounded-2xl bg-elevated">
                  {(analysis?.original_image_url || previewUrl) && (
                    <img
                      src={analysis?.original_image_url ? resolveApiImageUrl(analysis.original_image_url) : previewUrl!}
                      alt="Original identity reference"
                      className="h-full w-full object-cover"
                    />
                  )}
                  {genStatus?.generation_status !== 'COMPLETED' && genStatus?.generation_status !== 'FAILED' && (
                    <div className="pointer-events-none absolute inset-x-0 top-0 h-1/4 animate-scanline bg-gradient-to-b from-transparent via-[#A78BFA]/35 to-transparent" />
                  )}
                  <span className="absolute left-2.5 top-2.5 rounded-full bg-black/75 px-2.5 py-0.5 text-[10px] font-semibold text-white backdrop-blur-md">
                    Original Reference
                  </span>
                </div>
                <p className="mt-2.5 text-center text-xs font-semibold text-[#C4B5FD]">
                  Identity Anchored
                </p>
              </div>

              {/* Progressive Slot 2 */}
              {(() => {
                const img1 = genStatus?.generated_images?.[1];
                return (
                  <div className="overflow-hidden rounded-3xl border border-border bg-surface p-3">
                    <div className="relative aspect-[3/4] overflow-hidden rounded-2xl bg-elevated">
                      {img1?.image_url ? (
                        <img
                          src={resolveApiImageUrl(img1.image_url)}
                          alt={img1.hairstyle_name}
                          className="h-full w-full object-cover"
                        />
                      ) : img1?.generation_status === 'FAILED' ? (
                        <div className="flex h-full flex-col items-center justify-center p-4 text-center">
                          <XCircle className="h-7 w-7 text-danger" />
                          <p className="mt-2 text-xs text-danger">{img1.error_message || 'Generation failed'}</p>
                        </div>
                      ) : (
                        <div className="skeleton-shimmer flex h-full flex-col items-center justify-center p-4 text-center">
                          <Loader2 className="h-6 w-6 animate-spin text-[#6366F1]" />
                          <p className="mt-2.5 text-xs font-medium text-muted">Applying Hairstyle 02...</p>
                        </div>
                      )}
                    </div>
                    <p className="mt-2.5 truncate text-center text-xs font-semibold text-foreground">
                      {img1?.hairstyle_name || 'Recommended Style 02'}
                    </p>
                  </div>
                );
              })()}
            </div>

            {/* Real Backend Stage Checklist */}
            <div className="mx-auto mt-8 max-w-xl space-y-2">
              {[
                { label: 'Analyzing facial features & landmarks', done: true },
                { label: 'Understanding visible hair characteristics', done: true },
                { label: 'Finding suitable hairstyles & creating personalized recommendations', done: Boolean(genStatus && genStatus.total_jobs > 0) },
                ...(genStatus?.jobs || []).map((job, idx) => ({
                  label: `Applying hairstyle ${idx + 1}: ${job.hairstyle_name || 'Recommended Style'}`,
                  done: job.status === 'COMPLETED',
                  failed: job.status === 'FAILED' || job.status === 'CANCELLED',
                  error: job.error_message,
                })),
                {
                  label: 'Validating generated images',
                  done: genStatus?.generation_status === 'COMPLETED',
                },
              ].map((st: { label: string; done?: boolean; failed?: boolean; error?: string | null }, idx) => (
                <div
                  key={idx}
                  className="flex items-start gap-3 rounded-2xl border border-border bg-surface px-4 py-3 text-xs"
                >
                  {st.done ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#22C55E]" />
                  ) : st.failed ? (
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
                  ) : (
                    <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#A78BFA]" />
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-foreground">{st.label}</p>
                    {st.error && <p className="mt-1 text-[11px] text-danger">{st.error}</p>}
                  </div>
                </div>
              ))}
            </div>

            {(genStatus?.generation_status === 'FAILED' || genStatus?.generation_status === 'PARTIALLY_COMPLETED') && sessionId && (
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <button
                  type="button"
                  onClick={handleRetryFromStep4}
                  className="inline-flex items-center gap-2 rounded-xl border border-border bg-elevated px-5 py-2.5 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Retry Failed Styles
                </button>
                <button
                  type="button"
                  onClick={() => navigate(`/results/${sessionId}`)}
                  className="accent-button rounded-xl px-5 py-2.5 text-xs"
                >
                  Open Results Page
                </button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
