import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { Navbar } from './Navbar';
import { BrandLogo } from '@/components/common/BrandLogo';

export function Footer() {
  return (
    <footer className="border-t border-border/70 bg-surface">
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-4">
          <div className="md:col-span-2">
            <BrandLogo size="md" showTagline />
            <p className="mt-4 max-w-md text-sm leading-relaxed text-muted">
              Precision computer vision facial geometry analysis paired with identity-preserving
              Generative AI virtual hairstyle try-on—designed to help you step into the salon with clarity.
            </p>
            <div className="mt-5 inline-flex items-center gap-2 rounded-full border border-border bg-card px-3.5 py-1.5 text-xs text-muted">
              <ShieldCheck className="h-3.5 w-3.5 text-[#22C55E]" />
              Private photo storage • Authorized signed URLs • One-click permanent deletion
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-foreground">Experience</h4>
            <ul className="mt-4 space-y-2.5 text-sm text-muted">
              <li><Link to="/studio" className="hover:text-[#C4B5FD] transition-colors">New Face Analysis</Link></li>
              <li><Link to="/custom-tryon" className="hover:text-[#C4B5FD] transition-colors">Custom Try-On Studio</Link></li>
              <li><Link to="/explore" className="hover:text-[#C4B5FD] transition-colors">Explore Hairstyles</Link></li>
              <li><Link to="/dashboard" className="hover:text-[#C4B5FD] transition-colors">Dashboard</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-foreground">Trust & Guidance</h4>
            <ul className="mt-4 space-y-2.5 text-sm text-muted">
              <li><a href="/#face-shape-guide" className="hover:text-[#C4B5FD] transition-colors">Face Shape Guide</a></li>
              <li><a href="/#about" className="hover:text-[#C4B5FD] transition-colors">Privacy & Security</a></li>
              <li><a href="/#faq" className="hover:text-[#C4B5FD] transition-colors">FAQ</a></li>
              <li><Link to="/settings" className="hover:text-[#C4B5FD] transition-colors">Data & Privacy Controls</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-4 border-t border-border/60 pt-6 text-xs text-muted sm:flex-row">
          <p>© {new Date().getFullYear()} StyleMorph AI. All rights reserved.</p>
          <p>AI virtual try-on previews are styling visualizations and not medical advice.</p>
        </div>
      </div>
    </footer>
  );
}

export function AppLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
