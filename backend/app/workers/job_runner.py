"""Asynchronous virtual try-on generation job manager (Redis queue + dev async runner)."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, List, Optional

from app.config import Settings, settings
from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import JobState
from app.services.image_generator import ImageGeneratorService, TryOnGenerationRequest
from app.services.quality_validator import QualityValidatorService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

REDIS_QUEUE_KEY = "stylemorph:generation_queue"


class GenerationJobManager:
    """
    Coordinates virtual try-on generation jobs with:
    - Duplicate job prevention
    - Concurrency limits via asyncio.Semaphore
    - Cancellation support
    - Quality validation after generation
    - Partial completion tracking (session is COMPLETED only when >= MIN_GENERATED_IMAGES succeed)
    - Independent retry of failed jobs without regenerating successful images
    - Optional Redis persistent queue dispatch for production workers
    """

    def __init__(
        self,
        storage: Optional[StorageService] = None,
        generator: Optional[ImageGeneratorService] = None,
        validator: Optional[QualityValidatorService] = None,
        app_settings: Optional[Settings] = None,
    ):
        self.settings = app_settings or settings
        self.storage = storage or StorageService(self.settings)
        self.generator = generator or ImageGeneratorService(app_settings=self.settings)
        self.validator = validator or QualityValidatorService()
        self._cancel_events: Dict[str, asyncio.Event] = {}
        self._background_tasks: Dict[str, asyncio.Task] = {}
        self._redis_client = None

    def _get_redis(self):
        if not self.settings.REDIS_URL:
            return None
        if self._redis_client is not None:
            return self._redis_client
        try:
            import redis
            client = redis.Redis.from_url(self.settings.REDIS_URL, decode_responses=True)
            client.ping()
            self._redis_client = client
            return client
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to local async job runner.", exc)
            return None

    def enqueue_session_jobs(
        self,
        user_id: str,
        session_id: str,
        recommendation_docs: List[Dict[str, Any]],
        reference_asset_id: Optional[str] = None,
    ) -> List[str]:
        """
        Create persistent generation_jobs records (with duplicate active job prevention)
        and schedule execution on Redis (if configured) or local async runner.
        """
        jobs_col = db_manager.collection("generation_jobs")
        sessions_col = db_manager.collection("analysis_sessions")

        job_ids: List[str] = []
        new_jobs_to_run: List[Dict[str, Any]] = []

        for rec in recommendation_docs:
            rec_id = rec["_id"]
            # Duplicate job prevention: skip creating another job if one is already active
            existing_active = jobs_col.find_one(
                {
                    "session_id": session_id,
                    "recommendation_id": rec_id,
                    "status": {"$in": [JobState.PENDING.value, JobState.GENERATING.value, JobState.VALIDATING.value]},
                }
            )
            if existing_active:
                job_ids.append(existing_active["_id"])
                continue

            prior_count = jobs_col.count_documents({"session_id": session_id, "recommendation_id": rec_id})
            job_id = f"job_{uuid.uuid4().hex[:16]}"
            job_doc = {
                "_id": job_id,
                "user_id": user_id,
                "session_id": session_id,
                "recommendation_id": rec_id,
                "hairstyle_name": rec.get("hairstyle_name", "Custom Style"),
                "reference_asset_id": reference_asset_id,
                "status": JobState.PENDING.value,
                "retry_count": prior_count,
                "provider_request_id": None,
                "error_message": None,
                "created_at": utcnow(),
                "started_at": None,
                "completed_at": None,
            }
            jobs_col.insert_one(job_doc)
            job_ids.append(job_id)
            new_jobs_to_run.append(job_doc)

        if new_jobs_to_run:
            sessions_col.update_one(
                {"_id": session_id},
                {
                    "$set": {
                        "generation_status": JobState.GENERATING.value,
                        "current_stage": "Generating virtual try-on previews",
                        "updated_at": utcnow(),
                    }
                },
            )

            redis_client = self._get_redis()
            if redis_client is not None and self.settings.APP_ENV == "production":
                for jd in new_jobs_to_run:
                    redis_client.lpush(
                        REDIS_QUEUE_KEY,
                        json.dumps({"job_id": jd["_id"], "session_id": session_id, "user_id": user_id}),
                    )
            else:
                self._schedule_local_batch(session_id, [j["_id"] for j in new_jobs_to_run])

        return job_ids

    def _schedule_local_batch(self, session_id: str, job_ids: List[str]) -> None:
        async def _runner():
            sem = asyncio.Semaphore(self.settings.MAX_GENERATION_CONCURRENCY)

            async def _bounded(jid: str):
                async with sem:
                    await self.process_single_job(jid)

            await asyncio.gather(*(_bounded(jid) for jid in job_ids), return_exceptions=True)
            self.recompute_session_status(session_id)

        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(_runner())
            self._background_tasks[f"{session_id}:{uuid.uuid4().hex[:6]}"] = task
        except RuntimeError:
            asyncio.run(_runner())

    def cancel_job(self, job_id: str, user_id: str) -> Dict[str, Any]:
        """Cancel a pending or running generation job owned by `user_id`."""
        jobs_col = db_manager.collection("generation_jobs")
        job = jobs_col.find_one({"_id": job_id, "user_id": user_id})
        if not job:
            raise LookupError("Generation job not found.")

        if job["status"] in (JobState.COMPLETED.value, JobState.FAILED.value, JobState.CANCELLED.value):
            return job

        ev = self._cancel_events.get(job_id)
        if ev:
            ev.set()

        jobs_col.update_one(
            {"_id": job_id},
            {
                "$set": {
                    "status": JobState.CANCELLED.value,
                    "error_message": "Cancelled by user.",
                    "completed_at": utcnow(),
                }
            },
        )
        self.recompute_session_status(job["session_id"])
        return jobs_col.find_one({"_id": job_id}) or job

    async def process_single_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Execute one independent virtual try-on job using the ORIGINAL uploaded image.
        Persists the resulting image asset, quality validation report, and updates job/session states.
        """
        jobs_col = db_manager.collection("generation_jobs")
        sessions_col = db_manager.collection("analysis_sessions")
        recs_col = db_manager.collection("recommendations")
        gen_col = db_manager.collection("generated_images")
        assets_col = db_manager.collection("image_assets")

        job = jobs_col.find_one({"_id": job_id})
        if not job or job.get("status") == JobState.CANCELLED.value:
            return job

        cancel_event = asyncio.Event()
        self._cancel_events[job_id] = cancel_event

        session_id = job["session_id"]
        rec_id = job["recommendation_id"]
        user_id = job["user_id"]

        try:
            session = sessions_col.find_one({"_id": session_id})
            rec = recs_col.find_one({"_id": rec_id})
            if not session or not rec:
                raise RuntimeError("Associated session or recommendation no longer exists.")

            orig_asset = assets_col.find_one({"_id": session["original_image_asset_id"]})
            if not orig_asset:
                raise RuntimeError("Original reference image asset not found.")

            # CRITICAL: Always load the ORIGINAL uploaded photograph as reference
            original_bytes, original_mime = self.storage.load_image_bytes(
                asset_id=orig_asset["_id"],
                storage_backend=orig_asset.get("storage_backend", "local_private"),
                local_path=orig_asset.get("local_path"),
                cloudinary_public_id=orig_asset.get("cloudinary_public_id"),
            )

            ref_bytes: Optional[bytes] = None
            ref_mime: Optional[str] = None
            if job.get("reference_asset_id"):
                ref_asset = assets_col.find_one({"_id": job["reference_asset_id"]})
                if ref_asset:
                    ref_bytes, ref_mime = self.storage.load_image_bytes(
                        asset_id=ref_asset["_id"],
                        storage_backend=ref_asset.get("storage_backend", "local_private"),
                        local_path=ref_asset.get("local_path"),
                        cloudinary_public_id=ref_asset.get("cloudinary_public_id"),
                    )

            jobs_col.update_one(
                {"_id": job_id},
                {"$set": {"status": JobState.GENERATING.value, "started_at": utcnow()}},
            )
            sessions_col.update_one(
                {"_id": session_id},
                {
                    "$set": {
                        "generation_status": JobState.GENERATING.value,
                        "current_stage": f"Generating virtual try-on: {rec.get('hairstyle_name', 'Style')}",
                        "updated_at": utcnow(),
                    }
                },
            )

            if cancel_event.is_set():
                return self.cancel_job(job_id, user_id)

            prefs = session.get("user_preferences") or {}
            req = TryOnGenerationRequest(
                original_image_bytes=original_bytes,
                original_mime_type=original_mime,
                hairstyle_name=rec["hairstyle_name"],
                hairstyle_id=rec.get("hairstyle_id"),
                recommendation_id=rec_id,
                hair_length=rec.get("hair_length", ""),
                hair_texture=rec.get("hair_texture", ""),
                hair_colour=rec.get("hair_colour") or prefs.get("hair_colour", "Keep original hair colour"),
                fade_type=rec.get("fade_type") or "",
                generation_prompt=rec.get("generation_prompt", ""),
                user_preferences=prefs,
                reference_image_bytes=ref_bytes,
                reference_mime_type=ref_mime,
            )

            output = await self.generator.generate_single(req)

            if cancel_event.is_set():
                return self.cancel_job(job_id, user_id)

            if not output.success or not output.image_bytes:
                self._record_failed_image(
                    gen_col=gen_col,
                    jobs_col=jobs_col,
                    job_id=job_id,
                    session_id=session_id,
                    rec=rec,
                    provider=output.provider,
                    model_name=output.model_name,
                    error_message=output.error_message or "Image generation failed.",
                    is_mock=output.is_mock,
                )
                return jobs_col.find_one({"_id": job_id})

            # Stage: Validate generated photograph
            jobs_col.update_one({"_id": job_id}, {"$set": {"status": JobState.VALIDATING.value}})
            sessions_col.update_one(
                {"_id": session_id},
                {
                    "$set": {
                        "current_stage": f"Validating generated result: {rec['hairstyle_name']}",
                        "updated_at": utcnow(),
                    }
                },
            )

            validation = await asyncio.to_thread(
                self.validator.validate,
                original_bytes,
                output.image_bytes,
                output.is_mock,
                bool(prefs.get("consent_for_identity_check", False)),
            )

            if not validation.is_valid:
                err_msg = "; ".join(validation.failure_reasons) or "Generated image failed quality validation."
                self._record_failed_image(
                    gen_col=gen_col,
                    jobs_col=jobs_col,
                    job_id=job_id,
                    session_id=session_id,
                    rec=rec,
                    provider=output.provider,
                    model_name=output.model_name,
                    error_message=err_msg,
                    is_mock=output.is_mock,
                    validation_dict=validation.to_dict(),
                )
                return jobs_col.find_one({"_id": job_id})

            # Persist valid generated image privately
            stored = self.storage.save_image(
                image_bytes=output.image_bytes,
                folder="generated",
                mime_type=output.mime_type,
                owner_id=user_id,
            )
            assets_col.insert_one(
                {
                    "_id": stored.asset_id,
                    "user_id": user_id,
                    "session_id": session_id,
                    "folder": stored.folder,
                    "storage_backend": stored.storage_backend,
                    "local_path": stored.local_path,
                    "cloudinary_public_id": stored.cloudinary_public_id,
                    "mime_type": stored.mime_type,
                    "size_bytes": stored.size_bytes,
                    "created_at": utcnow(),
                }
            )

            gen_id = f"gen_{uuid.uuid4().hex[:16]}"
            gen_col.insert_one(
                {
                    "_id": gen_id,
                    "user_id": user_id,
                    "session_id": session_id,
                    "recommendation_id": rec_id,
                    "hairstyle_id": rec.get("hairstyle_id"),
                    "hairstyle_name": rec["hairstyle_name"],
                    "image_asset_id": stored.asset_id,
                    "provider": output.provider,
                    "model_name": output.model_name,
                    "generation_status": JobState.COMPLETED.value,
                    "generation_duration": output.duration_seconds,
                    "quality_validation": validation.to_dict(),
                    "usage_metadata": output.usage_metadata,
                    "is_mock": output.is_mock,
                    "error_message": None,
                    "created_at": utcnow(),
                }
            )

            jobs_col.update_one(
                {"_id": job_id},
                {
                    "$set": {
                        "status": JobState.COMPLETED.value,
                        "provider_request_id": output.provider_request_id,
                        "generated_image_id": gen_id,
                        "error_message": None,
                        "completed_at": utcnow(),
                    }
                },
            )
            return jobs_col.find_one({"_id": job_id})

        except Exception as exc:
            logger.exception("Unhandled error in generation job %s", job_id)
            jobs_col.update_one(
                {"_id": job_id},
                {
                    "$set": {
                        "status": JobState.FAILED.value,
                        "error_message": str(exc),
                        "completed_at": utcnow(),
                    }
                },
            )
            return jobs_col.find_one({"_id": job_id})
        finally:
            self._cancel_events.pop(job_id, None)

    @staticmethod
    def _record_failed_image(
        gen_col,
        jobs_col,
        job_id: str,
        session_id: str,
        rec: Dict[str, Any],
        provider: str,
        model_name: str,
        error_message: str,
        is_mock: bool = False,
        validation_dict: Optional[Dict[str, Any]] = None,
    ) -> None:
        gen_col.insert_one(
            {
                "_id": f"gen_{uuid.uuid4().hex[:16]}",
                "user_id": rec.get("user_id"),
                "session_id": session_id,
                "recommendation_id": rec["_id"],
                "hairstyle_id": rec.get("hairstyle_id"),
                "hairstyle_name": rec.get("hairstyle_name", "Style"),
                "image_asset_id": None,
                "provider": provider,
                "model_name": model_name,
                "generation_status": JobState.FAILED.value,
                "generation_duration": 0.0,
                "quality_validation": validation_dict or {},
                "is_mock": is_mock,
                "error_message": error_message,
                "created_at": utcnow(),
            }
        )
        jobs_col.update_one(
            {"_id": job_id},
            {
                "$set": {
                    "status": JobState.FAILED.value,
                    "error_message": error_message,
                    "completed_at": utcnow(),
                }
            },
        )

    def recompute_session_status(self, session_id: str) -> JobState:
        """
        Apply Section 12 session completion semantics:
        - Active jobs remaining -> GENERATING / VALIDATING
        - >= MIN_GENERATED_IMAGES valid distinct completed images (or custom single-style session with 1) -> COMPLETED
        - >= 1 completed image but < required -> PARTIALLY_COMPLETED
        - All cancelled -> CANCELLED
        - Otherwise -> FAILED
        """
        sessions_col = db_manager.collection("analysis_sessions")
        jobs_col = db_manager.collection("generation_jobs")
        gen_col = db_manager.collection("generated_images")

        session = sessions_col.find_one({"_id": session_id})
        if not session:
            return JobState.FAILED

        jobs = list(jobs_col.find({"session_id": session_id}))
        # Inspect latest job per recommendation_id
        latest_by_rec: Dict[str, Dict[str, Any]] = {}
        for j in sorted(jobs, key=lambda d: d.get("created_at") or utcnow()):
            latest_by_rec[j["recommendation_id"]] = j

        active_statuses = {JobState.PENDING.value, JobState.GENERATING.value, JobState.VALIDATING.value}
        if any(j["status"] in active_statuses for j in latest_by_rec.values()):
            state = JobState.GENERATING
            stage = "Generating virtual try-on previews"
        else:
            completed_imgs = list(
                gen_col.find({"session_id": session_id, "generation_status": JobState.COMPLETED.value})
            )
            distinct_completed_recs = {img["recommendation_id"] for img in completed_imgs if img.get("image_asset_id")}
            required = 1 if session.get("is_custom_session") else self.settings.MIN_GENERATED_IMAGES

            if len(distinct_completed_recs) >= required:
                state = JobState.COMPLETED
                stage = "Completed"
            elif len(distinct_completed_recs) > 0:
                state = JobState.PARTIALLY_COMPLETED
                stage = "Partially completed — retry failed styles below"
            elif latest_by_rec and all(j["status"] == JobState.CANCELLED.value for j in latest_by_rec.values()):
                state = JobState.CANCELLED
                stage = "Cancelled"
            else:
                state = JobState.FAILED
                stage = "Generation failed"

        sessions_col.update_one(
            {"_id": session_id},
            {"$set": {"generation_status": state.value, "current_stage": stage, "updated_at": utcnow()}},
        )
        return state


job_manager = GenerationJobManager()
