import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Sparkles,
  Wand2,
  History,
  Bookmark,
  Layers,
  ArrowRight,
  Compass,
  ScanFace,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { historyApi, resolveApiImageUrl } from '@/services/api';
import { EmptyState, StatusBadge } from '@/components/common/CommonUI';

export function DashboardPage() {
  const { user } = useAuth();

  const { data: historyData, isLoading: loadingHistory } = useQuery({
    queryKey: ['history'],
    queryFn: historyApi.list,
  });

  const { data: favorites } = useQuery({
    queryKey: ['favorites'],
    queryFn: historyApi.listFavorites,
  });

  const stats = historyData?.stats || {
    total_sessions: 0,
    total_generated_hairstyles: 0,
    total_saved_hairstyles: 0,
  };

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-8 sm:px-6 lg:px-8">
      {/* Welcome Banner */}
      <div className="relative overflow-hidden rounded-3xl border border-border bg-card p-7 shadow-card sm:p-8">
        <div className="ambient-violet pointer-events-none absolute inset-0 opacity-80" />
        <div className="relative flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
          <div>
            <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
              StyleMorph Studio Overview
            </span>
            <h1 className="mt-1.5 font-display text-3xl font-extrabold text-foreground">
              Welcome back, {user?.name?.split(' ')[0] || 'Stylist'}
            </h1>
            <p className="mt-1.5 max-w-xl text-sm text-muted">
              Ready to explore your next haircut? Launch a guided facial analysis or jump straight into the Custom Try-On Studio.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              to="/studio"
              className="accent-button inline-flex items-center gap-2 rounded-2xl px-6 py-3.5 text-sm"
            >
              <ScanFace className="h-4 w-4" /> Start New Analysis
            </Link>
            <Link
              to="/custom-tryon"
              className="inline-flex items-center gap-2 rounded-2xl border border-border bg-elevated px-5 py-3.5 text-sm font-semibold text-foreground hover:border-[#A78BFA]"
            >
              <Wand2 className="h-4 w-4 text-[#A78BFA]" /> Custom Try-On
            </Link>
          </div>
        </div>
      </div>

      {/* Real Database Statistics */}
      <div className="grid gap-4 sm:grid-cols-3">
        {[
          {
            label: 'Total Analyses',
            value: loadingHistory ? '—' : stats.total_sessions,
            icon: Layers,
            accent: 'text-[#A78BFA] bg-[#A78BFA]/15',
          },
          {
            label: 'Generated Hairstyles',
            value: loadingHistory ? '—' : stats.total_generated_hairstyles,
            icon: Sparkles,
            accent: 'text-[#6366F1] bg-[#6366F1]/15',
          },
          {
            label: 'Saved Styles',
            value: loadingHistory ? '—' : stats.total_saved_hairstyles,
            icon: Bookmark,
            accent: 'text-[#22C55E] bg-[#22C55E]/15',
          },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="rounded-3xl border border-border bg-card p-6">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-muted">{stat.label}</span>
                <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${stat.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-4 font-display text-4xl font-extrabold text-foreground">{stat.value}</p>
            </div>
          );
        })}
      </div>

      {/* Recent Virtual Try-Ons */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-display text-xl font-bold text-foreground">Recent Virtual Try-Ons</h2>
          <Link to="/history" className="inline-flex items-center gap-1 text-xs font-semibold text-[#C4B5FD] hover:underline">
            View All Generations <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {!historyData?.sessions?.length ? (
          <EmptyState
            icon={<History className="h-6 w-6" />}
            title="No virtual try-ons yet"
            description="Upload your portrait to discover hairstyles matched to your proportions and preview yourself wearing them."
            action={
              <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm">
                <Sparkles className="h-4 w-4" /> Start Your First Analysis
              </Link>
            }
          />
        ) : (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {historyData.sessions.slice(0, 3).map((sess) => (
              <Link
                key={sess.session_id}
                to={`/results/${sess.session_id}`}
                className="group rounded-3xl border border-border bg-card p-4 transition-all hover:border-[#A78BFA]/60 hover:shadow-card"
              >
                <div className="grid grid-cols-3 gap-2">
                  <div className="aspect-[3/4] overflow-hidden rounded-xl border border-border bg-surface">
                    <img
                      src={resolveApiImageUrl(sess.original_image_url)}
                      alt="Original portrait"
                      className="h-full w-full object-cover"
                    />
                  </div>
                  {sess.generated_thumbnails.slice(0, 2).map((thumb) => (
                    <div key={thumb.id} className="aspect-[3/4] overflow-hidden rounded-xl border border-border bg-surface">
                      <img
                        src={resolveApiImageUrl(thumb.image_url)}
                        alt={thumb.hairstyle_name}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                      />
                    </div>
                  ))}
                </div>
                <div className="mt-3.5 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-bold text-foreground">
                      {sess.face_shape ? `${sess.face_shape} Face Shape` : sess.is_custom_session ? 'Custom Try-On' : 'Haircut Session'}
                    </p>
                    <p className="text-xs text-muted">
                      {new Date(sess.created_at).toLocaleDateString()} • {sess.generated_count} look(s)
                    </p>
                  </div>
                  <StatusBadge status={sess.generation_status} />
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Saved Styles + Recommended Collections */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-3xl border border-border bg-card p-6 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-foreground">Saved Styles</h2>
            <Link to="/saved" className="text-xs font-semibold text-[#C4B5FD] hover:underline">
              Open Saved Collection →
            </Link>
          </div>
          {!favorites?.length ? (
            <p className="mt-4 text-sm text-muted">
              Save your favourite virtual try-on results from any session so you can compare and show them at the salon.
            </p>
          ) : (
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
              {favorites.slice(0, 6).map((fav) => (
                <Link
                  key={fav.id}
                  to={fav.session_id ? `/results/${fav.session_id}` : '/saved'}
                  className="group overflow-hidden rounded-2xl border border-border bg-surface hover:border-[#A78BFA]"
                >
                  {fav.image_url && (
                    <img
                      src={resolveApiImageUrl(fav.image_url)}
                      alt={fav.hairstyle_name || 'Saved style'}
                      className="aspect-[3/4] w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                  )}
                  <p className="truncate px-3 py-2 text-xs font-semibold text-foreground">
                    {fav.hairstyle_name}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-5 lg:col-span-5">
          <div className="rounded-3xl border border-border bg-card p-6">
            <h2 className="font-display text-lg font-bold text-foreground">Recommended Collections</h2>
            <div className="mt-4 space-y-2.5">
              {[
                { label: 'Low-Maintenance Modern Cuts', query: '?maintenance=Low' },
                { label: 'Executive & Professional Styles', query: '?category=Professional' },
                { label: 'Curly & Wavy Texture Picks', query: '?hair_type=Curly' },
                { label: 'Trending Crops & Fades', query: '?fade_type=Any+Fade' },
              ].map((col) => (
                <Link
                  key={col.label}
                  to={`/explore${col.query}`}
                  className="flex items-center justify-between rounded-2xl border border-border bg-elevated/60 px-4 py-3 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
                >
                  <span className="flex items-center gap-2.5">
                    <Compass className="h-4 w-4 text-[#A78BFA]" />
                    {col.label}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-muted" />
                </Link>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-[#A78BFA]/35 bg-gradient-to-br from-[#18181F] to-[#1D1932] p-6">
            <Wand2 className="h-5 w-5 text-[#C4B5FD]" />
            <h3 className="mt-3 font-display text-base font-bold text-white">Have a Specific Haircut in Mind?</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-zinc-300">
              Describe any cut by text prompt or attach an inspiration photo inside our three-panel Custom Studio.
            </p>
            <Link
              to="/custom-tryon"
              className="accent-button mt-4 inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs"
            >
              Launch Custom Studio <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
