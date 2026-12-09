import asyncio
import os
import logging
from app.core.config import settings
from app.database.mongodb import get_mongo_db, connect_to_mongo, close_mongo_connection
from app.database.database import async_session_maker
from app.models.hairstyle import Hairstyle
from sqlalchemy import select, update

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

IMAGE_MAP = {
    "textured quiff": "/assets/hairstyles/textured-quiff.jpg",
    "classic quiff": "/assets/hairstyles/classic-quiff.jpg",
    "messy quiff": "/assets/hairstyles/textured-quiff.jpg",
    "pompadour": "/assets/hairstyles/classic-quiff.jpg",
    "classic pompadour": "/assets/hairstyles/classic-quiff.jpg",
    "blowout": "/assets/hairstyles/classic-quiff.jpg",
    "low fade": "/assets/hairstyles/low-taper.jpg",
    "mid fade": "/assets/hairstyles/taper-fade.jpg",
    "high fade": "/assets/hairstyles/low-taper.jpg",
    "skin fade": "/assets/hairstyles/low-taper.jpg",
    "taper fade": "/assets/hairstyles/taper-fade.jpg",
    "low taper": "/assets/hairstyles/low-taper.jpg",
    "low taper fade": "/assets/hairstyles/low-taper.jpg",
    "burst fade": "/assets/hairstyles/low-taper.jpg",
    "box fade": "/assets/hairstyles/taper-fade.jpg",
    "french crop": "/assets/hairstyles/french-crop.jpg",
    "textured crop": "/assets/hairstyles/textured-crop.jpg",
    "caesar cut": "/assets/hairstyles/caesar-cut.jpg",
    "edgar cut": "/assets/hairstyles/french-crop.jpg",
    "messy fringe": "/assets/hairstyles/textured-crop.jpg",
    "crew cut": "/assets/hairstyles/caesar-cut.jpg",
    "buzz cut": "/assets/hairstyles/caesar-cut.jpg",
    "ivy league": "/assets/hairstyles/classic-quiff.jpg",
    "side part": "/assets/hairstyles/classic-quiff.jpg",
    "slick back": "/assets/hairstyles/classic-quiff.jpg",
    "comb over": "/assets/hairstyles/classic-quiff.jpg",
    "undercut": "/assets/hairstyles/textured-crop.jpg",
    "disconnected undercut": "/assets/hairstyles/textured-crop.jpg",
    "two block cut": "/assets/hairstyles/wolf-cut.jpg",
    "faux hawk": "/assets/hairstyles/textured-quiff.jpg",
    "spiky hair": "/assets/hairstyles/textured-quiff.jpg",
    "flat top": "/assets/hairstyles/taper-fade.jpg",
    "curtains": "/assets/hairstyles/wolf-cut.jpg",
    "middle part": "/assets/hairstyles/wolf-cut.jpg",
    "wolf cut": "/assets/hairstyles/wolf-cut.jpg",
    "layered cut": "/assets/hairstyles/wolf-cut.jpg",
    "shag cut": "/assets/hairstyles/wolf-cut.jpg",
    "modern mullet": "/assets/hairstyles/wolf-cut.jpg",
    "bro flow": "/assets/hairstyles/wolf-cut.jpg",
    "man bun": "/assets/hairstyles/man-bun.jpg",
    "top knot": "/assets/hairstyles/top-knot.jpg",
    "afro": "/assets/hairstyles/low-taper.jpg",
    "cornrows": "/assets/hairstyles/taper-fade.jpg",
}

DEFAULT_IMAGE = "/assets/hairstyles/textured-quiff.jpg"

async def update_all_hairstyles():
    # 1. Update MongoDB Atlas
    if settings.USE_MONGODB:
        logger.info("Connecting to MongoDB Atlas...")
        await connect_to_mongo()
        db = get_mongo_db()
        if db is not None:
            updated_count = 0
            cursor = db.hairstyles.find({})
            async for doc in cursor:
                name_clean = doc.get("name", "").strip().lower()
                url = IMAGE_MAP.get(name_clean, DEFAULT_IMAGE)
                await db.hairstyles.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"image_url": url, "thumbnail_url": url}}
                )
                updated_count += 1
            logger.info(f"Successfully updated {updated_count} hairstyles in MongoDB Atlas!")
        await close_mongo_connection()

    # 2. Update Relational SQLite
    try:
        async with async_session_maker() as session:
            stmt = select(Hairstyle)
            result = await session.execute(stmt)
            rel_styles = result.scalars().all()
            for s in rel_styles:
                name_clean = (s.name or "").strip().lower()
                url = IMAGE_MAP.get(name_clean, DEFAULT_IMAGE)
                s.image_url = url
                s.thumbnail_url = url
            await session.commit()
            logger.info(f"Successfully updated {len(rel_styles)} hairstyles in Relational DB!")
    except Exception as e:
        logger.warning(f"Could not update relational DB: {e}")

if __name__ == "__main__":
    asyncio.run(update_all_hairstyles())
