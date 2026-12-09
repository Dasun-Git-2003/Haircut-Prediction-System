import React, { useState } from 'react';
import { Eye, EyeOff, Info, AlertTriangle } from 'lucide-react';
import type { AnalysisResponse, FaceShape } from '@/types';
import { resolveApiImageUrl } from '@/services/api';

const FACE_SHAPES: FaceShape[] = ['Oval', 'Round', 'Square', 'Heart', 'Diamond', 'Oblong'];
const HAIR_TYPES = ['Straight', 'Wavy', 'Curly', 'Coily'];
const HAIR_LENGTHS = ['Very Short', 'Short', 'Medium', 'Long'];
const HAIR_VOLUMES = ['Low', 'Medium', 'High'];

interface LandmarkOverlayPanelProps {
  analysis: AnalysisResponse;
  onSaveEdits: (patch: {
    face_shape: FaceShape;
    hair_analysis: {
      hair_type: string;
      hair_length: string;
      hair_colour: string;
      hair_volume: string;
      current_style: string;
    };
  }) => Promise<void>;
  saving?: boolean;
}

export function LandmarkOverlayPanel({ analysis, onSaveEdits, saving }: LandmarkOverlayPanelProps) {
  const [showOverlay, setShowOverlay] = useState(true);
  const [faceShape, setFaceShape] = useState<FaceShape>(analysis.face_shape || 'Oval');
  const [hairType, setHairType] = useState(analysis.hair_analysis?.hair_type || 'Wavy');
  const [hairLength, setHairLength] = useState(analysis.hair_analysis?.hair_length || 'Medium');
  const [hairColour, setHairColour] = useState(analysis.hair_analysis?.hair_colour || 'Black');
  const [hairVolume, setHairVolume] = useState(analysis.hair_analysis?.hair_volume || 'Medium');
  const [currentStyle, setCurrentStyle] = useState(analysis.hair_analysis?.current_style || 'Natural');

  const oval = analysis.overlay_landmarks?.face_oval || [];
  const kp = analysis.overlay_landmarks?.key_points || {};
  const axes = analysis.overlay_landmarks?.measurement_axes || [];

  const handleApply = async () => {
    await onSaveEdits({
      face_shape: faceShape,
      hair_analysis: {
        hair_type: hairType,
        hair_length: hairLength,
        hair_colour: hairColour,
        hair_volume: hairVolume,
        current_style: currentStyle,
      },
    });
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Portrait + Optional MediaPipe Landmark Overlay */}
      <div className="lg:col-span-5">
        <div className="rounded-2xl border border-border bg-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-semibold text-foreground">Facial Landmark Analysis</span>
            <button
              type="button"
              onClick={() => setShowOverlay((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 py-1 text-xs font-medium text-muted hover:text-foreground"
            >
              {showOverlay ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {showOverlay ? 'Hide Landmarks' : 'Show Landmarks'}
            </button>
          </div>

          <div className="relative overflow-hidden rounded-xl border border-border bg-surface">
            <img
              src={resolveApiImageUrl(analysis.original_image_url)}
              alt="Analyzed portrait"
              className="block w-full object-contain"
            />
            {showOverlay && (oval.length > 0 || Object.keys(kp).length > 0) && (
              <svg
                viewBox="0 0 100 100"
                preserveAspectRatio="none"
                className="pointer-events-none absolute inset-0 h-full w-full"
                aria-label="Detected facial landmarks overlay"
              >
                {oval.length > 2 && (
                  <polygon
                    points={oval.map((p) => `${(p.x * 100).toFixed(2)},${(p.y * 100).toFixed(2)}`).join(' ')}
                    fill="rgba(167, 139, 250, 0.08)"
                    stroke="#A78BFA"
                    strokeWidth="0.45"
                    strokeDasharray="1.2 0.8"
                  />
                )}
                {axes.map((axis) => {
                  const a = kp[axis.from];
                  const b = kp[axis.to];
                  if (!a || !b) return null;
                  return (
                    <line
                      key={axis.label}
                      x1={a.x * 100}
                      y1={a.y * 100}
                      x2={b.x * 100}
                      y2={b.y * 100}
                      stroke="#6366F1"
                      strokeWidth="0.4"
                      strokeOpacity="0.85"
                    />
                  );
                })}
                {Object.entries(kp).map(([name, pt]) => (
                  <circle
                    key={name}
                    cx={pt.x * 100}
                    cy={pt.y * 100}
                    r="0.85"
                    fill="#FAFAFA"
                    stroke="#A78BFA"
                    strokeWidth="0.35"
                  />
                ))}
              </svg>
            )}
          </div>

          {/* Key Ratios */}
          <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
            <div className="rounded-xl bg-surface p-2.5">
              <div className="text-muted">Length / Width</div>
              <div className="mt-0.5 font-semibold text-foreground">
                {analysis.facial_measurements?.face_length_to_width_ratio?.toFixed(2) ?? '—'}
              </div>
            </div>
            <div className="rounded-xl bg-surface p-2.5">
              <div className="text-muted">Jaw / Cheekbone</div>
              <div className="mt-0.5 font-semibold text-foreground">
                {analysis.facial_measurements?.jaw_to_cheekbone_ratio?.toFixed(2) ?? '—'}
              </div>
            </div>
            <div className="rounded-xl bg-surface p-2.5">
              <div className="text-muted">Forehead / Cheek</div>
              <div className="mt-0.5 font-semibold text-foreground">
                {analysis.facial_measurements?.forehead_to_cheekbone_ratio?.toFixed(2) ?? '—'}
              </div>
            </div>
            <div className="rounded-xl bg-surface p-2.5">
              <div className="text-muted">Jaw Angle</div>
              <div className="mt-0.5 font-semibold text-foreground">
                {analysis.facial_measurements?.jaw_angle ? `${Math.round(analysis.facial_measurements.jaw_angle)}°` : '—'}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Editable Face Shape & Hair Profile */}
      <div className="space-y-5 lg:col-span-7">
        {analysis.warnings?.length > 0 && (
          <div className="flex items-start gap-2.5 rounded-xl border border-warning/40 bg-warning/10 p-3.5 text-xs text-warning">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="space-y-1">
              {analysis.warnings.map((w, i) => (
                <p key={i}>{w}</p>
              ))}
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-border bg-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-foreground">Estimated Face Shape</h3>
              <p className="text-xs text-muted">
                {analysis.face_shape_details?.reasoning || 'Styling estimate based on normalized facial landmarks.'}
              </p>
            </div>
            {analysis.face_shape_details?.uncertain && (
              <span className="rounded-full bg-warning/15 px-2.5 py-1 text-xs font-medium text-warning">
                Borderline estimate — feel free to adjust
              </span>
            )}
          </div>

          <div className="mt-4 grid grid-cols-3 gap-2.5 sm:grid-cols-6">
            {FACE_SHAPES.map((shape) => (
              <button
                key={shape}
                type="button"
                onClick={() => setFaceShape(shape)}
                className={`rounded-xl border px-3 py-2.5 text-xs font-medium transition-all ${
                  faceShape === shape
                    ? 'border-[#A78BFA] bg-[#A78BFA]/15 text-foreground shadow-sm'
                    : 'border-border bg-surface text-muted hover:text-foreground'
                }`}
              >
                {shape}
              </button>
            ))}
          </div>

          <p className="mt-3 flex items-center gap-1.5 text-[11px] text-muted">
            <Info className="h-3.5 w-3.5 shrink-0 text-[#A78BFA]" />
            Face shape classification is a styling guideline, not an exact measurement. You can override it anytime.
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5">
          <h3 className="text-base font-semibold text-foreground">Detected Hair Characteristics</h3>
          <p className="text-xs text-muted">Review or fine-tune any detected attribute before styling recommendations.</p>

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-muted">Hair Type</label>
              <select
                value={hairType}
                onChange={(e) => setHairType(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              >
                {HAIR_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-muted">Current Hair Length</label>
              <select
                value={hairLength}
                onChange={(e) => setHairLength(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              >
                {HAIR_LENGTHS.map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-muted">Hair Volume</label>
              <select
                value={hairVolume}
                onChange={(e) => setHairVolume(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              >
                {HAIR_VOLUMES.map((v) => (
                  <option key={v} value={v}>{v}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-muted">Hair Colour</label>
              <input
                type="text"
                value={hairColour}
                onChange={(e) => setHairColour(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-muted">Current Style</label>
              <input
                type="text"
                value={currentStyle}
                onChange={(e) => setCurrentStyle(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
              />
            </div>
          </div>

          <div className="mt-5 flex justify-end">
            <button
              type="button"
              disabled={saving}
              onClick={handleApply}
              className="accent-button rounded-xl px-5 py-2.5 text-sm"
            >
              {saving ? 'Saving Profile...' : 'Confirm Analysis & Continue'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
