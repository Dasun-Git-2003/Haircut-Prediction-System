import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import {
  Bookmark,
  BookmarkCheck,
  Download,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Wand2,
  AlertTriangle,
  Scissors,
  Plus,
  Loader2,
  Maximize2,
  X,
  Droplets,
  Sliders,
} from 'lucide-react';
import { ImageComparisonModal } from '@/components/comparison/ImageComparisonModal';
import { CardSkeleton, MockModeBanner, StatusBadge } from '@/components/common/CommonUI';
import { ConfirmationDialog } from '@/components/common/ConfirmationDialog';
import { useToast } from '@/context/ToastContext';
import { extractErrorMessage, historyApi, resolveApiImageUrl, studioApi } from '@/services/api';
import type { SessionResultCard } from '@/types';

function inferDifficulty(maintenance: string): string {
  const m = maintenance.toLowerCase();
  if (m === 'low') return 'Easy (2–3 min)';
  if (m === 'high') return 'Structured (10+ min)';
  return 'Moderate (5 min)';
}

function inferProducts(card: SessionResultCard): string {
  const text = `${card.styling_instructions} ${card.hair_texture}`.toLowerCase();
  if (text.includes('curl') || text.includes('coily')) return 'Curl-defining cream, leave-in conditioner';
  if (text.includes('pomade') || text.includes('slick')) return 'Water-based pomade, fine-tooth comb';
  if (text.includes('sea salt') || text.includes('wave')) return 'Sea salt spray, lightweight texture cream';
  return 'Matte styling clay, light pre-styling spray';
}

export function ResultsPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [compareCard, setCompareCard] = useState<SessionResultCard | null>(null);
  const [lightboxImage, setLightboxImage] = useState<{ url: string; title: string } | null>(null);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['results', sessionId],
    queryFn: () => studioApi.getResults(sessionId!),
    enabled: Boolean(sessionId),
    refetchInterval: (query) => {
      const st = query.state.data?.generation_status;
      return st && ['PENDING', 'GENERATING', 'VALIDATING'].includes(st) ? 1800 : false;
    },
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <CardSkeleton count={3} />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <p className="text-danger">{extractErrorMessage(error, 'Could not load session results.')}</p>
        <Link to="/studio" className="accent-button mt-4 inline-flex rounded-xl px-5 py-2.5 text-sm">
          Start New Analysis
        </Link>
      </div>
    );
  }

  const origUrl = resolveApiImageUrl(data.original_image_url);
  const hasMockOutputs = data.ai_mode === 'mock' || data.results.some((r) => r.generated_image?.is_mock);
  const failedCards = data.results.filter(
    (r) => !r.generated_image || r.generated_image.generation_status === 'FAILED'
  );

  const handleToggleSave = async (card: SessionResultCard) => {
    const gen = card.generated_image;
    if (!gen) return;
    setActionError(null);
    setBusyAction(`save-${gen.id}`);
    try {
      if (gen.is_saved && gen.favorite_id) {
        await historyApi.deleteFavorite(gen.favorite_id);
        notify('info', 'Removed from Saved Styles', card.hairstyle_name);
      } else {
        await historyApi.addFavorite(gen.id);
        notify('success', 'Saved to Your Favourites', card.hairstyle_name);
      }
      await refetch();
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
      queryClient.invalidateQueries({ queryKey: ['history'] });
    } catch (err) {
      setActionError(extractErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const handleRegenerate = async (recommendationId?: string) => {
    if (!sessionId) return;
    setActionError(null);
    setBusyAction(recommendationId ? `regen-${recommendationId}` : 'retry-all');
    try {
      await studioApi.retryGeneration(sessionId, recommendationId ? [recommendationId] : undefined);
      notify('info', 'Regenerating Hairstyle', 'Creating a fresh preview from your original portrait.');
      await refetch();
    } catch (err) {
      setActionError(extractErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateMore = async () => {
    if (!sessionId) return;
    setActionError(null);
    setBusyAction('more');
    try {
      await studioApi.generateMore(sessionId, { count: 2 });
      notify('info', 'Generating 2 More Styles', 'Adding fresh recommendations to this session.');
      await refetch();
    } catch (err) {
      setActionError(extractErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const handleDownload = async (card: SessionResultCard) => {
    const gen = card.generated_image;
    if (!gen) return;
    setBusyAction(`dl-${gen.id}`);
    try {
      const slug = card.hairstyle_name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
      await studioApi.downloadGeneratedImage(gen.id, `stylemorph-${slug}.jpg`);
      notify('success', 'Download Started', `stylemorph-${slug}.jpg`);
    } catch (err) {
      setActionError(extractErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const handleConfirmDeleteSession = async () => {
    if (!sessionId) return;
    setBusyAction('delete-session');
    try {
      await historyApi.deleteSession(sessionId);
      queryClient.invalidateQueries({ queryKey: ['history'] });
      notify('success', 'Session Deleted', 'Original and generated photographs permanently removed.');
      navigate('/history');
    } catch (err) {
      setActionError(extractErrorMessage(err));
      setBusyAction(null);
      setDeleteConfirmOpen(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
              Personalized Virtual Try-On
            </span>
            <StatusBadge status={data.generation_status} />
          </div>
          <h1 className="mt-1.5 font-display text-3xl font-extrabold text-foreground sm:text-4xl">
            Meet Your <span className="accent-gradient-text">New Look.</span>
          </h1>
          <p className="mt-1.5 text-sm text-muted">
            Personalized hairstyles, created exclusively for you.
          </p>
        </div>

        {/* Additional Actions Bar */}
        <div className="flex flex-wrap gap-2.5">
          <button
            type="button"
            disabled={busyAction === 'more'}
            onClick={handleGenerateMore}
            className="accent-button inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs"
          >
            {busyAction === 'more' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            Generate More Styles
          </button>
          <Link
            to={`/custom-tryon?sessionId=${data.session_id}`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-card px-4 py-2.5 text-xs font-semibold hover:border-[#A78BFA]"
          >
            <Wand2 className="h-3.5 w-3.5 text-[#A78BFA]" /> Try a Custom Hairstyle
          </Link>
          <Link
            to="/studio"
            className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-card px-4 py-2.5 text-xs font-semibold hover:border-[#A78BFA]"
          >
            <Sliders className="h-3.5 w-3.5 text-muted" /> Change Preferences
          </Link>
          <button
            type="button"
            onClick={() => setDeleteConfirmOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-danger/35 bg-danger/10 px-3.5 py-2.5 text-xs font-semibold text-danger hover:bg-danger/20"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete Session
          </button>
        </div>
      </div>

      {/* Compact 4-Card Analysis Summary */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: 'Face Shape', value: data.face_shape || 'Custom' },
          { label: 'Hair Type', value: data.hair_analysis?.hair_type || 'Natural' },
          { label: 'Current Length', value: data.hair_analysis?.hair_length || 'Medium' },
          { label: 'Generated Styles', value: `${data.completed_count} Ready` },
        ].map((stat) => (
          <div key={stat.label} className="rounded-2xl border border-border bg-card px-4 py-3.5">
            <p className="text-[11px] font-medium uppercase tracking-wider text-muted">{stat.label}</p>
            <p className="mt-1 font-display text-lg font-bold text-foreground">{stat.value}</p>
          </div>
        ))}
      </div>

      <MockModeBanner isMock={hasMockOutputs} />

      {actionError && (
        <div role="alert" className="rounded-2xl border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          {actionError}
        </div>
      )}

      {data.generation_status === 'PARTIALLY_COMPLETED' && failedCards.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-warning/40 bg-warning/10 p-4 text-sm text-warning">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">Session Partially Completed</p>
              <p className="text-xs opacity-90">
                {failedCards.length} hairstyle(s) failed. Retry only the failed looks without regenerating your completed previews.
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={busyAction === 'retry-all'}
            onClick={() => handleRegenerate()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-warning px-4 py-2 text-xs font-bold text-black"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busyAction === 'retry-all' ? 'animate-spin' : ''}`} />
            Retry Failed Only
          </button>
        </div>
      )}

      {/* =====================================================================
          MAIN 3-COLUMN TRANSFORMATION GALLERY (Original + Recommended 01 + Recommended 02+)
      ===================================================================== */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Card 1: Original Portrait (Neutral Border) */}
        <article className="flex flex-col overflow-hidden rounded-3xl border border-border bg-card shadow-card">
          <div className="relative aspect-[3/4] overflow-hidden bg-surface">
            <img
              src={origUrl}
              alt="Original uploaded portrait"
              className="h-full w-full object-cover"
            />
            <span className="absolute left-3.5 top-3.5 rounded-full bg-black/75 px-3 py-1 text-[11px] font-semibold text-white backdrop-blur-md">
              Original Photo
            </span>
            <button
              type="button"
              aria-label="Zoom original portrait"
              onClick={() => setLightboxImage({ url: origUrl, title: 'Original Photograph' })}
              className="absolute right-3.5 top-3.5 flex h-9 w-9 items-center justify-center rounded-xl bg-black/65 text-white backdrop-blur-md hover:bg-black/85"
            >
              <Maximize2 className="h-4 w-4" />
            </button>
          </div>

          <div className="flex flex-1 flex-col justify-between p-5">
            <div>
              <h2 className="font-display text-xl font-bold text-foreground">Your Reference Portrait</h2>
              <p className="mt-2 text-xs leading-relaxed text-muted">
                Every generated hairstyle in this session is edited directly from this unchanged original photograph so your facial identity, lighting, clothing, and background remain consistent.
              </p>
            </div>
            <div className="mt-5 rounded-2xl border border-border bg-surface p-3.5 text-xs text-muted">
              <p className="font-semibold text-foreground">Detected Profile</p>
              <p className="mt-1">
                {data.face_shape || 'Custom'} face shape • {data.hair_analysis?.hair_type || 'Natural'} texture •{' '}
                {data.hair_analysis?.hair_colour || 'Natural colour'}
              </p>
            </div>
          </div>
        </article>

        {/* Card 2 & 3 (+ more): Recommended Style Virtual Try-On Cards */}
        {data.results.map((card, index) => {
          const gen = card.generated_image;
          const genImgUrl = gen?.image_url ? resolveApiImageUrl(gen.image_url) : null;
          const isFailed = gen?.generation_status === 'FAILED';
          const isPending = !gen || ['PENDING', 'GENERATING', 'VALIDATING'].includes(gen.generation_status);

          return (
            <motion.article
              key={card.recommendation_id}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: index * 0.08 }}
              className="flex flex-col overflow-hidden rounded-3xl border border-[#A78BFA]/40 bg-card shadow-glow"
            >
              {/* Dominant Portrait Photograph */}
              <div className="relative aspect-[3/4] overflow-hidden bg-surface">
                {genImgUrl ? (
                  <>
                    <img
                      src={genImgUrl}
                      alt={`Virtual try-on: ${card.hairstyle_name}`}
                      className="h-full w-full object-cover transition-transform duration-500 hover:scale-[1.02]"
                    />
                    <button
                      type="button"
                      aria-label={`Fullscreen preview ${card.hairstyle_name}`}
                      onClick={() => setLightboxImage({ url: genImgUrl, title: card.hairstyle_name })}
                      className="absolute right-3.5 top-3.5 flex h-9 w-9 items-center justify-center rounded-xl bg-black/65 text-white backdrop-blur-md hover:bg-black/85"
                    >
                      <Maximize2 className="h-4 w-4" />
                    </button>
                  </>
                ) : isFailed ? (
                  <div className="flex h-full flex-col items-center justify-center p-6 text-center">
                    <AlertTriangle className="h-8 w-8 text-danger" />
                    <p className="mt-3 text-sm font-semibold text-foreground">Generation Failed</p>
                    <p className="mt-1 text-xs text-muted">{gen?.error_message || 'Provider error'}</p>
                    <button
                      type="button"
                      onClick={() => handleRegenerate(card.recommendation_id)}
                      className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-[#A78BFA] px-4 py-2 text-xs font-bold text-[#09090B]"
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Retry Style
                    </button>
                  </div>
                ) : (
                  <div className="skeleton-shimmer flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
                    <Loader2 className="h-7 w-7 animate-spin text-[#A78BFA]" />
                    <p className="text-xs text-muted">Generating virtual try-on...</p>
                  </div>
                )}

                <span className="absolute left-3.5 top-3.5 rounded-full bg-gradient-to-r from-[#A78BFA] to-[#6366F1] px-3 py-1 text-[11px] font-bold text-white shadow-sm">
                  Recommended Style {String(index + 1).padStart(2, '0')}
                </span>
                {gen?.is_mock && (
                  <span className="absolute bottom-3 left-3 rounded-full bg-warning/90 px-2.5 py-0.5 text-[10px] font-bold text-black">
                    Mock Preview
                  </span>
                )}
              </div>

              {/* Recommendation Details & Actions */}
              <div className="flex flex-1 flex-col justify-between p-5 space-y-4">
                <div className="space-y-3">
                  <div>
                    <h2 className="font-display text-xl font-bold text-foreground">{card.hairstyle_name}</h2>
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                      <span className="rounded-lg bg-[#A78BFA]/15 px-2.5 py-0.5 font-semibold text-[#C4B5FD]">
                        {card.hair_length}
                      </span>
                      <span className="rounded-lg bg-elevated px-2.5 py-0.5 font-medium text-muted">
                        {card.maintenance_level} Maint.
                      </span>
                      <span className="rounded-lg bg-elevated px-2.5 py-0.5 font-medium text-muted">
                        {inferDifficulty(card.maintenance_level)}
                      </span>
                    </div>
                  </div>

                  <div>
                    <p className="text-[11px] font-bold uppercase tracking-wider text-[#A78BFA]">
                      Why This Suits You
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-muted">{card.suitability_reason}</p>
                  </div>

                  {card.required_hair_growth && (
                    <div className="flex items-start gap-2 rounded-xl border border-warning/35 bg-warning/10 p-2.5 text-[11px] text-warning">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>{card.required_hair_growth}</span>
                    </div>
                  )}

                  <div className="rounded-2xl border border-border bg-surface p-3.5 space-y-2.5">
                    <div>
                      <p className="flex items-center gap-1.5 text-[11px] font-bold text-foreground">
                        <Scissors className="h-3.5 w-3.5 text-[#A78BFA]" /> Barber Instructions
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-muted">{card.barber_instructions}</p>
                    </div>
                    <div className="border-t border-border/60 pt-2">
                      <p className="flex items-center gap-1.5 text-[11px] font-bold text-foreground">
                        <Droplets className="h-3.5 w-3.5 text-[#6366F1]" /> Styling & Products
                      </p>
                      <p className="mt-1 text-xs text-muted">
                        {card.styling_instructions} <span className="text-foreground/80">Recommended: {inferProducts(card)}.</span>
                      </p>
                    </div>
                  </div>
                </div>

                {/* 5 Required Card Actions */}
                {gen && genImgUrl && (
                  <div className="space-y-2 pt-1">
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => setCompareCard(card)}
                        className="accent-button inline-flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs"
                      >
                        <SlidersHorizontal className="h-3.5 w-3.5" /> Compare
                      </button>
                      <button
                        type="button"
                        disabled={busyAction === `dl-${gen.id}`}
                        onClick={() => handleDownload(card)}
                        className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-elevated py-2.5 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
                      >
                        <Download className="h-3.5 w-3.5" /> Download
                      </button>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <button
                        type="button"
                        disabled={busyAction === `save-${gen.id}`}
                        onClick={() => handleToggleSave(card)}
                        className={`inline-flex items-center justify-center gap-1 rounded-xl border py-2 text-[11px] font-semibold ${
                          gen.is_saved
                            ? 'border-[#22C55E]/45 bg-[#22C55E]/10 text-[#22C55E]'
                            : 'border-border bg-surface text-foreground hover:border-[#A78BFA]'
                        }`}
                      >
                        {gen.is_saved ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
                        {gen.is_saved ? 'Saved' : 'Save'}
                      </button>
                      <Link
                        to={`/custom-tryon?sessionId=${data.session_id}&prompt=${encodeURIComponent(card.generation_prompt)}&name=${encodeURIComponent(card.hairstyle_name)}`}
                        className="inline-flex items-center justify-center gap-1 rounded-xl border border-border bg-surface py-2 text-[11px] font-semibold text-foreground hover:border-[#A78BFA]"
                      >
                        <Wand2 className="h-3 w-3 text-[#A78BFA]" /> Customize
                      </Link>
                      <button
                        type="button"
                        disabled={busyAction === `regen-${card.recommendation_id}` || isPending}
                        onClick={() => handleRegenerate(card.recommendation_id)}
                        className="inline-flex items-center justify-center gap-1 rounded-xl border border-border bg-surface py-2 text-[11px] font-semibold text-foreground hover:border-[#A78BFA]"
                      >
                        <RefreshCw className={`h-3 w-3 ${busyAction === `regen-${card.recommendation_id}` ? 'animate-spin' : ''}`} />
                        Retry
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </motion.article>
          );
        })}
      </div>

      {/* Interactive Fullscreen Comparison Modal */}
      <ImageComparisonModal
        open={Boolean(compareCard && compareCard.generated_image?.image_url)}
        originalUrl={origUrl}
        generatedUrl={compareCard?.generated_image?.image_url ? resolveApiImageUrl(compareCard.generated_image.image_url) : ''}
        hairstyleName={compareCard?.hairstyle_name || ''}
        isMock={compareCard?.generated_image?.is_mock}
        onDownload={compareCard ? () => handleDownload(compareCard) : undefined}
        onClose={() => setCompareCard(null)}
      />

      {/* Fullscreen Image Lightbox */}
      {lightboxImage && (
        <div
          className="fixed inset-0 z-[85] flex items-center justify-center bg-black/90 p-4 backdrop-blur-md"
          onClick={() => setLightboxImage(null)}
        >
          <div className="relative max-h-[90vh] max-w-3xl" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              aria-label="Close fullscreen preview"
              onClick={() => setLightboxImage(null)}
              className="absolute -right-2 -top-12 flex h-9 w-9 items-center justify-center rounded-xl bg-white/10 text-white hover:bg-white/20"
            >
              <X className="h-5 w-5" />
            </button>
            <img
              src={lightboxImage.url}
              alt={lightboxImage.title}
              className="max-h-[85vh] rounded-2xl border border-white/15 object-contain"
            />
            <p className="mt-3 text-center text-sm font-semibold text-white">{lightboxImage.title}</p>
          </div>
        </div>
      )}

      {/* Delete Confirmation Dialog */}
      <ConfirmationDialog
        open={deleteConfirmOpen}
        title="Delete This Session?"
        description="This permanently erases this session along with your original uploaded portrait and every generated virtual try-on photograph."
        confirmLabel="Permanently Delete"
        destructive
        loading={busyAction === 'delete-session'}
        onConfirm={handleConfirmDeleteSession}
        onCancel={() => setDeleteConfirmOpen(false)}
      />
    </div>
  );
}
