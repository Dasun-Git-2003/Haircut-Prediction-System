import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck, User as UserIcon, Sun, Moon, Trash2, Save, Sliders } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useTheme } from '@/context/ThemeContext';
import { useToast } from '@/context/ToastContext';
import { DEFAULT_PREFERENCES } from '@/components/hairstyles/PreferencesForm';
import { ConfirmationDialog } from '@/components/common/ConfirmationDialog';
import { extractErrorMessage, historyApi } from '@/services/api';
import type { UserPreferences } from '@/types';

export function SettingsPage() {
  const { user, updateProfile, deleteAccount } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { notify } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [name, setName] = useState(user?.name || '');
  const [prefs, setPrefs] = useState<UserPreferences>({
    ...DEFAULT_PREFERENCES,
    ...(user?.preferences || {}),
  });
  const [saving, setSaving] = useState(false);
  const [confirmClearHistory, setConfirmClearHistory] = useState(false);
  const [confirmDeleteAccount, setConfirmDeleteAccount] = useState(false);
  const [busyDestructive, setBusyDestructive] = useState(false);

  const { data: historyData } = useQuery({
    queryKey: ['history'],
    queryFn: historyApi.list,
  });

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updateProfile({ name: name.trim(), preferences: prefs });
      notify('success', 'Settings Saved', 'Profile and default styling preferences updated.');
    } catch (err) {
      notify('error', 'Could not save settings', extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleClearAllHistory = async () => {
    setBusyDestructive(true);
    try {
      const sessions = historyData?.sessions || [];
      for (const s of sessions) {
        await historyApi.deleteSession(s.session_id);
      }
      queryClient.invalidateQueries({ queryKey: ['history'] });
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
      notify('success', 'Generation History Cleared', `Deleted ${sessions.length} session(s) and associated photos.`);
    } finally {
      setBusyDestructive(false);
      setConfirmClearHistory(false);
    }
  };

  const handleDeleteAccount = async () => {
    setBusyDestructive(true);
    try {
      await deleteAccount();
      notify('info', 'Account Deleted', 'Your account and all stored photographs have been permanently erased.');
      navigate('/');
    } finally {
      setBusyDestructive(false);
      setConfirmDeleteAccount(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
          Account & Privacy
        </span>
        <h1 className="mt-1 font-display text-3xl font-extrabold text-foreground">Settings</h1>
        <p className="mt-1 text-sm text-muted">
          Manage your profile, default AI styling preferences, theme, and data privacy controls.
        </p>
      </div>

      <form onSubmit={handleSaveSettings} className="space-y-6">
        {/* Profile */}
        <section className="rounded-3xl border border-border bg-card p-6">
          <div className="flex items-center gap-2.5 text-base font-bold text-foreground">
            <UserIcon className="h-4 w-4 text-[#A78BFA]" /> Profile Information
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-muted">Full Name</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3.5 py-2.5 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Email Address</label>
              <input
                type="email"
                value={user?.email || ''}
                disabled
                className="mt-1.5 w-full rounded-xl border border-border bg-elevated/60 px-3.5 py-2.5 text-sm text-muted"
              />
            </div>
          </div>
        </section>

        {/* Theme */}
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-border bg-card p-6">
          <div>
            <h2 className="text-base font-bold text-foreground">Appearance Theme</h2>
            <p className="mt-1 text-xs text-muted">Switch between StyleMorph luxury dark mode and crisp light mode.</p>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            className="inline-flex items-center gap-2 rounded-xl border border-border bg-elevated px-4 py-2.5 text-xs font-semibold text-foreground hover:border-[#A78BFA]"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4 text-[#A78BFA]" /> : <Moon className="h-4 w-4 text-[#6366F1]" />}
            Current: {theme === 'dark' ? 'Dark Mode' : 'Light Mode'}
          </button>
        </section>

        {/* Default Hairstyle & Generation Preferences */}
        <section className="rounded-3xl border border-border bg-card p-6 space-y-4">
          <div className="flex items-center gap-2.5 text-base font-bold text-foreground">
            <Sliders className="h-4 w-4 text-[#A78BFA]" /> Default Styling & Generation Preferences
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-muted">Default Hairstyle Category</label>
              <select
                value={prefs.hairstyle_category}
                onChange={(e) => setPrefs({ ...prefs, hairstyle_category: e.target.value })}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3.5 py-2.5 text-sm text-foreground"
              >
                <option value="All styles">All Styles</option>
                <option value="Masculine styles">Masculine</option>
                <option value="Feminine styles">Feminine</option>
                <option value="Unisex styles">Unisex</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Default Maintenance Level</label>
              <select
                value={prefs.maintenance_level}
                onChange={(e) => setPrefs({ ...prefs, maintenance_level: e.target.value })}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3.5 py-2.5 text-sm text-foreground"
              >
                <option value="Any">Any</option>
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
              </select>
            </div>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {(
              [
                ['keep_facial_hair', 'Always keep facial hair unchanged'],
                ['keep_hairline', 'Respect natural existing hairline'],
                ['avoid_extreme', 'Avoid extreme or experimental cuts'],
                ['consent_for_identity_check', 'Enable ephemeral post-generation identity check'],
              ] as const
            ).map(([k, label]) => (
              <label key={k} className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs">
                <input
                  type="checkbox"
                  checked={Boolean(prefs[k])}
                  onChange={(e) => setPrefs({ ...prefs, [k]: e.target.checked })}
                  className="h-4 w-4 accent-[#A78BFA]"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <div className="flex justify-end pt-2">
            <button type="submit" disabled={saving} className="accent-button inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-xs">
              <Save className="h-3.5 w-3.5" /> {saving ? 'Saving...' : 'Save Preferences'}
            </button>
          </div>
        </section>
      </form>

      {/* Privacy, Retention & Danger Zone */}
      <section className="rounded-3xl border border-border bg-card p-6 space-y-4">
        <div className="flex items-center gap-2.5 text-base font-bold text-foreground">
          <ShieldCheck className="h-4 w-4 text-[#22C55E]" /> Privacy, Photo Retention & Data Erasure
        </div>
        <p className="text-xs leading-relaxed text-muted">
          Uploaded portraits and generated try-on images are stored privately with owner-only signed URLs and
          never published publicly. No biometric face embeddings are persisted in the database. You retain full
          control to erase your history or account permanently at any time.
        </p>

        <div className="flex flex-wrap gap-3 pt-2">
          <button
            type="button"
            disabled={!historyData?.sessions?.length}
            onClick={() => setConfirmClearHistory(true)}
            className="inline-flex items-center gap-2 rounded-xl border border-warning/40 bg-warning/10 px-4 py-2.5 text-xs font-semibold text-warning hover:bg-warning/20 disabled:opacity-40"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete All Generation History ({historyData?.sessions?.length ?? 0})
          </button>

          <button
            type="button"
            onClick={() => setConfirmDeleteAccount(true)}
            className="inline-flex items-center gap-2 rounded-xl border border-danger/40 bg-danger/10 px-4 py-2.5 text-xs font-semibold text-danger hover:bg-danger/20"
          >
            <Trash2 className="h-3.5 w-3.5" /> Permanently Delete Account
          </button>
        </div>
      </section>

      <ConfirmationDialog
        open={confirmClearHistory}
        title="Delete All Generation History?"
        description="This permanently erases every analysis session, original portrait, and generated virtual try-on image in your account."
        confirmLabel="Erase All History"
        destructive
        loading={busyDestructive}
        onConfirm={handleClearAllHistory}
        onCancel={() => setConfirmClearHistory(false)}
      />

      <ConfirmationDialog
        open={confirmDeleteAccount}
        title="Permanently Delete Your Account?"
        description="Your account profile, all analysis sessions, saved styles, and stored photographs will be permanently deleted and cannot be recovered."
        confirmLabel="Yes, Delete Account"
        destructive
        loading={busyDestructive}
        onConfirm={handleDeleteAccount}
        onCancel={() => setConfirmDeleteAccount(false)}
      />
    </div>
  );
}
