import React from 'react';

interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg';
  showTagline?: boolean;
  showWordmark?: boolean;
}

export function BrandLogo({ size = 'md', showTagline = false, showWordmark = true }: BrandLogoProps) {
  const dim = size === 'sm' ? 'h-8 w-8' : size === 'lg' ? 'h-11 w-11' : 'h-9 w-9';
  const titleSize = size === 'sm' ? 'text-base' : size === 'lg' ? 'text-xl' : 'text-lg';

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        viewBox="0 0 64 64"
        fill="none"
        className={`${dim} shrink-0 drop-shadow-[0_4px_14px_rgba(167,139,250,0.35)]`}
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="logoGrad" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#C4B5FD" />
            <stop offset="50%" stopColor="#A78BFA" />
            <stop offset="100%" stopColor="#6366F1" />
          </linearGradient>
          <linearGradient id="logoBg" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#22222C" />
            <stop offset="100%" stopColor="#09090B" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="16" fill="url(#logoBg)" />
        <rect x="1" y="1" width="62" height="62" rx="15" stroke="url(#logoGrad)" strokeOpacity="0.5" strokeWidth="1.5" />
        <path
          d="M18 39C18 24.5 25.5 16 37 16C42.5 16 46.5 18.2 49 21.5C43.5 20.5 37.5 22.8 33.5 27.5C29.5 32.2 28.5 38.5 31 45.5C23.5 45.5 18 43 18 39Z"
          fill="url(#logoGrad)"
          fillOpacity="0.22"
        />
        <path
          d="M19 37C19.2 24.5 26.8 16.5 37.8 16.5C42.8 16.5 46.4 18.4 48.5 21.2"
          stroke="url(#logoGrad)"
          strokeWidth="3.2"
          strokeLinecap="round"
        />
        <path
          d="M23.5 43.5C24.5 32.5 30.8 25.5 40.5 24.8C43.8 24.6 46.5 25.5 48.2 27"
          stroke="#C4B5FD"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
        <path
          d="M31.5 47.5C36.8 47.2 42.2 43.2 44.6 36.2"
          stroke="#F8FAFC"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
        <path
          d="M46 11.5L47.4 14.9L50.8 16.3L47.4 17.7L46 21.1L44.6 17.7L41.2 16.3L44.6 14.9L46 11.5Z"
          fill="#C4B5FD"
        />
      </svg>
      {showWordmark && (
        <span className="flex flex-col">
          <span className={`font-display ${titleSize} font-bold leading-none tracking-tight text-foreground`}>
            StyleMorph <span className="text-[#A78BFA]">AI</span>
          </span>
          {showTagline && (
            <span className="mt-0.5 text-[10px] font-medium text-muted">
              Your Hair. Your Style. Reimagined by AI.
            </span>
          )}
        </span>
      )}
    </span>
  );
}
