"""Production Redis queue worker for StyleMorph AI virtual try-on generation jobs with restart recovery."""
from __future__ import annotations

import asyncio
import json
import logging
import signal
import sys

import redis

from app.config import settings
from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import JobState
from app.workers.job_runner import REDIS_QUEUE_KEY, GenerationJobManager

logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
logger = logging.getLogger("stylemorph.worker")

_shutdown = False


def _handle_signal(signum, frame):
    global _shutdown
    logger.info("Received signal %s; shutting down worker gracefully...", signum)
    _shutdown = True


def recover_interrupted_jobs(r: redis.Redis) -> int:
    """Re-enqueue jobs left in GENERATING/VALIDATING after an unexpected worker restart."""
    jobs_col = db_manager.collection("generation_jobs")
    stuck = list(
        jobs_col.find(
            {"status": {"$in": [JobState.GENERATING.value, JobState.VALIDATING.value]}}
        )
    )
    recovered = 0
    for job in stuck:
        jobs_col.update_one(
            {"_id": job["_id"]},
            {"$set": {"status": JobState.PENDING.value, "updated_at": utcnow()}},
        )
        r.lpush(
            REDIS_QUEUE_KEY,
            json.dumps(
                {
                    "job_id": job["_id"],
                    "session_id": job["session_id"],
                    "user_id": job["user_id"],
                }
            ),
        )
        recovered += 1
    if recovered:
        logger.info("Recovered %d interrupted generation job(s).", recovered)
    return recovered


async def run_worker() -> None:
    if not settings.REDIS_URL:
        logger.error("REDIS_URL must be configured to run the production Redis worker.")
        sys.exit(1)

    db_manager.connect()
    r = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
    r.ping()
    logger.info("StyleMorph AI Redis worker connected and listening on '%s'.", REDIS_QUEUE_KEY)

    recover_interrupted_jobs(r)
    manager = GenerationJobManager()

    while not _shutdown:
        item = r.brpop(REDIS_QUEUE_KEY, timeout=3)
        if not item:
            continue
        _, raw_payload = item
        try:
            payload = json.loads(raw_payload)
            job_id = payload["job_id"]
            session_id = payload["session_id"]
            logger.info("Processing generation job %s (session %s)", job_id, session_id)
            await manager.process_single_job(job_id)
            manager.recompute_session_status(session_id)
        except Exception as exc:
            logger.exception("Worker failed processing queue payload %s: %s", raw_payload, exc)

    db_manager.disconnect()
    logger.info("Worker exited cleanly.")


if __name__ == "__main__":
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    asyncio.run(run_worker())
