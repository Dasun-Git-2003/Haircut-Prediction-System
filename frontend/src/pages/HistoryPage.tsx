import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  History,
  Trash2,
  ExternalLink,
  Download,
  Sparkles,
  Search,
  LayoutGrid,
  List,
  RefreshCw,
} from 'lucide-react';
import { historyApi, resolveApiImageUrl, studioApi } from '@/services/api';
import { CardSkeleton, EmptyState, StatusBadge } from '@/components/common/CommonUI';
import { ConfirmationDialog } from '@/components/common/ConfirmationDialog';
import { useToast } from '@/context/ToastContext';

export function HistoryPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'newest' | 'oldest' | 'most'>('newest');
  const [dateRange, setDateRange] = useState<'all' | '7d' | '30d'>('all');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const { data: historyData, isLoading } = useQuery({
    queryKey: ['history'],
    queryFn: historyApi.list,
  });

  const filteredSessions = useMemo(() => {
    const now = Date.now();
    let list = [...(historyData?.sessions || [])];
    if (query.trim()) {
      const ql = query.toLowerCase();
      list = list.filter(
        (s) =>
          (s.face_shape || '').toLowerCase().includes(ql) ||
          s.generated_thumbnails.some((t) => t.hairstyle_name.toLowerCase().includes(ql))
      );
    }
    if (dateRange !== 'all') {
      const days = dateRange === '7d' ? 7 : 30;
      const cutoff = now - days * 86400 * 1000;
      list = list.filter((s) => new Date(s.created_at).getTime() >= cutoff);
    }
    list.sort((a, b) => {
      if (sortBy === 'oldest') return new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
      if (sortBy === 'most') return b.generated_count - a.generated_count;
      return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
    });
    return list;
  }, [historyData, query, sortBy, dateRange]);

  const handleConfirmDelete = async () => {
    if (!confirmDeleteId) return;
    setBusyId(confirmDeleteId);
    try {
      await historyApi.deleteSession(confirmDeleteId);
      queryClient.invalidateQueries({ queryKey: ['history'] });
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
      notify('success', 'Session Permanently Deleted');
    } finally {
      setBusyId(null);
      setConfirmDeleteId(null);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
            Generation History
          </span>
          <h1 className="mt-1 font-display text-3xl font-extrabold text-foreground">
            Your Style <span className="accent-gradient-text">Journey</span>
          </h1>
          <p className="mt-1 text-sm text-muted">
            Reopen past transformations, download high-resolution try-ons, or permanently erase sessions.
          </p>
        </div>

        <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-xs">
          <Sparkles className="h-4 w-4" /> Start New Analysis
        </Link>
      </div>

      {/* Filter, Sort & View Mode Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by face shape or hairstyle name..."
            className="w-full rounded-xl border border-border bg-surface py-2 pl-10 pr-4 text-xs text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Date range filter"
            value={dateRange}
            onChange={(e) => setDateRange(e.target.value as 'all' | '7d' | '30d')}
            className="rounded-xl border border-border bg-surface px-3 py-2 text-xs text-foreground"
          >
            <option value="all">All Dates</option>
            <option value="7d">Last 7 Days</option>
            <option value="30d">Last 30 Days</option>
          </select>

          <select
            aria-label="Sort sessions"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'newest' | 'oldest' | 'most')}
            className="rounded-xl border border-border bg-surface px-3 py-2 text-xs text-foreground"
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="most">Most Styles</option>
          </select>

          <div className="inline-flex rounded-xl border border-border bg-surface p-0.5">
            <button
              type="button"
              aria-label="Grid view"
              onClick={() => setViewMode('grid')}
              className={`rounded-lg p-1.5 ${viewMode === 'grid' ? 'bg-[#A78BFA] text-[#09090B]' : 'text-muted hover:text-foreground'}`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              type="button"
              aria-label="List view"
              onClick={() => setViewMode('list')}
              className={`rounded-lg p-1.5 ${viewMode === 'list' ? 'bg-[#A78BFA] text-[#09090B]' : 'text-muted hover:text-foreground'}`}
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {isLoading ? (
        <CardSkeleton count={3} />
      ) : !filteredSessions.length ? (
        <EmptyState
          icon={<History className="h-6 w-6" />}
          title="No style sessions found"
          description="Upload your portrait to start your first AI haircut analysis and virtual try-on session."
          action={
            <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm">
              <Sparkles className="h-4 w-4" /> Create Your First Look
            </Link>
          }
        />
      ) : (
        <div className={viewMode === 'grid' ? 'grid gap-6 md:grid-cols-2 lg:grid-cols-3' : 'space-y-4'}>
          {filteredSessions.map((sess) => (
            <article
              key={sess.session_id}
              className={`rounded-3xl border border-border bg-card p-5 transition-all hover:border-[#A78BFA]/50 ${
                viewMode === 'list' ? 'flex flex-col justify-between gap-4 sm:flex-row sm:items-center' : ''
              }`}
            >
              <div className={viewMode === 'list' ? 'flex items-center gap-4' : 'space-y-4'}>
                {/* Thumbnail Strip */}
                <div className={`grid grid-cols-3 gap-2 ${viewMode === 'list' ? 'w-44 shrink-0' : ''}`}>
                  <div className="relative aspect-[3/4] overflow-hidden rounded-xl border border-border bg-surface">
                    <img
                      src={resolveApiImageUrl(sess.original_image_url)}
                      alt="Original portrait"
                      className="h-full w-full object-cover"
                    />
                    <span className="absolute bottom-1 left-1 rounded bg-black/75 px-1.5 py-0.5 text-[9px] font-semibold text-white">
                      Orig
                    </span>
                  </div>
                  {sess.generated_thumbnails.slice(0, 2).map((thumb) => (
                    <div key={thumb.id} className="aspect-[3/4] overflow-hidden rounded-xl border border-border bg-surface">
                      <img
                        src={resolveApiImageUrl(thumb.image_url)}
                        alt={thumb.hairstyle_name}
                        className="h-full w-full object-cover"
                      />
                    </div>
                  ))}
                </div>

                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-base font-bold text-foreground">
                      {sess.face_shape
                        ? `${sess.face_shape} Face Shape`
                        : sess.is_custom_session
                        ? 'Custom Try-On'
                        : 'Haircut Session'}
                    </h2>
                    <StatusBadge status={sess.generation_status} />
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {new Date(sess.created_at).toLocaleDateString()} • {sess.generated_count} generated style(s)
                  </p>
                </div>
              </div>

              <div className={`flex flex-wrap items-center gap-2 ${viewMode === 'grid' ? 'mt-4 border-t border-border/60 pt-4' : ''}`}>
                <Link
                  to={`/results/${sess.session_id}`}
                  className="accent-button inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-xs"
                >
                  <ExternalLink className="h-3.5 w-3.5" /> View Results
                </Link>
                {sess.generated_thumbnails[0] && (
                  <button
                    type="button"
                    title="Download first generated style"
                    onClick={() =>
                      studioApi.downloadGeneratedImage(
                        sess.generated_thumbnails[0].id,
                        `stylemorph-${sess.generated_thumbnails[0].hairstyle_name.toLowerCase().replace(/\s+/g, '-')}.jpg`
                      )
                    }
                    className="rounded-xl border border-border bg-elevated p-2 text-muted hover:text-foreground"
                  >
                    <Download className="h-3.5 w-3.5" />
                  </button>
                )}
                <Link
                  to={`/custom-tryon?sessionId=${sess.session_id}`}
                  title="Generate again with this portrait"
                  className="rounded-xl border border-border bg-elevated p-2 text-muted hover:text-[#A78BFA]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </Link>
                <button
                  type="button"
                  title="Delete session"
                  onClick={() => setConfirmDeleteId(sess.session_id)}
                  className="rounded-xl border border-danger/30 bg-danger/10 p-2 text-danger hover:bg-danger/20"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      <ConfirmationDialog
        open={Boolean(confirmDeleteId)}
        title="Delete Generation Session?"
        description="This permanently removes this session along with its original and generated photographs."
        confirmLabel="Delete Permanently"
        destructive
        loading={Boolean(busyId)}
        onConfirm={handleConfirmDelete}
        onCancel={() => setConfirmDeleteId(null)}
      />
    </div>
  );
}
