import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Wand2,
  UploadCloud,
  Sparkles,
  Loader2,
  AlertCircle,
  Image as ImageIcon,
  SlidersHorizontal,
  Download,
  Bookmark,
  BookmarkCheck,
  RefreshCw,
  Eye,
} from 'lucide-react';
import { PhotoUploadDropzone } from '@/components/upload/PhotoUploadDropzone';
import { ImageComparisonModal } from '@/components/comparison/ImageComparisonModal';
import { MockModeBanner } from '@/components/common/CommonUI';
import { useToast } from '@/context/ToastContext';
import { extractErrorMessage, historyApi, resolveApiImageUrl, studioApi } from '@/services/api';
import type { SessionResultsResponse } from '@/types';

const SUGGESTED_CHIPS = [
  { label: 'Modern Low Taper Fade', prompt: 'Give me a modern low taper fade with a natural textured top.' },
  { label: 'Textured French Crop', prompt: 'Apply a short textured French crop with a neat forward fringe and mid fade.' },
  { label: 'Professional Side Part', prompt: 'Apply a crisp executive side-part haircut with clean tapered sides.' },
  { label: 'Curly Fringe', prompt: 'Change my hairstyle to a defined curly fringe with low tapered sides.' },
  { label: 'Classic Slick Back', prompt: 'Apply a polished classic slick back haircut with neatly tapered sides.' },
  { label: 'Medium-Length Curtains', prompt: 'Apply medium-length curtain hair parted near the center with flowing layers.' },
];

const COLOUR_OPTIONS = [
  { label: 'Keep original colour', swatch: 'linear-gradient(135deg,#A78BFA,#6366F1)' },
  { label: 'Black', swatch: '#141418' },
  { label: 'Dark Brown', swatch: '#3B2314' },
  { label: 'Brown', swatch: '#6B4423' },
  { label: 'Blonde', swatch: '#D6B676' },
  { label: 'Grey', swatch: '#9CA3AF' },
];

export function CustomTryOnPage() {
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [selectedSessionId, setSelectedSessionId] = useState<string>(searchParams.get('sessionId') || '');
  const [originalFile, setOriginalFile] = useState<File | null>(null);
  const [origPreview, setOrigPreview] = useState<string | null>(null);
  const [consent, setConsent] = useState(true);

  const [referenceFile, setReferenceFile] = useState<File | null>(null);
  const [refPreview, setRefPreview] = useState<string | null>(null);

  const [hairstyleName, setHairstyleName] = useState(searchParams.get('name') || 'Custom Hairstyle');
  const [prompt, setPrompt] = useState(searchParams.get('prompt') || '');
  const [hairLength, setHairLength] = useState('Keep current length');
  const [hairColour, setHairColour] = useState('Keep original colour');
  const [fadeType, setFadeType] = useState('None');
  const [hairTexture, setHairTexture] = useState('Keep natural texture');

  const [activeResultSessionId, setActiveResultSessionId] = useState<string | null>(null);
  const [showBeforePreview, setShowBeforePreview] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { data: historyData } = useQuery({
    queryKey: ['history'],
    queryFn: historyApi.list,
  });

  const { data: resultData, refetch: refetchResult } = useQuery<SessionResultsResponse>({
    queryKey: ['custom-result', activeResultSessionId],
    queryFn: () => studioApi.getResults(activeResultSessionId!),
    enabled: Boolean(activeResultSessionId),
    refetchInterval: (q) => {
      const st = q.state.data?.generation_status;
      return st && ['PENDING', 'GENERATING', 'VALIDATING'].includes(st) ? 1400 : false;
    },
  });

  useEffect(() => {
    if (!originalFile) {
      setOrigPreview(null);
      return;
    }
    const url = URL.createObjectURL(originalFile);
    setOrigPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [originalFile]);

  useEffect(() => {
    if (!referenceFile) {
      setRefPreview(null);
      return;
    }
    const url = URL.createObjectURL(referenceFile);
    setRefPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [referenceFile]);

  const latestCard = resultData?.results?.[resultData.results.length - 1] || null;
  const latestGen = latestCard?.generated_image || null;
  const isGenerating =
    submitting ||
    Boolean(
      activeResultSessionId &&
        (!resultData || ['PENDING', 'GENERATING', 'VALIDATING'].includes(resultData.generation_status))
    );

  const selectedPrevSession = historyData?.sessions?.find((s) => s.session_id === selectedSessionId);

  const handleGenerate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError(null);

    if (!selectedSessionId && !originalFile) {
      setError('Upload a portrait photo or select a previous portrait in the left panel.');
      return;
    }
    if (!selectedSessionId && !consent) {
      setError('Please confirm permission to process this photograph.');
      return;
    }
    if (prompt.trim().length < 5) {
      setError('Describe your desired hairstyle (at least 5 characters) or click a suggested chip.');
      return;
    }

    setSubmitting(true);
    setShowBeforePreview(false);
    try {
      const form = new FormData();
      form.append('prompt', prompt.trim());
      form.append('hairstyle_name', hairstyleName.trim() || 'Custom Hairstyle');
      form.append('hair_length', hairLength);
      form.append('hair_colour', hairColour);
      form.append('fade_type', fadeType);
      form.append('hair_texture', hairTexture);
      form.append('consent_confirmed', String(consent));
      if (selectedSessionId) {
        form.append('session_id', selectedSessionId);
      } else if (originalFile) {
        form.append('original_photo', originalFile);
      }
      if (referenceFile) {
        form.append('reference_photo', referenceFile);
      }

      const accepted = await studioApi.startCustomTryOn(form);
      setActiveResultSessionId(accepted.session_id);
      setSelectedSessionId(accepted.session_id);
      queryClient.invalidateQueries({ queryKey: ['history'] });
      notify('info', 'Generating Custom Hairstyle', 'Applying your custom prompt to your original portrait.');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to generate custom hairstyle.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleSave = async () => {
    if (!latestGen) return;
    try {
      if (latestGen.is_saved && latestGen.favorite_id) {
        await historyApi.deleteFavorite(latestGen.favorite_id);
        notify('info', 'Removed from Saved Styles');
      } else {
        await historyApi.addFavorite(latestGen.id);
        notify('success', 'Saved to Favourites', latestCard?.hairstyle_name);
      }
      await refetchResult();
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleDownload = async () => {
    if (!latestGen || !latestCard) return;
    const slug = latestCard.hairstyle_name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    await studioApi.downloadGeneratedImage(latestGen.id, `stylemorph-${slug}.jpg`);
    notify('success', 'Download Started', `stylemorph-${slug}.jpg`);
  };

  const resultOrigUrl = resultData?.original_image_url ? resolveApiImageUrl(resultData.original_image_url) : '';
  const resultGenUrl = latestGen?.image_url ? resolveApiImageUrl(latestGen.image_url) : '';

  return (
    <div className="mx-auto max-w-[1440px] space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
          AI Styling Workspace
        </span>
        <h1 className="mt-1 font-display text-3xl font-extrabold text-foreground">
          Your Style. <span className="accent-gradient-text">Your Rules.</span>
        </h1>
        <p className="mt-1.5 text-sm text-muted">
          Craft any custom hairstyle prompt with fine-grained controls while keeping your facial identity anchored.
        </p>
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-2xl border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {latestGen?.is_mock && <MockModeBanner isMock />}

      {/* =====================================================================
          THREE-PANEL WORKSPACE
      ===================================================================== */}
      <form onSubmit={handleGenerate} className="grid gap-6 lg:grid-cols-12">
        {/* LEFT PANEL — Original Photograph */}
        <section className="flex flex-col rounded-3xl border border-border bg-card p-5 lg:col-span-3">
          <h2 className="text-sm font-bold text-foreground">1. Original Photograph</h2>
          <p className="mt-1 text-xs text-muted">Always preserved as your identity anchor.</p>

          {selectedPrevSession ? (
            <div className="mt-4 space-y-3">
              <div className="overflow-hidden rounded-2xl border border-[#A78BFA]/45 bg-surface">
                <img
                  src={resolveApiImageUrl(selectedPrevSession.original_image_url)}
                  alt="Selected portrait"
                  className="aspect-[3/4] w-full object-cover"
                />
              </div>
              <button
                type="button"
                onClick={() => setSelectedSessionId('')}
                className="w-full rounded-xl border border-border bg-elevated py-2 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
              >
                Upload New Photograph
              </button>
            </div>
          ) : (
            <div className="mt-4">
              <PhotoUploadDropzone
                compact
                file={originalFile}
                previewUrl={origPreview}
                consentConfirmed={consent}
                onConsentChange={setConsent}
                onFileSelect={setOriginalFile}
              />
            </div>
          )}

          {historyData?.sessions && historyData.sessions.length > 0 && (
            <div className="mt-5 border-t border-border pt-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                Select Previous Photo
              </p>
              <div className="mt-2.5 grid grid-cols-4 gap-2">
                {historyData.sessions.slice(0, 4).map((s) => (
                  <button
                    key={s.session_id}
                    type="button"
                    onClick={() => {
                      setSelectedSessionId(s.session_id);
                      setOriginalFile(null);
                    }}
                    className={`overflow-hidden rounded-xl border-2 transition-all ${
                      selectedSessionId === s.session_id
                        ? 'border-[#A78BFA] shadow-glow'
                        : 'border-border hover:border-[#A78BFA]/50'
                    }`}
                  >
                    <img
                      src={resolveApiImageUrl(s.original_image_url)}
                      alt="Previous session portrait"
                      className="aspect-square w-full object-cover"
                    />
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* CENTRE PANEL — Hairstyle Customization */}
        <section className="space-y-5 rounded-3xl border border-border bg-card p-6 lg:col-span-5">
          <div>
            <h2 className="text-sm font-bold text-foreground">2. Hairstyle Customization</h2>
            <p className="mt-1 text-xs text-muted">Describe your ideal haircut or tap a curated prompt chip.</p>
          </div>

          <div>
            <label htmlFor="custom-style-name" className="block text-xs font-semibold text-muted">
              Style Title
            </label>
            <input
              id="custom-style-name"
              type="text"
              value={hairstyleName}
              onChange={(e) => setHairstyleName(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3.5 py-2.5 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="custom-style-prompt" className="block text-xs font-semibold text-muted">
              Hairstyle Prompt
            </label>
            <textarea
              id="custom-style-prompt"
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="e.g., Modern low taper fade with choppy textured layers on top..."
              className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3.5 py-2.5 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
            />
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {SUGGESTED_CHIPS.map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  onClick={() => {
                    setHairstyleName(chip.label);
                    setPrompt(chip.prompt);
                  }}
                  className="rounded-full border border-border bg-elevated/80 px-3 py-1 text-[11px] font-medium text-muted hover:border-[#A78BFA] hover:text-[#C4B5FD] transition-colors"
                >
                  + {chip.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-3.5 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold text-muted">Hair Length</label>
              <select
                value={hairLength}
                onChange={(e) => setHairLength(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-xs font-medium text-foreground"
              >
                {['Keep current length', 'Very short', 'Short', 'Medium', 'Long'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Fade Style</label>
              <select
                value={fadeType}
                onChange={(e) => setFadeType(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-xs font-medium text-foreground"
              >
                {['None', 'Low Taper', 'Mid Fade', 'High Fade', 'Burst Fade', 'Drop Fade', 'Undercut'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Hair Texture</label>
              <select
                value={hairTexture}
                onChange={(e) => setHairTexture(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-xs font-medium text-foreground"
              >
                {['Keep natural texture', 'Straight', 'Wavy', 'Curly', 'Coily'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Hair Colour Picker */}
          <div>
            <label className="block text-xs font-semibold text-muted">Hair Colour</label>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {COLOUR_OPTIONS.map((c) => (
                <button
                  key={c.label}
                  type="button"
                  onClick={() => setHairColour(c.label)}
                  className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-[11px] font-semibold transition-all ${
                    hairColour === c.label
                      ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                      : 'border-border bg-elevated/50 text-muted hover:text-foreground'
                  }`}
                >
                  <span className="h-3.5 w-3.5 shrink-0 rounded-full border border-white/20" style={{ background: c.swatch }} />
                  <span className="truncate">{c.label === 'Keep original colour' ? 'Original' : c.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Optional Hairstyle Inspiration Image */}
          <div className="rounded-2xl border border-dashed border-border bg-surface/70 p-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <ImageIcon className="mt-0.5 h-4 w-4 shrink-0 text-[#A78BFA]" />
                <div>
                  <p className="text-xs font-semibold text-foreground">Optional Reference Photo</p>
                  <p className="text-[11px] text-muted">Style shape guidance only — never copies another face.</p>
                </div>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-border bg-elevated px-3 py-1.5 text-[11px] font-semibold hover:border-[#A78BFA]">
                <UploadCloud className="h-3.5 w-3.5" />
                {referenceFile ? 'Replace' : 'Upload'}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={(e) => setReferenceFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>
            {refPreview && (
              <div className="mt-3 flex items-center gap-3">
                <img src={refPreview} alt="Style inspiration" className="h-14 w-14 rounded-lg border border-border object-cover" />
                <button type="button" onClick={() => setReferenceFile(null)} className="text-xs text-danger hover:underline">
                  Remove reference
                </button>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={isGenerating}
            className="accent-button flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-sm"
          >
            {isGenerating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}
            {isGenerating ? 'Generating Hairstyle...' : 'Generate Hairstyle'}
          </button>
        </section>

        {/* RIGHT PANEL — Generated Result Preview */}
        <section className="flex flex-col justify-between rounded-3xl border border-border bg-card p-5 lg:col-span-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-foreground">3. Generated Result</h2>
              {resultGenUrl && resultOrigUrl && (
                <button
                  type="button"
                  onClick={() => setShowBeforePreview((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-elevated px-2.5 py-1 text-[11px] font-semibold text-foreground hover:border-[#A78BFA]"
                >
                  <Eye className="h-3.5 w-3.5 text-[#A78BFA]" />
                  {showBeforePreview ? 'Showing Before' : 'Showing After'}
                </button>
              )}
            </div>

            <div className="mt-4 relative aspect-[3/4] overflow-hidden rounded-2xl border border-border bg-surface">
              {isGenerating ? (
                <div className="skeleton-shimmer flex h-full flex-col items-center justify-center p-6 text-center">
                  <Loader2 className="h-8 w-8 animate-spin text-[#A78BFA]" />
                  <p className="mt-3 text-sm font-semibold text-foreground">Crafting your custom look...</p>
                  <p className="mt-1 text-xs text-muted">Editing only the hairstyle on your original portrait.</p>
                </div>
              ) : resultGenUrl ? (
                <>
                  <img
                    src={showBeforePreview ? resultOrigUrl : resultGenUrl}
                    alt={showBeforePreview ? 'Original photo' : latestCard?.hairstyle_name || 'Generated try-on'}
                    className="h-full w-full object-cover"
                  />
                  <span className="absolute left-3 top-3 rounded-full bg-black/75 px-3 py-1 text-[11px] font-semibold text-white backdrop-blur-md">
                    {showBeforePreview ? 'Before (Original)' : `After (${latestCard?.hairstyle_name})`}
                  </span>
                </>
              ) : (
                <div className="flex h-full flex-col items-center justify-center p-8 text-center">
                  <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#A78BFA]/15 text-[#C4B5FD]">
                    <Sparkles className="h-6 w-6" />
                  </div>
                  <p className="mt-4 text-sm font-semibold text-foreground">Your Virtual Try-On Appears Here</p>
                  <p className="mt-1.5 text-xs text-muted">
                    Select a portrait, describe your style, and click Generate Hairstyle.
                  </p>
                </div>
              )}
            </div>
          </div>

          {resultGenUrl && latestGen && (
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setCompareOpen(true)}
                className="accent-button inline-flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" /> Compare
              </button>
              <button
                type="button"
                onClick={handleDownload}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-elevated py-2.5 text-xs font-semibold hover:border-[#A78BFA]"
              >
                <Download className="h-3.5 w-3.5" /> Download
              </button>
              <button
                type="button"
                onClick={handleToggleSave}
                className={`inline-flex items-center justify-center gap-1.5 rounded-xl border py-2.5 text-xs font-semibold ${
                  latestGen.is_saved
                    ? 'border-[#22C55E]/40 bg-[#22C55E]/10 text-[#22C55E]'
                    : 'border-border bg-elevated hover:border-[#A78BFA]'
                }`}
              >
                {latestGen.is_saved ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
                {latestGen.is_saved ? 'Saved' : 'Save'}
              </button>
              <button
                type="button"
                disabled={isGenerating}
                onClick={() => handleGenerate()}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-elevated py-2.5 text-xs font-semibold hover:border-[#A78BFA]"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Regenerate
              </button>
            </div>
          )}
        </section>
      </form>

      <ImageComparisonModal
        open={compareOpen && Boolean(resultGenUrl && resultOrigUrl)}
        originalUrl={resultOrigUrl}
        generatedUrl={resultGenUrl}
        hairstyleName={latestCard?.hairstyle_name || 'Custom Hairstyle'}
        isMock={latestGen?.is_mock}
        onDownload={handleDownload}
        onClose={() => setCompareOpen(false)}
      />
    </div>
  );
}
