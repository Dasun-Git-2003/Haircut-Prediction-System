export type FaceShape = 'Oval' | 'Round' | 'Square' | 'Heart' | 'Diamond' | 'Oblong';

export type JobState =
  | 'PENDING'
  | 'ANALYZING'
  | 'RECOMMENDING'
  | 'GENERATING'
  | 'VALIDATING'
  | 'PARTIALLY_COMPLETED'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export interface UserPreferences {
  hairstyle_category: string;
  preferred_length: string;
  preferred_style: string;
  maintenance_level: string;
  hair_texture: string;
  hair_colour: string;
  custom_colour?: string | null;
  keep_facial_hair: boolean;
  avoid_extreme: boolean;
  prefer_low_maintenance: boolean;
  keep_hairline: boolean;
  only_immediately_achievable: boolean;
  allow_hair_growth: boolean;
  consent_for_identity_check?: boolean;
}

export interface User {
  id: string;
  name: string;
  email: string;
  profile_image?: string | null;
  preferences: UserPreferences;
  created_at: string;
  updated_at: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface UploadResponse {
  session_id: string;
  image_id: string;
  image_url: string;
  width: number;
  height: number;
  face_detected: boolean;
  quality_warnings: string[];
  analysis_status: JobState;
  generation_status: JobState;
}

export interface LandmarkPoint {
  x: number;
  y: number;
}

export interface OverlayLandmarks {
  face_oval?: LandmarkPoint[];
  key_points?: Record<string, LandmarkPoint>;
  measurement_axes?: Array<{ label: string; from: string; to: string }>;
}

export interface HairAnalysis {
  hair_type: string;
  hair_length: string;
  hair_colour: string;
  hair_volume: string;
  current_style: string;
  visible_hairline?: string;
  existing_fringe?: boolean;
  side_length_estimate?: string;
  top_length_estimate?: string;
  analysis_uncertain?: boolean;
  notes?: string;
  source?: string;
  user_corrected?: boolean;
}

export interface AnalysisResponse {
  session_id: string;
  original_image_id: string;
  original_image_url: string;
  face_shape: FaceShape | null;
  face_shape_details: {
    face_shape?: FaceShape;
    alternative_shapes?: FaceShape[];
    uncertain?: boolean;
    classification_method?: string;
    reasoning?: string;
    disclaimer?: string;
    user_corrected?: boolean;
  };
  facial_measurements: Record<string, number>;
  head_orientation?: {
    yaw_deg: number;
    pitch_deg: number;
    roll_deg: number;
    extreme_rotation: boolean;
    warning?: string | null;
  } | null;
  overlay_landmarks: OverlayLandmarks;
  hair_analysis: HairAnalysis;
  user_preferences: UserPreferences;
  analysis_status: JobState;
  generation_status: JobState;
  warnings: string[];
  created_at: string;
  updated_at: string;
}

export interface RecommendationItem {
  id: string;
  session_id: string;
  hairstyle_id: string;
  hairstyle_name: string;
  category?: string | null;
  suitability_reason: string;
  hair_length: string;
  hair_texture: string;
  fade_type?: string | null;
  maintenance_level: string;
  styling_instructions: string;
  barber_instructions: string;
  required_hair_growth?: string | null;
  generation_prompt: string;
  reference_image_url?: string | null;
  created_at: string;
}

export interface GeneratedImageItem {
  id: string;
  session_id: string;
  recommendation_id: string;
  hairstyle_id?: string | null;
  hairstyle_name: string;
  image_asset_id?: string | null;
  image_url?: string | null;
  provider: string;
  model_name: string;
  generation_status: JobState;
  generation_duration?: number | null;
  quality_validation: {
    is_valid?: boolean;
    passed_checks?: string[];
    warnings?: string[];
    failure_reasons?: string[];
    needs_review?: boolean;
    recommend_regeneration?: boolean;
    metrics?: Record<string, number>;
    identity_disclaimer?: string;
  };
  is_mock: boolean;
  is_saved: boolean;
  favorite_id?: string | null;
  error_message?: string | null;
  created_at: string;
}

export interface GenerationStatusResponse {
  session_id: string;
  generation_status: JobState;
  current_stage: string;
  total_jobs: number;
  completed_count: number;
  failed_count: number;
  pending_count: number;
  min_required_images: number;
  ai_mode: string;
  jobs: Array<{
    job_id: string;
    recommendation_id: string;
    hairstyle_name?: string | null;
    status: JobState;
    retry_count: number;
    error_message?: string | null;
    started_at?: string | null;
    completed_at?: string | null;
  }>;
  generated_images: GeneratedImageItem[];
}

export interface SessionResultCard {
  recommendation_id: string;
  hairstyle_id?: string | null;
  hairstyle_name: string;
  category?: string | null;
  suitability_reason: string;
  hair_length: string;
  hair_texture: string;
  fade_type?: string | null;
  maintenance_level: string;
  styling_instructions: string;
  barber_instructions: string;
  required_hair_growth?: string | null;
  generation_prompt: string;
  generated_image: GeneratedImageItem | null;
}

export interface SessionResultsResponse {
  session_id: string;
  ai_mode: string;
  original_image_id: string;
  original_image_url: string;
  face_shape: FaceShape | null;
  face_shape_details: AnalysisResponse['face_shape_details'];
  facial_measurements: Record<string, number>;
  overlay_landmarks: OverlayLandmarks;
  hair_analysis: HairAnalysis;
  user_preferences: UserPreferences;
  analysis_status: JobState;
  generation_status: JobState;
  current_stage: string;
  completed_count: number;
  results: SessionResultCard[];
  created_at: string;
  updated_at: string;
}

export interface HairstyleKBItem {
  id: string;
  name: string;
  category: string;
  style_group: string;
  suitable_face_shapes: FaceShape[];
  suitable_hair_types: string[];
  hair_length: string;
  minimum_required_length: string;
  maintenance: string;
  fade_type: string;
  description: string;
  styling_instructions: string;
  barber_instructions: string;
  generation_prompt: string;
  reference_image_url: string | null;
}

export interface HistorySessionSummary {
  session_id: string;
  original_image_url: string;
  generated_thumbnails: Array<{
    id: string;
    hairstyle_name: string;
    image_url: string;
    is_mock: boolean;
  }>;
  generated_count: number;
  face_shape: FaceShape | null;
  hair_type?: string | null;
  analysis_status: JobState;
  generation_status: JobState;
  is_custom_session: boolean;
  created_at: string;
  updated_at: string;
}

export interface HistoryResponse {
  stats: {
    total_sessions: number;
    total_generated_hairstyles: number;
    total_saved_hairstyles: number;
  };
  sessions: HistorySessionSummary[];
}

export interface FavoriteItem {
  id: string;
  user_id: string;
  generated_image_id: string;
  session_id?: string | null;
  hairstyle_name?: string | null;
  image_url?: string | null;
  original_image_url?: string | null;
  is_mock: boolean;
  created_at: string;
}
