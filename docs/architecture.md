# StyleMorph AI — System Architecture

## 1. High-Level Architecture

StyleMorph AI separates the web client, API orchestration layer, computer vision pipeline, generative AI providers, persistent database, private media storage, and background job workers into modular components:

```mermaid
flowchart LR
    UI["React + TypeScript SPA<br/>(TanStack Query, Tailwind)"] --> API["FastAPI REST API<br/>(JWT + Argon2, Rate Limit)"]
    API --> CV["CV Pipeline<br/>(OpenCV + MediaPipe 478 Landmarks)"]
    API --> REC["Hybrid Recommender<br/>(55-Style JSON KB + Gemini)"]
    API --> QUEUE["Job Manager<br/>(Redis Queue / Async Runner)"]
    QUEUE --> WORKER["Generation Worker"]
    WORKER --> GEN["Gemini Image Editing<br/>(Original Portrait Reference)"]
    WORKER --> VAL["Quality Validator<br/>(Face Count, Geometry, BG Check)"]
    API --> DB[("MongoDB Atlas")]
    WORKER --> DB
    API --> STORE["Private Storage<br/>(Cloudinary Auth / Local Signed)"]
    WORKER --> STORE
```

## 2. Backend Module Layout (`backend/app/`)

| Module | Responsibility |
|---|---|
| `config.py` | Pydantic `BaseSettings` with startup validation, env-driven Gemini model IDs, zero hardcoded secrets. |
| `database/mongo_store.py` | PyMongo connection manager, index creation across all 6 core collections + `image_assets` & `revoked_tokens`, plus an in-memory adapter for isolated automated testing. |
| `services/image_preprocessing.py` | Magic-byte validation, decompression-bomb protection, EXIF orientation normalization, metadata stripping, Laplacian blur detection, lighting analysis, and dual reference/CV image generation. |
| `services/face_detection.py` | Enforces the single-face portrait rule using MediaPipe Face Landmarker with OpenCV Haar cascade fallback. |
| `services/facial_landmarks.py` | Extracts 478 MediaPipe landmarks, computes resolution-invariant ratios, jaw angle, symmetry score, 3D head pose (`yaw`/`pitch`/`roll`), and normalized overlay points for frontend visualization. |
| `services/face_classifier.py` | Configurable geometry rule classifier across 6 face shapes (`Oval`, `Round`, `Square`, `Heart`, `Diamond`, `Oblong`) with transparent uncertainty flagging and optional trained ML model (`joblib`) hook. |
| `services/hair_analysis.py` | Gemini multimodal hair characteristic analyzer (no medical diagnoses) with editable structured output. |
| `services/recommendation_engine.py` | Deterministic multi-factor filtering over `data/hairstyles.json` (55 distinct styles) + Gemini multimodal reasoning with Pydantic schema validation, unknown-ID/duplicate rejection, and deterministic fallback. |
| `services/gemini_service.py` | Google GenAI SDK wrapper with configurable `GEMINI_TEXT_MODEL` & `GEMINI_IMAGE_MODEL`, strict binary image extraction, timeouts, rate-limit detection, and exponential backoff retries. |
| `services/image_generator.py` | Provider interface (`ImageGenerationProvider`), `GeminiImageProvider`, `MockImageProvider`, and concurrency-bounded parallel batch executor that always feeds the original photograph independently per style. |
| `services/hair_segmentation.py` | Optional CPU/BiSeNet hair & protected-face mask module gated by `ENABLE_HAIR_SEGMENTATION`. |
| `services/quality_validator.py` | Validates decoded image, resolution, face count, landmark drift, background histogram similarity, visible hair-region delta, and optional consent-based ephemeral cosine similarity. |
| `services/storage_service.py` | Private storage via Cloudinary authenticated assets or local private directories served solely via JWT ownership or short-lived HMAC-SHA256 signed URLs. |
| `workers/job_runner.py` & `redis_worker.py` | Persistent generation job state machine (`PENDING` → `GENERATING` → `VALIDATING` → `COMPLETED`/`PARTIALLY_COMPLETED`/`FAILED`/`CANCELLED`) with duplicate prevention, cancellation, independent retry, and worker restart recovery. |
| `middleware/security.py` | Security response headers and sliding-window per-IP rate limiting for auth and generation routes. |

## 3. Frontend Module Layout (`frontend/src/`)

- **`context/`**: `AuthContext` (JWT + automatic refresh token rotation via Axios interceptor), `ThemeContext` (dark `#09090B` default + light mode toggle).
- **`services/api.ts`**: Centralized Axios client, signed URL resolver, and typed endpoint modules (`authApi`, `studioApi`, `hairstylesApi`, `historyApi`).
- **`components/`**: Modular `upload/PhotoUploadDropzone`, `analysis/LandmarkOverlayCanvas`, `hairstyles/PreferencesForm`, `comparison/BeforeAfterSlider`, `layout/Navbar` & `AppLayout`, `common/CommonUI`.
- **`pages/`**: `LandingPage`, `AuthPages`, `DashboardPage`, `StudioWizardPage`, `ResultsPage`, `CustomTryOnPage`, `ExploreHairstylesPage`, `HistoryPage`.
