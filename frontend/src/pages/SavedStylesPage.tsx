import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bookmark, Download, ExternalLink, SlidersHorizontal, Sparkles, Trash2 } from 'lucide-react';
import { historyApi, resolveApiImageUrl, studioApi } from '@/services/api';
import { CardSkeleton, EmptyState } from '@/components/common/CommonUI';
import { ImageComparisonModal } from '@/components/comparison/ImageComparisonModal';
import { useToast } from '@/context/ToastContext';
import type { FavoriteItem } from '@/types';

export function SavedStylesPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [compareItem, setCompareItem] = useState<FavoriteItem | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const { data: favorites, isLoading } = useQuery({
    queryKey: ['favorites'],
    queryFn: historyApi.listFavorites,
  });

  const handleRemove = async (fav: FavoriteItem) => {
    setBusyId(fav.id);
    try {
      await historyApi.deleteFavorite(fav.id);
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
      queryClient.invalidateQueries({ queryKey: ['history'] });
      notify('info', 'Removed from Favourites', fav.hairstyle_name || undefined);
    } finally {
      setBusyId(null);
    }
  };

  const handleDownload = async (fav: FavoriteItem) => {
    const slug = (fav.hairstyle_name || 'style').toLowerCase().replace(/[^a-z0-9]+/g, '-');
    await studioApi.downloadGeneratedImage(fav.generated_image_id, `stylemorph-${slug}.jpg`);
    notify('success', 'Download Started', `stylemorph-${slug}.jpg`);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
            Saved Collection
          </span>
          <h1 className="mt-1 font-display text-3xl font-extrabold text-foreground">
            Your Favourite <span className="accent-gradient-text">Looks</span>
          </h1>
          <p className="mt-1 text-sm text-muted">
            Compare, download, or revisit the salon instructions for your bookmarked virtual try-on styles.
          </p>
        </div>
        <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-xs">
          <Sparkles className="h-4 w-4" /> Discover More Styles
        </Link>
      </div>

      {isLoading ? (
        <CardSkeleton count={3} />
      ) : !favorites?.length ? (
        <EmptyState
          icon={<Bookmark className="h-6 w-6" />}
          title="No favourite looks saved yet"
          description="Click Save on any generated virtual try-on result to keep your top contenders ready for your next haircut."
          action={
            <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm">
              <Sparkles className="h-4 w-4" /> Start New Analysis
            </Link>
          }
        />
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {favorites.map((fav) => (
            <article
              key={fav.id}
              className="group overflow-hidden rounded-3xl border border-border bg-card shadow-card transition-all hover:border-[#A78BFA]/55"
            >
              <div className="relative aspect-[3/4] overflow-hidden bg-surface">
                {fav.image_url && (
                  <img
                    src={resolveApiImageUrl(fav.image_url)}
                    alt={fav.hairstyle_name || 'Saved hairstyle'}
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                  />
                )}
                {fav.is_mock && (
                  <span className="absolute left-3 top-3 rounded-full bg-warning/90 px-2.5 py-0.5 text-[10px] font-bold text-black">
                    Mock Preview
                  </span>
                )}
              </div>

              <div className="p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="font-display text-lg font-bold text-foreground">
                      {fav.hairstyle_name || 'Saved Hairstyle'}
                    </h2>
                    <p className="text-xs text-muted">Saved on {new Date(fav.created_at).toLocaleDateString()}</p>
                  </div>
                  {fav.session_id && (
                    <Link
                      to={`/results/${fav.session_id}`}
                      title="Reopen original session"
                      className="rounded-xl border border-border bg-elevated p-2 text-muted hover:text-[#A78BFA]"
                    >
                      <ExternalLink className="h-4 w-4" />
                    </Link>
                  )}
                </div>

                <div className="mt-4 grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    disabled={!fav.original_image_url || !fav.image_url}
                    onClick={() => setCompareItem(fav)}
                    className="accent-button inline-flex items-center justify-center gap-1 rounded-xl py-2 text-xs"
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5" /> Compare
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDownload(fav)}
                    className="inline-flex items-center justify-center gap-1 rounded-xl border border-border bg-elevated py-2 text-xs font-semibold hover:border-[#A78BFA]"
                  >
                    <Download className="h-3.5 w-3.5" /> Save File
                  </button>
                  <button
                    type="button"
                    disabled={busyId === fav.id}
                    onClick={() => handleRemove(fav)}
                    className="inline-flex items-center justify-center gap-1 rounded-xl border border-danger/35 bg-danger/10 py-2 text-xs font-semibold text-danger hover:bg-danger/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Remove
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      <ImageComparisonModal
        open={Boolean(compareItem && compareItem.original_image_url && compareItem.image_url)}
        originalUrl={resolveApiImageUrl(compareItem?.original_image_url)}
        generatedUrl={resolveApiImageUrl(compareItem?.image_url)}
        hairstyleName={compareItem?.hairstyle_name || 'Saved Style'}
        isMock={compareItem?.is_mock}
        onDownload={compareItem ? () => handleDownload(compareItem) : undefined}
        onClose={() => setCompareItem(null)}
      />
    </div>
  );
}
