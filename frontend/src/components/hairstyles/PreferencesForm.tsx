import React from 'react';
import { Sparkles, Check } from 'lucide-react';
import type { UserPreferences } from '@/types';

export const DEFAULT_PREFERENCES: UserPreferences = {
  hairstyle_category: 'All styles',
  preferred_length: 'AI decides',
  preferred_style: 'AI decides',
  maintenance_level: 'Any',
  hair_texture: 'Keep natural texture',
  hair_colour: 'Keep original colour',
  custom_colour: '',
  keep_facial_hair: true,
  avoid_extreme: false,
  prefer_low_maintenance: false,
  keep_hairline: true,
  only_immediately_achievable: false,
  allow_hair_growth: true,
  consent_for_identity_check: false,
};

const CATEGORIES = [
  { label: 'All Styles', value: 'All styles' },
  { label: 'Masculine', value: 'Masculine styles' },
  { label: 'Feminine', value: 'Feminine styles' },
  { label: 'Unisex', value: 'Unisex styles' },
];
const LENGTHS = [
  { label: 'AI Decides', value: 'AI decides' },
  { label: 'Very Short', value: 'Very short' },
  { label: 'Short', value: 'Short' },
  { label: 'Medium', value: 'Medium' },
  { label: 'Long', value: 'Long' },
];
const STYLES = [
  { label: 'AI Decides', value: 'AI decides' },
  { label: 'Professional', value: 'Professional' },
  { label: 'Classic', value: 'Classic' },
  { label: 'Modern', value: 'Modern' },
  { label: 'Casual', value: 'Casual' },
  { label: 'Trendy', value: 'Trendy' },
  { label: 'Creative', value: 'Creative' },
];
const MAINTENANCE = ['Any', 'Low', 'Medium', 'High'];
const TEXTURES = [
  { label: 'Keep Natural', value: 'Keep natural texture' },
  { label: 'Straight', value: 'Straight' },
  { label: 'Wavy', value: 'Wavy' },
  { label: 'Curly', value: 'Curly' },
  { label: 'Coily', value: 'Coily' },
];
const COLOURS = [
  { label: 'Keep Original', value: 'Keep original colour', swatch: 'linear-gradient(135deg,#A78BFA,#6366F1)' },
  { label: 'Black', value: 'Black', swatch: '#141418' },
  { label: 'Brown', value: 'Brown', swatch: '#5B3A29' },
  { label: 'Blonde', value: 'Blonde', swatch: '#D6B676' },
  { label: 'Grey', value: 'Grey', swatch: '#9CA3AF' },
  { label: 'Custom', value: 'Custom colour', swatch: 'conic-gradient(#A78BFA,#6366F1,#EC4899,#A78BFA)' },
];

interface PreferencesFormProps {
  value: UserPreferences;
  onChange: (next: UserPreferences) => void;
  recommendationCount?: number;
  onRecommendationCountChange?: (count: number) => void;
  onSubmit: (prefs: UserPreferences) => void;
  onSkip?: () => void;
  submitting?: boolean;
  submitLabel?: string;
}

export function PreferencesForm({
  value,
  onChange,
  recommendationCount = 2,
  onRecommendationCountChange,
  onSubmit,
  onSkip,
  submitting,
  submitLabel = 'Generate My New Look',
}: PreferencesFormProps) {
  const setField = <K extends keyof UserPreferences>(key: K, fieldVal: UserPreferences[K]) => {
    onChange({ ...value, [key]: fieldVal });
  };

  return (
    <div className="space-y-7 rounded-3xl border border-border bg-card p-6 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-5">
        <div>
          <h3 className="font-display text-xl font-bold text-foreground">Make It Your Style</h3>
          <p className="mt-1 text-xs text-muted">
            Select cards below to guide recommendations, or skip and let StyleMorph AI decide.
          </p>
        </div>
        {onSkip && (
          <button
            type="button"
            disabled={submitting}
            onClick={onSkip}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#A78BFA]/45 bg-[#A78BFA]/10 px-4 py-2.5 text-xs font-semibold text-[#C4B5FD] hover:bg-[#A78BFA]/20 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" /> Skip — Let AI Decide
          </button>
        )}
      </div>

      {/* Category */}
      <div>
        <label className="block text-sm font-semibold text-foreground">Hairstyle Category</label>
        <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          {CATEGORIES.map((opt) => {
            const active = value.hairstyle_category === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setField('hairstyle_category', opt.value)}
                className={`flex items-center justify-between rounded-2xl border px-4 py-3 text-xs font-semibold transition-all ${
                  active
                    ? 'border-[#A78BFA] bg-gradient-to-r from-[#A78BFA]/20 to-[#6366F1]/15 text-foreground shadow-sm'
                    : 'border-border bg-elevated/60 text-muted hover:border-[#A78BFA]/40 hover:text-foreground'
                }`}
              >
                <span>{opt.label}</span>
                {active && <Check className="h-3.5 w-3.5 text-[#A78BFA]" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* Preferred Length */}
      <div>
        <label className="block text-sm font-semibold text-foreground">Preferred Length</label>
        <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {LENGTHS.map((opt) => {
            const active = value.preferred_length === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setField('preferred_length', opt.value)}
                className={`rounded-2xl border px-3.5 py-3 text-xs font-semibold transition-all ${
                  active
                    ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                    : 'border-border bg-elevated/60 text-muted hover:border-[#A78BFA]/40 hover:text-foreground'
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Style Preference */}
      <div>
        <label className="block text-sm font-semibold text-foreground">Style Preference</label>
        <div className="mt-3 flex flex-wrap gap-2.5">
          {STYLES.map((opt) => {
            const active = value.preferred_style === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setField('preferred_style', opt.value)}
                className={`rounded-2xl border px-4 py-2.5 text-xs font-semibold transition-all ${
                  active
                    ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                    : 'border-border bg-elevated/60 text-muted hover:border-[#A78BFA]/40 hover:text-foreground'
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Maintenance & Texture */}
      <div className="grid gap-6 md:grid-cols-2">
        <div>
          <label className="block text-sm font-semibold text-foreground">Maintenance Level</label>
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
            {MAINTENANCE.map((opt) => {
              const active = value.maintenance_level === opt;
              return (
                <button
                  key={opt}
                  type="button"
                  onClick={() => setField('maintenance_level', opt)}
                  className={`rounded-2xl border px-3 py-2.5 text-xs font-semibold transition-all ${
                    active
                      ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                      : 'border-border bg-elevated/60 text-muted hover:text-foreground'
                  }`}
                >
                  {opt}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-foreground">Hair Texture</label>
          <div className="mt-3 flex flex-wrap gap-2">
            {TEXTURES.map((opt) => {
              const active = value.hair_texture === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setField('hair_texture', opt.value)}
                  className={`rounded-2xl border px-3.5 py-2.5 text-xs font-semibold transition-all ${
                    active
                      ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                      : 'border-border bg-elevated/60 text-muted hover:text-foreground'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Hair Colour Swatch Cards */}
      <div>
        <label className="block text-sm font-semibold text-foreground">Hair Colour</label>
        <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-6">
          {COLOURS.map((opt) => {
            const active = value.hair_colour === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setField('hair_colour', opt.value)}
                className={`flex items-center gap-2 rounded-2xl border px-3 py-2.5 text-xs font-semibold transition-all ${
                  active
                    ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground'
                    : 'border-border bg-elevated/60 text-muted hover:text-foreground'
                }`}
              >
                <span
                  className="h-4 w-4 shrink-0 rounded-full border border-white/20"
                  style={{ background: opt.swatch }}
                />
                <span className="truncate">{opt.label}</span>
              </button>
            );
          })}
        </div>
        {value.hair_colour === 'Custom colour' && (
          <input
            type="text"
            placeholder="Describe custom shade (e.g., Warm Chestnut, Ash Brown, Subtle Highlights)"
            value={value.custom_colour || ''}
            onChange={(e) => setField('custom_colour', e.target.value)}
            className="mt-3 w-full max-w-md rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
        )}
      </div>

      {/* Number of Recommendations (defaults to 2 to optimize generation cost) */}
      {onRecommendationCountChange && (
        <div>
          <div className="flex items-center justify-between">
            <label className="block text-sm font-semibold text-foreground">Number of Recommendations</label>
            <span className="text-[11px] text-muted">2 styles recommended for faster generation</span>
          </div>
          <div className="mt-3 grid grid-cols-3 gap-3 max-w-md">
            {[2, 3, 4].map((num) => {
              const active = recommendationCount === num;
              return (
                <button
                  key={num}
                  type="button"
                  onClick={() => onRecommendationCountChange(num)}
                  className={`rounded-2xl border px-4 py-3 text-xs font-bold transition-all ${
                    active
                      ? 'border-[#A78BFA] bg-gradient-to-r from-[#A78BFA]/20 to-[#6366F1]/20 text-foreground'
                      : 'border-border bg-elevated/60 text-muted hover:text-foreground'
                  }`}
                >
                  {num} Styles
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Preservation Toggles */}
      <div className="border-t border-border pt-5">
        <h4 className="text-sm font-semibold text-foreground">Identity & Feasibility Controls</h4>
        <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
          {(
            [
              ['keep_facial_hair', 'Keep facial hair unchanged'],
              ['keep_hairline', 'Keep existing hairline'],
              ['avoid_extreme', 'Avoid extreme hairstyles'],
              ['prefer_low_maintenance', 'Prefer low-maintenance haircuts'],
              ['only_immediately_achievable', 'Only immediately achievable cuts'],
              ['allow_hair_growth', 'Allow styles needing additional growth'],
            ] as const
          ).map(([key, label]) => (
            <label
              key={key}
              className="flex cursor-pointer items-center gap-2.5 rounded-2xl border border-border bg-elevated/50 px-4 py-3 text-xs font-medium text-foreground"
            >
              <input
                type="checkbox"
                checked={Boolean(value[key])}
                onChange={(e) => setField(key, e.target.checked)}
                className="h-4 w-4 rounded border-border accent-[#A78BFA]"
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
        <button
          type="button"
          disabled={submitting}
          onClick={() => onSubmit(value)}
          className="accent-button inline-flex items-center gap-2 rounded-2xl px-7 py-3.5 text-sm"
        >
          <Sparkles className="h-4 w-4" />
          {submitting ? 'Launching AI Studio...' : submitLabel}
        </button>
      </div>
    </div>
  );
}
