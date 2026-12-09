import React from 'react';
import { AlertTriangle, CheckCircle2, Clock, Loader2, XCircle, Info } from 'lucide-react';
import type { JobState } from '@/types';

export function StatusBadge({ status }: { status: JobState | string }) {
  const s = status.toUpperCase();
  if (s === 'COMPLETED') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#22C55E]/15 px-2.5 py-0.5 text-xs font-medium text-[#22C55E]">
        <CheckCircle2 className="h-3.5 w-3.5" /> Completed
      </span>
    );
  }
  if (s === 'PARTIALLY_COMPLETED') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F59E0B]/15 px-2.5 py-0.5 text-xs font-medium text-[#F59E0B]">
        <AlertTriangle className="h-3.5 w-3.5" /> Partial
      </span>
    );
  }
  if (s === 'FAILED' || s === 'CANCELLED') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EF4444]/15 px-2.5 py-0.5 text-xs font-medium text-[#EF4444]">
        <XCircle className="h-3.5 w-3.5" /> {s === 'CANCELLED' ? 'Cancelled' : 'Failed'}
      </span>
    );
  }
  if (['ANALYZING', 'RECOMMENDING', 'GENERATING', 'VALIDATING'].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#A78BFA]/15 px-2.5 py-0.5 text-xs font-medium text-[#A78BFA]">
        <Loader2 className="h-3.5 w-3.5 animate-spin" /> {s.charAt(0) + s.slice(1).toLowerCase()}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-surface px-2.5 py-0.5 text-xs font-medium text-muted">
      <Clock className="h-3.5 w-3.5" /> Pending
    </span>
  );
}

export function MockModeBanner({ isMock }: { isMock: boolean }) {
  if (!isMock) return null;
  return (
    <div className="flex items-start gap-3 rounded-xl border border-[#F59E0B]/40 bg-[#F59E0B]/10 px-4 py-3 text-xs text-[#F59E0B]">
      <Info className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        <span className="font-semibold">Development Mock Mode Active:</span> These preview images are
        labelled demonstration outputs created without calling paid Gemini image credits. Set{' '}
        <code className="rounded bg-black/20 px-1 py-0.5">AI_MODE=gemini</code> with a billing-enabled{' '}
        <code className="rounded bg-black/20 px-1 py-0.5">GEMINI_API_KEY</code> for live photorealistic virtual try-on.
      </div>
    </div>
  );
}

export function CardSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="animate-pulse rounded-2xl border border-border bg-card p-5">
          <div className="aspect-[4/5] w-full rounded-xl bg-surface" />
          <div className="mt-4 h-5 w-2/3 rounded bg-surface" />
          <div className="mt-2 h-4 w-full rounded bg-surface" />
          <div className="mt-2 h-4 w-4/5 rounded bg-surface" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-border bg-card/50 px-6 py-14 text-center">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#A78BFA]/15 text-[#A78BFA]">
        {icon}
      </div>
      <h3 className="mt-4 text-lg font-semibold text-foreground">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-muted">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
