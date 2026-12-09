import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { Menu, X, Sun, Moon, LogOut, LayoutDashboard, ArrowRight } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useTheme } from '@/context/ThemeContext';
import { BrandLogo } from '@/components/common/BrandLogo';

export function Navbar() {
  const { isAuthenticated, user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isLanding = location.pathname === '/';

  const handleLogout = async () => {
    await logout();
    setMobileOpen(false);
    navigate('/');
  };

  const navLinkClass = (active: boolean) =>
    `relative text-sm font-medium transition-colors ${
      active ? 'text-[#C4B5FD]' : 'text-muted hover:text-foreground'
    }`;

  return (
    <header className="sticky top-0 z-50 px-3 pt-3 sm:px-6">
      <div className="glass-nav mx-auto flex h-16 max-w-7xl items-center justify-between rounded-2xl px-4 sm:px-6">
        {/* Left: Logo + Brand */}
        <Link to="/" className="transition-opacity hover:opacity-90" aria-label="StyleMorph AI Home">
          <BrandLogo size="sm" />
        </Link>

        {/* Centre: Navigation */}
        <nav aria-label="Primary navigation" className="hidden items-center gap-7 lg:flex">
          <Link to="/" className={navLinkClass(location.pathname === '/')}>
            Home
          </Link>
          {isLanding ? (
            <a href="#how-it-works" className={navLinkClass(false)}>
              How It Works
            </a>
          ) : (
            <Link to="/#how-it-works" className={navLinkClass(false)}>
              How It Works
            </Link>
          )}
          <Link to="/explore" className={navLinkClass(location.pathname === '/explore')}>
            Explore Styles
          </Link>
          <Link
            to={isAuthenticated ? '/custom-tryon' : '/studio'}
            className={navLinkClass(location.pathname === '/custom-tryon' || location.pathname === '/studio')}
          >
            Virtual Try-On
          </Link>
          {isLanding ? (
            <a href="#about" className={navLinkClass(false)}>
              About
            </a>
          ) : (
            <Link to="/#about" className={navLinkClass(false)}>
              About
            </Link>
          )}
        </nav>

        {/* Right: Theme + Auth CTAs */}
        <div className="hidden items-center gap-2.5 lg:flex">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated/80 text-muted hover:border-[#A78BFA]/50 hover:text-foreground transition-colors"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {isAuthenticated ? (
            <>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-xl border border-border bg-elevated/80 px-3.5 py-2 text-xs font-semibold text-foreground hover:border-[#A78BFA]/60 transition-colors"
              >
                <LayoutDashboard className="h-3.5 w-3.5 text-[#A78BFA]" />
                Dashboard
              </Link>
              <Link
                to="/studio"
                className="accent-button inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs"
              >
                New Analysis
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                title={`Sign out (${user?.email})`}
                aria-label="Sign out"
                className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated/70 text-muted hover:text-danger transition-colors"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="rounded-xl px-3.5 py-2 text-sm font-medium text-muted hover:text-foreground transition-colors"
              >
                Sign In
              </Link>
              <Link
                to="/register"
                className="accent-button inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs sm:text-sm"
              >
                Get Started
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </>
          )}
        </div>

        {/* Mobile Controls */}
        <div className="flex items-center gap-2 lg:hidden">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated text-muted"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated text-foreground"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Menu Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="glass-nav mx-auto mt-2 max-w-7xl rounded-2xl p-4 lg:hidden"
          >
            <div className="flex flex-col space-y-1">
              <Link to="/" onClick={() => setMobileOpen(false)} className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-elevated">
                Home
              </Link>
              <a href="/#how-it-works" onClick={() => setMobileOpen(false)} className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-elevated">
                How It Works
              </a>
              <Link to="/explore" onClick={() => setMobileOpen(false)} className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-elevated">
                Explore Styles
              </Link>
              <Link to="/custom-tryon" onClick={() => setMobileOpen(false)} className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-elevated">
                Virtual Try-On
              </Link>
              <a href="/#about" onClick={() => setMobileOpen(false)} className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-elevated">
                About
              </a>
              <div className="mt-3 flex flex-col gap-2 border-t border-border pt-3">
                {isAuthenticated ? (
                  <>
                    <Link
                      to="/dashboard"
                      onClick={() => setMobileOpen(false)}
                      className="rounded-xl border border-border bg-elevated px-4 py-2.5 text-center text-sm font-semibold"
                    >
                      Open Dashboard
                    </Link>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="rounded-xl border border-danger/30 bg-danger/10 px-4 py-2.5 text-sm font-semibold text-danger"
                    >
                      Sign Out
                    </button>
                  </>
                ) : (
                  <>
                    <Link
                      to="/login"
                      onClick={() => setMobileOpen(false)}
                      className="rounded-xl border border-border bg-elevated px-4 py-2.5 text-center text-sm font-medium"
                    >
                      Sign In
                    </Link>
                    <Link
                      to="/register"
                      onClick={() => setMobileOpen(false)}
                      className="accent-button rounded-xl px-4 py-2.5 text-center text-sm"
                    >
                      Get Started
                    </Link>
                  </>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
