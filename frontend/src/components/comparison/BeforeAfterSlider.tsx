import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Maximize2, Minimize2, MoveHorizontal, ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';

interface BeforeAfterSliderProps {
  originalUrl: string;
  generatedUrl: string;
  hairstyleName: string;
  isMock?: boolean;
}

export function BeforeAfterSlider({
  originalUrl,
  generatedUrl,
  hairstyleName,
  isMock,
}: BeforeAfterSliderProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(50);
  const [dragging, setDragging] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [fullscreen, setFullscreen] = useState(false);

  const updateFromClientX = useCallback((clientX: number) => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const pct = ((clientX - rect.left) / Math.max(1, rect.width)) * 100;
    setPosition(Math.max(0, Math.min(100, pct)));
  }, []);

  useEffect(() => {
    if (!dragging) return;
    const onMove = (e: MouseEvent) => updateFromClientX(e.clientX);
    const onTouchMove = (e: TouchEvent) => {
      if (e.touches[0]) updateFromClientX(e.touches[0].clientX);
    };
    const onUp = () => setDragging(false);

    window.addEventListener('mousemove', onMove);
    window.addEventListener('touchmove', onTouchMove, { passive: true });
    window.addEventListener('mouseup', onUp);
    window.addEventListener('touchend', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('touchmove', onTouchMove);
      window.removeEventListener('mouseup', onUp);
      window.removeEventListener('touchend', onUp);
    };
  }, [dragging, updateFromClientX]);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setFullscreen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [fullscreen]);

  const handleSliderKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setPosition((p) => Math.max(0, p - 5));
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      setPosition((p) => Math.min(100, p + 5));
    } else if (e.key === 'Home') {
      e.preventDefault();
      setPosition(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      setPosition(100);
    }
  };

  const sliderBody = (
    <div className="space-y-3">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-foreground">Before & After: {hairstyleName}</span>
          {isMock && (
            <span className="rounded-full bg-warning/15 px-2 py-0.5 text-[11px] font-medium text-warning">
              Mock Demo
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            aria-label="Zoom out"
            onClick={() => setZoom((z) => Math.max(1, +(z - 0.25).toFixed(2)))}
            className="rounded-lg border border-border bg-surface p-1.5 text-muted hover:text-foreground"
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <span className="min-w-[44px] text-center text-xs text-muted">{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            aria-label="Zoom in"
            onClick={() => setZoom((z) => Math.min(2.5, +(z + 0.25).toFixed(2)))}
            className="rounded-lg border border-border bg-surface p-1.5 text-muted hover:text-foreground"
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <button
            type="button"
            aria-label="Reset comparison"
            onClick={() => {
              setZoom(1);
              setPosition(50);
            }}
            className="rounded-lg border border-border bg-surface p-1.5 text-muted hover:text-foreground"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          <button
            type="button"
            aria-label={fullscreen ? 'Exit fullscreen comparison' : 'Open fullscreen comparison'}
            onClick={() => setFullscreen((f) => !f)}
            className="rounded-lg border border-border bg-surface p-1.5 text-muted hover:text-foreground"
          >
            {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Comparison Stage */}
      <div
        ref={containerRef}
        onMouseDown={(e) => {
          setDragging(true);
          updateFromClientX(e.clientX);
        }}
        onTouchStart={(e) => {
          setDragging(true);
          if (e.touches[0]) updateFromClientX(e.touches[0].clientX);
        }}
        className={`relative select-none overflow-hidden rounded-2xl border border-border bg-black ${
          fullscreen ? 'h-[78vh] w-full' : 'aspect-[4/5] max-h-[540px] w-full'
        } cursor-ew-resize`}
      >
        {/* After (Generated) layer */}
        <img
          src={generatedUrl}
          alt={`After: ${hairstyleName}`}
          draggable={false}
          style={{ transform: `scale(${zoom})` }}
          className="h-full w-full object-contain transition-transform duration-150"
        />

        {/* Before (Original) clipped layer */}
        <div
          className="absolute inset-0 overflow-hidden"
          style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}
        >
          <img
            src={originalUrl}
            alt="Before: Original portrait"
            draggable={false}
            style={{ transform: `scale(${zoom})` }}
            className="h-full w-full object-contain transition-transform duration-150"
          />
        </div>

        {/* Labels */}
        <span className="pointer-events-none absolute left-3 top-3 rounded-full bg-black/70 px-3 py-1 text-xs font-medium text-white backdrop-blur-md">
          Before (Original)
        </span>
        <span className="pointer-events-none absolute right-3 top-3 rounded-full bg-[#6366F1]/90 px-3 py-1 text-xs font-medium text-white backdrop-blur-md">
          After ({hairstyleName})
        </span>

        {/* Divider & Keyboard-accessible Handle */}
        <div
          className="absolute inset-y-0 w-0.5 bg-white shadow-[0_0_12px_rgba(0,0,0,0.8)]"
          style={{ left: `${position}%` }}
        >
          <div
            role="slider"
            tabIndex={0}
            aria-label="Before and after image comparison slider"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(position)}
            onKeyDown={handleSliderKeyDown}
            className="absolute left-1/2 top-1/2 flex h-10 w-10 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-[#18181B]/90 text-white shadow-lg focus:outline-none focus:ring-2 focus:ring-[#A78BFA]"
          >
            <MoveHorizontal className="h-4 w-4" />
          </div>
        </div>
      </div>

      <p className="text-center text-xs text-muted">
        Drag the handle or use Left / Right arrow keys to compare your original portrait with the virtual try-on.
      </p>
    </div>
  );

  if (fullscreen) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4 backdrop-blur-md sm:p-8">
        <div className="w-full max-w-5xl rounded-2xl border border-border bg-card p-5">{sliderBody}</div>
      </div>
    );
  }

  return <div className="rounded-2xl border border-border bg-card p-5">{sliderBody}</div>;
}
