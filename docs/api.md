# StyleMorph AI — REST API Reference

Base URL: `http://localhost:8000/api`  
Interactive Swagger/OpenAPI documentation: `http://localhost:8000/api/docs`

All protected routes require `Authorization: Bearer <access_token>` and enforce strict resource ownership (`user_id` verification).

---

## Authentication (`/api/auth`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `POST` | `/api/auth/register` | Register new user with Argon2 password hash, return access + refresh JWTs. | `201` |
| `POST` | `/api/auth/login` | Authenticate user and issue JWT pair. | `200` |
| `POST` | `/api/auth/refresh` | Rotate refresh token (revokes previous JTI) and issue new JWT pair. | `200` |
| `POST` | `/api/auth/logout` | Revoke active access & refresh JTIs. | `200` |
| `GET` | `/api/auth/me` | Return authenticated user profile and default preferences. | `200` |
| `PATCH` | `/api/auth/me` | Update user name and default hairstyle preferences. | `200` |
| `DELETE` | `/api/auth/account` | Permanently delete account, sessions, favorites, and all private photos. | `200` |

## Image Processing (`/api/images`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `POST` | `/api/images/upload` | Multipart upload (`file`, `consent_confirmed=true`). Validates magic bytes, EXIF, blur, lighting, and single face; creates an `analysis_session`. | `201` |
| `GET` | `/api/images/{image_id}` | Stream private image ONLY for authenticated owner or valid unexpired HMAC-signed URL (`uid`, `exp`, `sig`). | `200` / `403` |
| `DELETE` | `/api/images/{image_id}` | Permanently delete owned private image asset. | `200` |

## Facial Analysis (`/api/analysis`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `POST` | `/api/analysis/{session_id}` | Run MediaPipe 478-landmark extraction, normalized geometry ratios, face shape estimate, and Gemini hair characteristics analysis. | `200` |
| `GET` | `/api/analysis/{session_id}` | Retrieve analysis results and landmark overlay coordinates. | `200` |
| `PATCH` | `/api/analysis/{session_id}` | Manually override estimated face shape, hair characteristics, or user preferences. | `200` |

## Recommendations (`/api/recommendations`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `POST` | `/api/recommendations/{session_id}` | Generate ≥2 distinct personalized recommendations combining 55-style KB filtering and Gemini multimodal reasoning (with deterministic fallback). | `200` |
| `GET` | `/api/recommendations/{session_id}` | List persisted recommendations for a session. | `200` |

## Virtual Try-On Generation (`/api/generation`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `POST` | `/api/generation/{session_id}` | Queue independent parallel virtual try-on jobs (always referencing the original portrait). Returns `session_id` + `job_ids`. | `202` |
| `GET` | `/api/generation/{session_id}/status` | Poll real backend job states (`PENDING`, `GENERATING`, `VALIDATING`, `PARTIALLY_COMPLETED`, `COMPLETED`, `FAILED`, `CANCELLED`). | `200` |
| `POST` | `/api/generation/{session_id}/retry` | Retry only failed (or specifically chosen) styles without regenerating completed looks. | `202` |
| `POST` | `/api/generation/{session_id}/more` | Recommend and generate additional distinct hairstyles for the session. | `202` |
| `POST` | `/api/generation/custom` | Multipart form (`prompt`, optional `original_photo` or `session_id`, optional hairstyle `reference_photo`, length/colour/fade/texture). | `202` |
| `POST` | `/api/generation/jobs/{job_id}/cancel` | Cancel an active pending/running generation job. | `200` |

## Results (`/api/results`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `GET` | `/api/results/{session_id}` | Fetch complete session summary, original portrait signed URL, recommendations, generated try-on images, and quality reports. | `200` |
| `GET` | `/api/results/images/{image_id}/download` | Download generated try-on photograph as an attachment. | `200` |
| `DELETE` | `/api/results/images/{image_id}` | Permanently delete a single generated try-on photograph. | `200` |

## Hairstyle Knowledge Base (`/api/hairstyles`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `GET` | `/api/hairstyles` | List hairstyles with optional filters (`face_shape`, `hair_type`, `hair_length`, `category`, `style_group`, `maintenance`, `fade_type`). | `200` |
| `GET` | `/api/hairstyles/search` | Full-text + facet search across the 55-style catalog. | `200` |
| `GET` | `/api/hairstyles/{hairstyle_id}` | Retrieve full metadata and barber instructions for a single hairstyle ID. | `200` |

## History & Favorites (`/api/history`, `/api/favorites`)

| Method | Endpoint | Description | Status |
|---|---|---|---|
| `GET` | `/api/history` | List user's sessions with thumbnails plus real aggregated dashboard stats. | `200` |
| `GET` | `/api/history/{session_id}` | Reopen a full historical session. | `200` |
| `DELETE` | `/api/history/{session_id}` | Permanently delete session, recommendations, jobs, generated images, and private files. | `200` |
| `POST` | `/api/favorites` | Bookmark a generated try-on image. | `201` |
| `GET` | `/api/favorites` | List user's saved hairstyles. | `200` |
| `DELETE` | `/api/favorites/{favorite_id}` | Remove a saved hairstyle. | `200` |

## System (`/api/health`, `/api/ready`)

- `GET /api/health` — Liveness probe + active `ai_mode` and configured Gemini model names.
- `GET /api/ready` — Readiness probe verifying MongoDB connectivity and storage backend.
