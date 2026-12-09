import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, Scissors, Sparkles, SlidersHorizontal, RotateCcw } from 'lucide-react';
import { hairstylesApi } from '@/services/api';
import { CardSkeleton, EmptyState } from '@/components/common/CommonUI';

const FACE_SHAPES = ['All', 'Oval', 'Round', 'Square', 'Heart', 'Diamond', 'Oblong'];
const HAIR_TYPES = ['All', 'Straight', 'Wavy', 'Curly', 'Coily'];
const LENGTHS = ['All', 'Very Short', 'Short', 'Medium', 'Long'];
const CATEGORIES = ['All', 'Modern', 'Classic', 'Professional', 'Casual', 'Trendy', 'Formal', 'Creative'];
const MAINTENANCE = ['All', 'Low', 'Medium', 'High'];
const FADES = ['All', 'Any Fade', 'Low Taper', 'Mid Fade', 'High Fade', 'Burst Fade', 'Drop Fade', 'None'];

export function ExploreHairstylesPage() {
  const [searchParams] = useSearchParams();
  const [q, setQ] = useState(searchParams.get('q') || '');
  const [faceShape, setFaceShape] = useState(searchParams.get('face_shape') || 'All');
  const [hairType, setHairType] = useState(searchParams.get('hair_type') || 'All');
  const [hairLength, setHairLength] = useState(searchParams.get('hair_length') || 'All');
  const [category, setCategory] = useState(searchParams.get('category') || 'All');
  const [maintenance, setMaintenance] = useState(searchParams.get('maintenance') || 'All');
  const [fadeType, setFadeType] = useState(searchParams.get('fade_type') || 'All');

  const { data, isLoading } = useQuery({
    queryKey: ['hairstyles', q, faceShape, hairType, hairLength, category, maintenance, fadeType],
    queryFn: () =>
      hairstylesApi.search({
        q: q || undefined,
        face_shape: faceShape !== 'All' ? faceShape : undefined,
        hair_type: hairType !== 'All' ? hairType : undefined,
        hair_length: hairLength !== 'All' ? hairLength : undefined,
        category: category !== 'All' ? category : undefined,
        maintenance: maintenance !== 'All' ? maintenance : undefined,
        fade_type: fadeType !== 'All' ? fadeType : undefined,
      }),
  });

  const resetFilters = () => {
    setQ('');
    setFaceShape('All');
    setHairType('All');
    setHairLength('All');
    setCategory('All');
    setMaintenance('All');
    setFadeType('All');
  };

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-[#A78BFA]">
            Curated Style Knowledge Base
          </span>
          <h1 className="mt-1 font-display text-3xl font-bold text-foreground">Explore Hairstyles</h1>
          <p className="mt-1.5 text-sm text-muted">
            Search 55+ structured hairstyles across all hair textures, lengths, and face shapes. Click any style to try it directly on your portrait.
          </p>
        </div>
        <span className="rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-muted">
          Showing <strong className="text-foreground">{data?.total ?? 0}</strong> hairstyles
        </span>
      </div>

      {/* Filter Bar */}
      <div className="rounded-2xl border border-border bg-card p-5 space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search by hairstyle name, fade, or description..."
              aria-label="Search hairstyles"
              className="w-full rounded-xl border border-border bg-surface py-2.5 pl-10 pr-4 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs font-medium text-muted hover:text-foreground"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Filters
          </button>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6">
          {[
            { label: 'Face Shape', value: faceShape, set: setFaceShape, opts: FACE_SHAPES },
            { label: 'Hair Type', value: hairType, set: setHairType, opts: HAIR_TYPES },
            { label: 'Length', value: hairLength, set: setHairLength, opts: LENGTHS },
            { label: 'Category', value: category, set: setCategory, opts: CATEGORIES },
            { label: 'Maintenance', value: maintenance, set: setMaintenance, opts: MAINTENANCE },
            { label: 'Fade Type', value: fadeType, set: setFadeType, opts: FADES },
          ].map((f) => (
            <div key={f.label}>
              <label className="block text-[11px] font-medium text-muted">{f.label}</label>
              <select
                value={f.value}
                onChange={(e) => f.set(e.target.value)}
                className="mt-1 w-full rounded-xl border border-border bg-surface px-2.5 py-2 text-xs text-foreground focus:border-[#A78BFA] focus:outline-none"
              >
                {f.opts.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Results Grid */}
      {isLoading ? (
        <CardSkeleton count={6} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={<SlidersHorizontal className="h-6 w-6" />}
          title="No hairstyles match these filters"
          description="Try broadening your length, fade, or maintenance filter to discover more cuts."
          action={
            <button type="button" onClick={resetFilters} className="accent-button rounded-xl px-5 py-2.5 text-sm">
              Clear All Filters
            </button>
          }
        />
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((style) => (
            <article
              key={style.id}
              className="flex flex-col overflow-hidden rounded-2xl border border-border bg-card transition-all hover:border-[#A78BFA]/60"
            >
              <div className="relative h-48 overflow-hidden bg-gradient-to-br from-[#1b1830] via-[#141418] to-[#0f1018]">
                {style.reference_image_url ? (
                  <img
                    src={style.reference_image_url}
                    alt={`${style.name} reference`}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="flex h-full flex-col items-center justify-center p-6 text-center">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#A78BFA]/15 text-[#A78BFA]">
                      <Scissors className="h-6 w-6" />
                    </div>
                    <span className="mt-2.5 font-display text-sm font-semibold text-white/90">{style.name}</span>
                    <span className="text-[11px] text-zinc-400">{style.hair_length} • {style.category}</span>
                  </div>
                )}
                <span className="absolute left-3 top-3 rounded-full bg-black/75 px-2.5 py-0.5 text-[11px] font-medium text-white backdrop-blur-md">
                  {style.category}
                </span>
                <span className="absolute right-3 top-3 rounded-full bg-[#A78BFA]/90 px-2.5 py-0.5 text-[11px] font-semibold text-[#09090B]">
                  {style.maintenance} Maint.
                </span>
              </div>

              <div className="flex flex-1 flex-col justify-between p-5">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="font-display text-lg font-bold text-foreground">{style.name}</h2>
                    <span className="text-[11px] text-muted">{style.hair_length}</span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-muted">{style.description}</p>

                  <div className="mt-3 space-y-1.5 text-[11px]">
                    <div className="flex flex-wrap gap-1">
                      <span className="text-muted">Faces:</span>
                      {style.suitable_face_shapes.map((fs) => (
                        <span key={fs} className="rounded bg-surface px-1.5 py-0.5 text-foreground">{fs}</span>
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      <span className="text-muted">Textures:</span>
                      {style.suitable_hair_types.map((ht) => (
                        <span key={ht} className="rounded bg-surface px-1.5 py-0.5 text-foreground">{ht}</span>
                      ))}
                    </div>
                  </div>
                </div>

                <Link
                  to={`/studio?hairstyleId=${style.id}`}
                  className="accent-button mt-5 inline-flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs"
                >
                  <Sparkles className="h-3.5 w-3.5" /> Try This Hairstyle
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
