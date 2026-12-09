import React from 'react';
import type { FaceShape } from '@/types';

const SHAPE_PATHS: Record<FaceShape, string> = {
  Oval: 'M40 12 C56 12 64 26 64 44 C64 62 54 78 40 78 C26 78 16 62 16 44 C16 26 24 12 40 12 Z',
  Round: 'M40 16 C58 16 67 28 67 45 C67 62 57 74 40 74 C23 74 13 62 13 45 C13 28 22 16 40 16 Z',
  Square: 'M40 14 C56 14 64 19 64 34 L63 60 C62 71 54 75 40 76 C26 75 18 71 17 60 L16 34 C16 19 24 14 40 14 Z',
  Heart: 'M40 13 C57 13 66 23 64 38 C62 53 50 70 40 78 C30 70 18 53 16 38 C14 23 23 13 40 13 Z',
  Diamond: 'M40 12 C50 12 56 22 65 44 C56 64 48 76 40 78 C32 76 24 64 15 44 C24 22 30 12 40 12 Z',
  Oblong: 'M40 8 C53 8 60 20 60 44 C60 66 53 80 40 82 C27 80 20 66 20 44 C20 20 27 8 40 8 Z',
};

export function FaceShapeIllustration({ shape, className = 'h-20 w-20' }: { shape: FaceShape; className?: string }) {
  return (
    <svg viewBox="0 0 80 90" fill="none" className={className} aria-label={`${shape} face shape diagram`}>
      {/* Vertical proportion axis */}
      <line x1="40" y1="6" x2="40" y2="84" stroke="#A78BFA" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2.5 2.5" />
      {/* Forehead, Cheekbone, Jaw horizontal guides */}
      <line x1="18" y1="26" x2="62" y2="26" stroke="#6366F1" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2 2" />
      <line x1="12" y1="45" x2="68" y2="45" stroke="#A78BFA" strokeOpacity="0.55" strokeWidth="1" strokeDasharray="2 2" />
      <line x1="20" y1="64" x2="60" y2="64" stroke="#6366F1" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2 2" />
      {/* Minimalist face outline */}
      <path d={SHAPE_PATHS[shape]} fill="#A78BFA" fillOpacity="0.08" stroke="#C4B5FD" strokeWidth="1.8" />
      {/* Key measurement nodes */}
      <circle cx="40" cy="14" r="2" fill="#A78BFA" />
      <circle cx="40" cy="76" r="2" fill="#A78BFA" />
      <circle cx="16" cy="45" r="2" fill="#6366F1" />
      <circle cx="64" cy="45" r="2" fill="#6366F1" />
    </svg>
  );
}
