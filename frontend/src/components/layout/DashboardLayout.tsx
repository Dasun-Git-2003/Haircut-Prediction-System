import React, { useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  LayoutDashboard,
  ScanFace,
  Wand2,
  Compass,
  History,
  Bookmark,
  Settings,
  HelpCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sun,
  Moon,
  Bell,
  LogOut,
  ChevronRight,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useTheme } from '@/context/ThemeContext';
import { BrandLogo } from '@/components/common/BrandLogo';
import { historyApi } from '@/services/api';

const NAV_ITEMS = [
  { label: 'Overview', to: '/dashboard', icon: LayoutDashboard },
  { label: 'New Analysis', to: '/studio', icon: ScanFace },
  { label: 'Virtual Try-On', to: '/custom-tryon', icon: Wand2 },
  { label: 'Explore Hairstyles', to: '/explore', icon: Compass },
  { label: 'My Generations', to: '/history', icon: History },
  { label: 'Saved Styles', to: '/saved', icon: Bookmark },
  { label: 'Settings', to: '/settings', icon: Settings },
  { label: 'Help & Support', to: '/help', icon: HelpCircle },
];

const ROUTE_TITLES: Record<string, string> = {
  '/dashboard': 'Overview',
  '/studio': 'New Haircut Analysis',
  '/custom-tryon': 'Custom Virtual Try-On Studio',
  '/explore': 'Explore Hairstyles',
  '/history': 'My Generations',
  '/saved': 'Saved Styles',
  '/settings': 'Settings & Privacy',
  '/help': 'Help & Support',
};

export function DashboardLayout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: historyData } = useQuery({
    queryKey: ['history'],
    queryFn: historyApi.list,
    staleTime: 60_000,
  });

  const currentTitle = location.pathname.startsWith('/results/')
    ? 'Transformation Results'
    : ROUTE_TITLES[location.pathname] || 'Workspace';

  const initials = (user?.name || user?.email || 'SM')
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('');

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    if (trimmed) {
      navigate(`/explore?q=${encodeURIComponent(trimmed)}`);
      setSearchQuery('');
    }
  };

  const handleSignOut = async () => {
    await logout();
    navigate('/');
  };

  const renderSidebarLinks = (isCompact: boolean, onItemClick?: () => void) => (
    <nav aria-label="Workspace navigation" className="flex-1 space-y-1 px-3 py-4">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const active =
          location.pathname === item.to ||
          (item.to === '/history' && location.pathname.startsWith('/results/'));
        return (
          <Link
            key={item.to}
            to={item.to}
            onClick={onItemClick}
            title={isCompact ? item.label : undefined}
            className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
              active
                ? 'bg-gradient-to-r from-[#A78BFA]/20 to-[#6366F1]/15 text-[#F8FAFC] border border-[#A78BFA]/35 shadow-sm'
                : 'text-muted border border-transparent hover:bg-elevated/80 hover:text-foreground'
            }`}
          >
            <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-[#A78BFA]' : 'text-muted group-hover:text-foreground'}`} />
            {!isCompact && <span className="truncate">{item.label}</span>}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-border bg-surface transition-all duration-200 lg:flex ${
          collapsed ? 'w-[76px]' : 'w-64'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-border px-4">
          <Link to="/" className="overflow-hidden">
            <BrandLogo size="sm" showWordmark={!collapsed} />
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="rounded-lg p-1.5 text-muted hover:bg-elevated hover:text-foreground transition-colors"
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>
        </div>

        {renderSidebarLinks(collapsed)}

        <div className="border-t border-border p-3">
          <button
            type="button"
            onClick={handleSignOut}
            title={collapsed ? 'Sign Out' : undefined}
            className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-muted hover:bg-danger/10 hover:text-danger transition-colors"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Sidebar Slide-Over */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-72 flex-col border-r border-border bg-surface">
            <div className="flex h-16 items-center justify-between border-b border-border px-4">
              <BrandLogo size="sm" />
              <button
                type="button"
                aria-label="Close navigation menu"
                onClick={() => setMobileOpen(false)}
                className="rounded-lg p-1.5 text-muted hover:text-foreground"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderSidebarLinks(false, () => setMobileOpen(false))}
            <div className="border-t border-border p-3">
              <button
                type="button"
                onClick={handleSignOut}
                className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-danger hover:bg-danger/10"
              >
                <LogOut className="h-4 w-4" /> Sign Out
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Workspace Top Navigation */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/80 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open workspace navigation"
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-card text-foreground lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            {/* Breadcrumbs */}
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs sm:text-sm">
              <Link to="/dashboard" className="text-muted hover:text-foreground">
                StyleMorph
              </Link>
              <ChevronRight className="h-3.5 w-3.5 text-muted" />
              <span className="truncate font-semibold text-foreground">{currentTitle}</span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Search */}
            <form onSubmit={handleSearch} className="relative hidden md:block">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search hairstyles..."
                aria-label="Search hairstyles"
                className="w-56 rounded-xl border border-border bg-card py-2 pl-9 pr-3 text-xs text-foreground placeholder:text-muted focus:w-64 focus:border-[#A78BFA] focus:outline-none transition-all"
              />
            </form>

            {/* Theme toggle */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-card text-muted hover:border-[#A78BFA]/50 hover:text-foreground transition-colors"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="View notifications"
                className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-card text-muted hover:border-[#A78BFA]/50 hover:text-foreground transition-colors"
              >
                <Bell className="h-4 w-4" />
                {Boolean(historyData?.sessions?.length) && (
                  <span className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-[#A78BFA]" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-2xl border border-border bg-card p-4 shadow-card">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-foreground">Recent Activity</span>
                    <button type="button" onClick={() => setNotifOpen(false)} className="text-[11px] text-muted hover:text-foreground">
                      Close
                    </button>
                  </div>
                  {!historyData?.sessions?.length ? (
                    <p className="mt-3 text-xs text-muted">No generation updates yet.</p>
                  ) : (
                    <ul className="mt-3 space-y-2">
                      {historyData.sessions.slice(0, 3).map((s) => (
                        <li key={s.session_id}>
                          <Link
                            to={`/results/${s.session_id}`}
                            onClick={() => setNotifOpen(false)}
                            className="block rounded-xl bg-elevated/70 p-2.5 text-xs hover:bg-elevated"
                          >
                            <p className="font-medium text-foreground">
                              {s.face_shape ? `${s.face_shape} Analysis` : 'Custom Try-On'} • {s.generated_count} look(s)
                            </p>
                            <p className="mt-0.5 text-[11px] text-muted">
                              Status: {s.generation_status}
                            </p>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            {/* User Avatar */}
            <Link
              to="/settings"
              title={`${user?.name || 'Profile'} (${user?.email || ''})`}
              className="flex items-center gap-2 rounded-xl border border-border bg-card py-1 pl-1 pr-2.5 hover:border-[#A78BFA]/50 transition-colors"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[#A78BFA] to-[#6366F1] text-xs font-bold text-white">
                {initials || 'SM'}
              </div>
              <span className="hidden max-w-[100px] truncate text-xs font-medium text-foreground sm:block">
                {user?.name?.split(' ')[0] || 'Account'}
              </span>
            </Link>
          </div>
        </header>

        {/* Workspace Page Body */}
        <main className="flex-1 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
