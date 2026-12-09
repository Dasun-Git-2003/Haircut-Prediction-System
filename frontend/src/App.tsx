import React from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { AppLayout } from '@/components/layout/AppLayout';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { LandingPage } from '@/pages/LandingPage';
import { LoginPage, RegisterPage } from '@/pages/AuthPages';
import { DashboardPage } from '@/pages/DashboardPage';
import { StudioWizardPage } from '@/pages/StudioWizardPage';
import { ResultsPage } from '@/pages/ResultsPage';
import { CustomTryOnPage } from '@/pages/CustomTryOnPage';
import { ExploreHairstylesPage } from '@/pages/ExploreHairstylesPage';
import { HistoryPage } from '@/pages/HistoryPage';
import { SavedStylesPage } from '@/pages/SavedStylesPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { HelpSupportPage } from '@/pages/HelpSupportPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <Loader2 className="h-7 w-7 animate-spin text-[#A78BFA]" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: `${location.pathname}${location.search}` }} replace />;
  }

  return <>{children}</>;
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            {/* Public Marketing & Explore Routes (Floating Translucent Navbar) */}
            <Route element={<AppLayout />}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/explore" element={<ExploreHairstylesPage />} />
            </Route>

            {/* Full-Bleed Split-Screen Auth Routes */}
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            {/* Authenticated Application Workspace (Collapsible Sidebar Layout) */}
            <Route
              element={
                <ProtectedRoute>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/studio" element={<StudioWizardPage />} />
              <Route path="/results/:sessionId" element={<ResultsPage />} />
              <Route path="/custom-tryon" element={<CustomTryOnPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/saved" element={<SavedStylesPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/help" element={<HelpSupportPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
