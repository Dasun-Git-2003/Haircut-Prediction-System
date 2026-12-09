import React from 'react';
import { Link } from 'react-router-dom';
import { Camera, ShieldCheck, Sparkles, Sliders, ArrowRight } from 'lucide-react';

export function HelpSupportPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
          Guidance & Support
        </span>
        <h1 className="mt-1 font-display text-3xl font-extrabold text-foreground">Help & Support</h1>
        <p className="mt-1 text-sm text-muted">
          Best practices for portrait uploads, understanding AI styling results, and managing your privacy.
        </p>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="rounded-3xl border border-border bg-card p-6">
          <Camera className="h-5 w-5 text-[#A78BFA]" />
          <h2 className="mt-3 font-display text-lg font-bold text-foreground">Getting Photorealistic Results</h2>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-muted">
            <li>• Face a window or soft front light to avoid heavy shadows across your jawline.</li>
            <li>• Keep your head upright and centered so 478 MediaPipe landmarks calibrate accurately.</li>
            <li>• Ensure only one person appears in the frame and remove hats or sunglasses.</li>
            <li>• Use a high-resolution JPG, PNG, or WebP portrait (up to 10 MB).</li>
          </ul>
        </div>

        <div className="rounded-3xl border border-border bg-card p-6">
          <Sparkles className="h-5 w-5 text-[#6366F1]" />
          <h2 className="mt-3 font-display text-lg font-bold text-foreground">Mock vs. Live Gemini Mode</h2>
          <p className="mt-3 text-xs leading-relaxed text-muted">
            In development <strong>Mock Mode</strong>, preview banners indicate sample demo rendering so you can test the complete workflow without consuming Gemini API credits. When the backend is configured with <code className="rounded bg-elevated px-1">AI_MODE=gemini</code> and a billing-enabled <code className="rounded bg-elevated px-1">GEMINI_API_KEY</code>, every hairstyle card is generated live from your original photo.
          </p>
        </div>

        <div className="rounded-3xl border border-border bg-card p-6">
          <Sliders className="h-5 w-5 text-[#C4B5FD]" />
          <h2 className="mt-3 font-display text-lg font-bold text-foreground">Overriding Face Shape & Hair Profile</h2>
          <p className="mt-3 text-xs leading-relaxed text-muted">
            Face shape estimation is a 2D styling guideline rather than a rigid classification. On Step 2 of the analysis wizard, you can adjust your face shape, hair texture, length, or colour before recommendations are generated.
          </p>
        </div>

        <div className="rounded-3xl border border-border bg-card p-6">
          <ShieldCheck className="h-5 w-5 text-[#22C55E]" />
          <h2 className="mt-3 font-display text-lg font-bold text-foreground">Privacy & Data Erasure</h2>
          <p className="mt-3 text-xs leading-relaxed text-muted">
            All photographs are stored privately and served via signed URLs. Delete single images from Results, entire sessions from My Generations, or erase your complete account from Settings.
          </p>
          <Link to="/settings" className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#A78BFA] hover:underline">
            Open Privacy Controls <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
