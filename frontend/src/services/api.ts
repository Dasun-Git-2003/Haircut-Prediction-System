import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import type {
  AnalysisResponse,
  AuthResponse,
  FavoriteItem,
  GenerationStatusResponse,
  HairstyleKBItem,
  HistoryResponse,
  RecommendationItem,
  SessionResultsResponse,
  UploadResponse,
  User,
  UserPreferences,
} from '@/types';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
const ACCESS_KEY = 'stylemorph_access_token';
const REFRESH_KEY = 'stylemorph_refresh_token';

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  setTokens: (access: string, refresh: string) => {
    localStorage.setItem(ACCESS_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear: () => {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export function resolveApiImageUrl(url?: string | null): string {
  if (!url) return '';
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:') || url.startsWith('blob:')) {
    return url;
  }
  if (url.startsWith('/api/')) {
    const baseOrigin = API_BASE_URL.endsWith('/api') ? API_BASE_URL.slice(0, -4) : API_BASE_URL;
    return `${baseOrigin}${url}`;
  }
  return url;
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStorage.getAccess();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    if (error.response?.status === 401 && original && !original._retry && !original.url?.includes('/auth/')) {
      original._retry = true;
      const refresh = tokenStorage.getRefresh();
      if (refresh) {
        if (!refreshPromise) {
          refreshPromise = axios
            .post<AuthResponse>(`${API_BASE_URL}/auth/refresh`, { refresh_token: refresh })
            .then((res) => {
              tokenStorage.setTokens(res.data.access_token, res.data.refresh_token);
              return res.data.access_token;
            })
            .catch(() => {
              tokenStorage.clear();
              return null;
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const newAccess = await refreshPromise;
        if (newAccess) {
          original.headers.Authorization = `Bearer ${newAccess}`;
          return api(original);
        }
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: unknown })?.detail;
    if (typeof detail === 'string') return detail;
    if (detail && typeof detail === 'object') {
      const obj = detail as { message?: string; guidance?: string };
      if (obj.message && obj.guidance) return `${obj.message} ${obj.guidance}`;
      if (obj.message) return obj.message;
    }
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

// ---- Auth API ----
export const authApi = {
  register: (data: { name: string; email: string; password: string }) =>
    api.post<AuthResponse>('/auth/register', data).then((r) => r.data),
  login: (data: { email: string; password: string }) =>
    api.post<AuthResponse>('/auth/login', data).then((r) => r.data),
  logout: () =>
    api.post('/auth/logout', { refresh_token: tokenStorage.getRefresh() }).then((r) => r.data),
  me: () => api.get<User>('/auth/me').then((r) => r.data),
  updateProfile: (data: { name?: string; preferences?: UserPreferences }) =>
    api.patch<User>('/auth/me', data).then((r) => r.data),
  deleteAccount: () => api.delete('/auth/account').then((r) => r.data),
};

// ---- Upload & Analysis API ----
export const studioApi = {
  uploadImage: (file: File, consentConfirmed: boolean) => {
    const form = new FormData();
    form.append('file', file);
    form.append('consent_confirmed', String(consentConfirmed));
    return api.post<UploadResponse>('/images/upload', form).then((r) => r.data);
  },
  runAnalysis: (sessionId: string) =>
    api.post<AnalysisResponse>(`/analysis/${sessionId}`).then((r) => r.data),
  getAnalysis: (sessionId: string) =>
    api.get<AnalysisResponse>(`/analysis/${sessionId}`).then((r) => r.data),
  patchAnalysis: (
    sessionId: string,
    payload: {
      face_shape?: string;
      hair_analysis?: Record<string, unknown>;
      user_preferences?: UserPreferences;
    }
  ) => api.patch<AnalysisResponse>(`/analysis/${sessionId}`, payload).then((r) => r.data),
  createRecommendations: (
    sessionId: string,
    payload: { count?: number; user_preferences?: UserPreferences; exclude_hairstyle_ids?: string[] } = {}
  ) =>
    api
      .post<{ session_id: string; source: string; recommendations: RecommendationItem[] }>(
        `/recommendations/${sessionId}`,
        payload
      )
      .then((r) => r.data),
  startGeneration: (
    sessionId: string,
    payload: { recommendation_ids?: string[]; hairstyle_ids?: string[] } = {}
  ) =>
    api
      .post<{ session_id: string; status: string; job_ids: string[]; message: string }>(
        `/generation/${sessionId}`,
        payload
      )
      .then((r) => r.data),
  getGenerationStatus: (sessionId: string) =>
    api.get<GenerationStatusResponse>(`/generation/${sessionId}/status`).then((r) => r.data),
  retryGeneration: (sessionId: string, recommendationIds?: string[]) =>
    api
      .post<{ session_id: string; status: string; job_ids: string[]; message: string }>(
        `/generation/${sessionId}/retry`,
        { recommendation_ids: recommendationIds }
      )
      .then((r) => r.data),
  generateMore: (
    sessionId: string,
    payload: { count?: number; hairstyle_id?: string; user_preferences?: UserPreferences } = {}
  ) =>
    api
      .post<{ session_id: string; status: string; job_ids: string[]; message: string }>(
        `/generation/${sessionId}/more`,
        payload
      )
      .then((r) => r.data),
  startCustomTryOn: (form: FormData) =>
    api
      .post<{ session_id: string; status: string; job_ids: string[]; message: string }>(
        '/generation/custom',
        form
      )
      .then((r) => r.data),
  cancelJob: (jobId: string) => api.post(`/generation/jobs/${jobId}/cancel`).then((r) => r.data),
  getResults: (sessionId: string) =>
    api.get<SessionResultsResponse>(`/results/${sessionId}`).then((r) => r.data),
  downloadGeneratedImage: async (imageId: string, filename: string) => {
    const res = await api.get(`/results/images/${imageId}/download`, { responseType: 'blob' });
    const blobUrl = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = blobUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(blobUrl);
  },
  deleteGeneratedImage: (imageId: string) =>
    api.delete(`/results/images/${imageId}`).then((r) => r.data),
};

// ---- Hairstyles KB API ----
export const hairstylesApi = {
  list: (params?: Record<string, string | undefined>) =>
    api.get<{ total: number; items: HairstyleKBItem[] }>('/hairstyles', { params }).then((r) => r.data),
  search: (params?: Record<string, string | undefined>) =>
    api.get<{ total: number; items: HairstyleKBItem[] }>('/hairstyles/search', { params }).then((r) => r.data),
  getById: (id: string) => api.get<HairstyleKBItem>(`/hairstyles/${id}`).then((r) => r.data),
};

// ---- History & Favorites API ----
export const historyApi = {
  list: () => api.get<HistoryResponse>('/history').then((r) => r.data),
  getSession: (sessionId: string) =>
    api.get<SessionResultsResponse>(`/history/${sessionId}`).then((r) => r.data),
  deleteSession: (sessionId: string) => api.delete(`/history/${sessionId}`).then((r) => r.data),
  listFavorites: () => api.get<FavoriteItem[]>('/favorites').then((r) => r.data),
  addFavorite: (generatedImageId: string) =>
    api.post<FavoriteItem>('/favorites', { generated_image_id: generatedImageId }).then((r) => r.data),
  deleteFavorite: (favoriteId: string) => api.delete(`/favorites/${favoriteId}`).then((r) => r.data),
};
