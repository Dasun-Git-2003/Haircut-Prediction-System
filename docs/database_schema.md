# StyleMorph AI — MongoDB Database Schema

Large image binaries are **never** stored in MongoDB. MongoDB stores structured metadata and references to private storage assets (`image_assets`).

## Collections & Indexes

### 1. `users`
- `_id` (string, `usr_<hex>`)
- `name` (string)
- `email` (string, **unique index**)
- `password_hash` (string, Argon2id)
- `profile_image` (string | null)
- `preferences` (embedded `UserPreferencesSchema` document)
- `created_at`, `updated_at` (UTC `datetime`)

### 2. `analysis_sessions`
- `_id` (string, `sess_<hex>`)
- `user_id` (string, **compound index** `(user_id ASC, created_at DESC)`)
- `original_image_asset_id` (string, FK → `image_assets._id`)
- `face_shape` (string | null)
- `face_shape_details` (object: `alternative_shapes`, `uncertain`, `classification_method`, `reasoning`, `user_corrected`)
- `facial_measurements` (object: normalized MediaPipe ratios & angles)
- `head_orientation` (object: `yaw_deg`, `pitch_deg`, `roll_deg`, `extreme_rotation`)
- `overlay_landmarks` (object: normalized `face_oval`, `key_points`, `measurement_axes`)
- `hair_analysis` (object: `hair_type`, `hair_length`, `hair_colour`, `hair_volume`, `current_style`, etc.)
- `user_preferences` (object)
- `analysis_status`, `generation_status` (enum strings)
- `current_stage` (string)
- `created_at`, `updated_at` (UTC `datetime`)

### 3. `recommendations`
- `_id` (string, `rec_<hex>`)
- `session_id` (string, **compound index** `(session_id ASC, created_at ASC)`)
- `hairstyle_id` (string, KB ID e.g. `HS001` or `CUSTOM`)
- `hairstyle_name` (string)
- `suitability_reason` (string)
- `hair_length`, `hair_texture`, `fade_type`, `maintenance_level` (strings)
- `barber_instructions`, `styling_instructions` (strings)
- `required_hair_growth` (string | null)
- `generation_prompt` (string)
- `created_at` (UTC `datetime`)

### 4. `generated_images`
- `_id` (string, `gen_<hex>`)
- `session_id` (string, **compound index** `(session_id ASC, created_at DESC)`)
- `recommendation_id` (string, **index**)
- `image_asset_id` (string | null, FK → `image_assets._id`)
- `provider`, `model_name` (strings)
- `generation_status` (enum string)
- `generation_duration` (float seconds)
- `quality_validation` (object: checks, warnings, metrics — zero persisted biometric embeddings)
- `is_mock` (boolean)
- `error_message` (string | null)
- `created_at` (UTC `datetime`)

### 5. `generation_jobs`
- `_id` (string, `job_<hex>`)
- `user_id` (string, **compound index** `(user_id ASC, created_at DESC)`)
- `session_id` (string, **compound index** `(session_id ASC, status ASC)`)
- `recommendation_id` (string)
- `status` (`PENDING`, `GENERATING`, `VALIDATING`, `COMPLETED`, `FAILED`, `CANCELLED`)
- `retry_count` (int)
- `provider_request_id` (string | null)
- `created_at`, `started_at`, `completed_at` (UTC `datetime` | null)

### 6. `saved_hairstyles`
- `_id` (string, `fav_<hex>`)
- `user_id`, `generated_image_id` (**unique compound index** `(user_id ASC, generated_image_id ASC)`)
- `created_at` (UTC `datetime`)

### 7. Supporting Security Collections
- `image_assets`: Private storage pointers (`storage_backend`, `local_path`, `cloudinary_public_id`, `user_id`, `session_id`, `mime_type`).
- `revoked_tokens`: Revoked JWT `jti` records (unique index on `jti`) supporting logout and refresh token rotation.
