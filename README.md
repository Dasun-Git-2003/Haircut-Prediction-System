# StyleMorph AI

**Discover the haircut that suits you.**

StyleMorph AI is a full-stack AI-powered haircut recommendation and virtual hairstyle try-on web application. It analyzes a consenting user's uploaded portrait using Computer Vision (MediaPipe Face Landmarker + OpenCV), recommends personalized hairstyles using a hybrid knowledge-base + Gemini multimodal engine, and applies at least two distinct recommended haircuts directly onto the **original uploaded photograph** using Generative AI image editing.

---

## Key Features

- **Strict Identity-Preserving Virtual Try-On:** Every generation request uses the unchanged orientation-normalized **original uploaded photograph** as the reference image — never chaining generated image 1 into generated image 2 and never substituting generic model portraits in `gemini` mode.
- **Computer Vision Facial Analysis:** MediaPipe 478-point Face Landmarker computes resolution-invariant facial proportions, jaw angles, symmetry, and 3D head orientation (`yaw`, `pitch`, `roll`), with an interactive landmark overlay and manual override.
- **Multimodal Hair Characteristics Analysis:** Uses configurable Gemini multimodal models (`GEMINI_TEXT_MODEL`) to inspect visible hair type, length, volume, colour, hairline, and current style without making medical diagnoses.
- **55-Style Curated Knowledge Base & Hybrid Recommender:** Deterministic multi-factor ranking across 55 distinct hairstyles (`backend/data/hairstyles.json`) paired with Pydantic-validated Gemini multimodal reasoning and automatic deterministic fallback.
- **Interactive Before-and-After Comparison:** Draggable split slider with touch support, keyboard accessibility (`ArrowLeft`/`ArrowRight`/`Home`/`End`), zoom controls (100%–250%), and fullscreen mode.
- **Custom Prompt Try-On:** Describe any hairstyle via text prompt with optional hairstyle inspiration photo (strictly used for hair shape guidance, never copying another person's identity).
- **Asynchronous Generation & Reliability:** HTTP `202 Accepted` job pipeline with duplicate job prevention, configurable concurrency, exponential backoff retries, partial completion handling, independent retry of failed styles, and a production Redis worker (`app/workers/redis_worker.py`).
- **Privacy & Security by Design:** Argon2 password hashing, rotating JWT access/refresh tokens with logout revocation, ownership checks on every resource, security headers, API rate limiting, private image storage (Cloudinary authenticated or local private storage with short-lived HMAC-signed URLs), and one-click permanent deletion of photos, sessions, or accounts.

---

## System Architecture & AI Pipeline

```text
User uploads portrait
  → Content & integrity validation (magic bytes, EXIF normalization, metadata strip, blur & lighting checks)
  → Single-face detection (MediaPipe / OpenCV Haar)
  → Facial landmark extraction (478-point MediaPipe Face Landmarker + 3D head pose)
  → Normalized facial measurements & face shape styling estimate (Geometry / optional ML classifier)
  → Hair characteristics analysis (Gemini multimodal LLM)
  → Hybrid hairstyle recommendation engine (55-style JSON KB filtering + Gemini structured reasoning)
  → Independent parallel virtual try-on image editing requests (always referencing ORIGINAL portrait)
  → Post-generation quality validation (decode, single face, landmark delta, background similarity, optional cosine check)
  → Private storage (Cloudinary authenticated / local private signed delivery)
  → Interactive results, barber instructions & before/after slider
```

Detailed architectural diagrams and module responsibilities live in [`docs/architecture.md`](docs/architecture.md).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, React Router v6, TanStack Query, Axios, React Hook Form, Zod, Vitest |
| **Backend** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, PyMongo, Argon2 (`argon2-cffi`), JWT (`python-jose`) |
| **Computer Vision & ML** | MediaPipe Face Landmarker, OpenCV, NumPy, Pillow, Scikit-learn, Joblib (optional XGBoost / BiSeNet segmentation) |
| **Generative AI** | Google GenAI SDK (`google-genai`) with configurable `GEMINI_TEXT_MODEL` and `GEMINI_IMAGE_MODEL` |
| **Infrastructure** | MongoDB Atlas, Cloudinary Private Storage, Redis Queue Worker, Docker & Docker Compose, GitHub Actions CI, Vercel + Render |

---

## Quick Start (Local Development)

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Download the MediaPipe Face Landmarker task model (if not already present at `backend/ml/saved_models/face_landmarker.task`):

```bash
mkdir -p ml/saved_models
curl -L -o ml/saved_models/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
```

Start the FastAPI backend:

```bash
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/api/docs`

### 2. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Variables & Gemini API Configuration

See [`backend/.env.example`](backend/.env.example) and [`frontend/.env.example`](frontend/.env.example).

| Variable | Description |
|---|---|
| `AI_MODE` | `mock` (clearly labelled demo previews, zero API spend) or `gemini` (real Gemini multimodal + image editing). |
| `GEMINI_API_KEY` | Google AI Studio API key (kept strictly server-side; never exposed to frontend). |
| `GEMINI_TEXT_MODEL` | Multimodal analysis & recommendation model (verified default: `gemini-3.5-flash-lite`). |
| `GEMINI_IMAGE_MODEL` | Image editing model for virtual try-on (default: `gemini-3.1-flash-image`). |
| `MONGODB_URI` | MongoDB Atlas connection string. In `development`/`test`, falls back to an in-memory store if omitted. |
| `CLOUDINARY_*` | Optional Cloudinary credentials for private authenticated cloud storage; falls back to local private storage with HMAC-signed URLs. |
| `REDIS_URL` | Redis connection URL for the production worker queue (`python -m app.workers.redis_worker`). |
| `ENABLE_HAIR_SEGMENTATION` | `false` by default so CPU-only hosts run smoothly. |
| `ENABLE_IDENTITY_VALIDATION` | `false` by default; enables optional consent-based ephemeral face similarity checking. |

> **Important Gemini Billing Note:** Google AI Studio Free Tier keys allow multimodal text/vision requests (such as `gemini-3.5-flash-lite`), but set Free Tier quota `limit: 0` (`429 RESOURCE_EXHAUSTED`) on Gemini image-output models (`gemini-3.1-flash-image`, `gemini-2.5-flash-image`). Enable billing on your Google AI Studio project before switching `AI_MODE=gemini` for live virtual try-on image editing. In `gemini` mode, StyleMorph AI **never** silently substitutes fake images on quota errors — it reports the real error and allows retry.

---

## Running with Docker Compose

```bash
docker compose up --build
```

Services started:
- Frontend (Nginx): `http://localhost:3000`
- Backend API (FastAPI): `http://localhost:8000`
- Redis Worker (`stylemorph-worker`)
- MongoDB (`27017`) & Redis (`6379`)

---

## Automated Testing

### Backend (Unit + Integration Tests)

```bash
cd backend
pytest tests/test_stylemorph_backend.py -v
```

### Frontend (TypeScript, Build & Vitest Component Tests)

```bash
cd frontend
npm run build
npm test
```

See [`docs/testing_report.md`](docs/testing_report.md) for measured test outputs.

---

## Deployment Guide

- **Frontend (Vercel):** Set root directory to `frontend`, build command `npm run build`, output `dist`, and configure `VITE_API_BASE_URL=https://<your-render-backend>/api`.
- **Backend Web Service (Render):** Root directory `backend`, Dockerfile deploy or `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, with `APP_ENV=production`, strong `JWT_SECRET` (≥32 chars), `MONGODB_URI`, `CLOUDINARY_*`, `REDIS_URL`, `GEMINI_API_KEY`, and `FRONTEND_URL`.
- **Background Worker (Render Background Worker):** Same `backend` image with start command `python -m app.workers.redis_worker` (includes automatic restart recovery for interrupted jobs).
- **Hosting Limitations:** Standard CPU instances (Render Starter/Standard) cannot run heavy GPU-based BiSeNet segmentation in real time; keep `ENABLE_HAIR_SEGMENTATION=false` unless deploying to a GPU worker. Long-running image generation requests are decoupled via HTTP `202` + Redis worker polling to avoid reverse-proxy request timeouts.

---

## Documentation Index

- [`docs/architecture.md`](docs/architecture.md) — System architecture & module breakdown
- [`docs/api.md`](docs/api.md) — Complete REST API specification
- [`docs/database_schema.md`](docs/database_schema.md) — MongoDB collections & indexes
- [`docs/virtual_tryon.md`](docs/virtual_tryon.md) — Identity-preserving virtual try-on engine & prompt design
- [`docs/ai_evaluation.md`](docs/ai_evaluation.md) — Custom ML training & AI evaluation methodology
- [`docs/testing_report.md`](docs/testing_report.md) — Automated testing results & live API verification log

---

## Privacy, Known Limitations & Future Improvements

- **Privacy:** Facial portraits are never stored in publicly browsable folders. All image access requires JWT ownership or short-lived HMAC-signed URLs. No biometric face embeddings are persisted in MongoDB.
- **Known Limitations:** Generative AI image editing cannot guarantee 100% pixel-perfect identity preservation on extreme angles, hats, or low-light photographs. Face shape classification from a single 2D photo is an approximate styling guideline.
- **Future Improvements:** Multi-angle 3D head preview, optional GPU BiSeNet mask-guided inpainting providers, and salon booking/barber card export.
