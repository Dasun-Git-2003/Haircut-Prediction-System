"""MongoDB data access layer using PyMongo with indexes and local fallback adapter for tests/offline dev."""
from __future__ import annotations

import copy
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import Settings, settings

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _match_filter(doc: Dict[str, Any], flt: Dict[str, Any]) -> bool:
    if not flt:
        return True
    for k, v in flt.items():
        if k == "$or":
            if not any(_match_filter(doc, sub) for sub in v):
                return False
            continue
        actual = doc.get(k)
        if isinstance(v, dict):
            for op, target in v.items():
                if op == "$in":
                    if actual not in target:
                        return False
                elif op == "$nin":
                    if actual in target:
                        return False
                elif op == "$ne":
                    if actual == target:
                        return False
                elif op == "$gt":
                    if actual is None or not (actual > target):
                        return False
                elif op == "$gte":
                    if actual is None or not (actual >= target):
                        return False
                elif op == "$lt":
                    if actual is None or not (actual < target):
                        return False
                elif op == "$lte":
                    if actual is None or not (actual <= target):
                        return False
                elif op == "$regex":
                    if actual is None or not re.search(target, str(actual), re.IGNORECASE):
                        return False
        else:
            if actual != v:
                return False
    return True


class _InMemoryCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = docs

    def sort(self, key_or_list: Any, direction: int = 1) -> "_InMemoryCursor":
        if isinstance(key_or_list, list):
            for field_name, field_dir in reversed(key_or_list):
                self._docs.sort(key=lambda d: (d.get(field_name) is None, d.get(field_name)), reverse=(field_dir < 0))
        else:
            self._docs.sort(key=lambda d: (d.get(key_or_list) is None, d.get(key_or_list)), reverse=(direction < 0))
        return self

    def skip(self, n: int) -> "_InMemoryCursor":
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int) -> "_InMemoryCursor":
        self._docs = self._docs[:n]
        return self

    def __iter__(self):
        return iter(copy.deepcopy(self._docs))


class _InMemoryCollection:
    """Minimal PyMongo-compatible in-memory collection for offline dev and pytest."""

    def __init__(self, name: str):
        self.name = name
        self._docs: List[Dict[str, Any]] = []

    def create_index(self, *args, **kwargs):
        return None

    def insert_one(self, doc: Dict[str, Any]):
        self._docs.append(copy.deepcopy(doc))
        return type("InsertResult", (), {"inserted_id": doc.get("_id")})()

    def find_one(self, flt: Dict[str, Any], sort: Optional[List] = None) -> Optional[Dict[str, Any]]:
        matches = [d for d in self._docs if _match_filter(d, flt)]
        if sort:
            matches = list(_InMemoryCursor(matches).sort(sort))
        return copy.deepcopy(matches[0]) if matches else None

    def find(self, flt: Optional[Dict[str, Any]] = None) -> _InMemoryCursor:
        matches = [d for d in self._docs if _match_filter(d, flt or {})]
        return _InMemoryCursor(matches)

    def count_documents(self, flt: Optional[Dict[str, Any]] = None) -> int:
        return sum(1 for d in self._docs if _match_filter(d, flt or {}))

    def update_one(self, flt: Dict[str, Any], update: Dict[str, Any]):
        for doc in self._docs:
            if _match_filter(doc, flt):
                if "$set" in update:
                    for k, v in update["$set"].items():
                        doc[k] = copy.deepcopy(v)
                if "$inc" in update:
                    for k, v in update["$inc"].items():
                        doc[k] = doc.get(k, 0) + v
                return type("UpdateResult", (), {"matched_count": 1, "modified_count": 1})()
        return type("UpdateResult", (), {"matched_count": 0, "modified_count": 0})()

    def delete_one(self, flt: Dict[str, Any]):
        for idx, doc in enumerate(self._docs):
            if _match_filter(doc, flt):
                self._docs.pop(idx)
                return type("DeleteResult", (), {"deleted_count": 1})()
        return type("DeleteResult", (), {"deleted_count": 0})()

    def delete_many(self, flt: Dict[str, Any]):
        before = len(self._docs)
        self._docs = [d for d in self._docs if not _match_filter(d, flt)]
        return type("DeleteResult", (), {"deleted_count": before - len(self._docs)})()


class _InMemoryDatabase:
    def __init__(self):
        self._collections: Dict[str, _InMemoryCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryCollection:
        if name not in self._collections:
            self._collections[name] = _InMemoryCollection(name)
        return self._collections[name]

    def command(self, cmd: str):
        if cmd == "ping":
            return {"ok": 1}
        return {"ok": 1}


class DatabaseManager:
    """Manages PyMongo connection, required collections, and indexes."""

    def __init__(self, app_settings: Optional[Settings] = None):
        self.settings = app_settings or settings
        self.client = None
        self.db = None
        self.backend_type: str = "uninitialized"

    def connect(self) -> None:
        uri = (self.settings.MONGODB_URI or "").strip()
        if uri and self.settings.APP_ENV != "test":
            try:
                from pymongo import ASCENDING, DESCENDING, MongoClient

                client = MongoClient(
                    uri,
                    serverSelectionTimeoutMS=5000,
                    connectTimeoutMS=5000,
                    tz_aware=True,
                )
                client.admin.command("ping")
                self.client = client
                self.db = client[self.settings.MONGODB_DATABASE]
                self.backend_type = "mongodb"
                self._ensure_indexes(ASCENDING, DESCENDING)
                logger.info("Connected to MongoDB database '%s'.", self.settings.MONGODB_DATABASE)
                return
            except Exception as exc:
                if self.settings.APP_ENV == "production":
                    raise RuntimeError(f"Failed to connect to MongoDB in production: {exc}") from exc
                logger.warning("MongoDB unreachable (%s); using in-memory dev store.", exc)

        self.db = _InMemoryDatabase()
        self.backend_type = "in_memory"
        logger.info("DatabaseManager initialized with in-memory store (APP_ENV=%s).", self.settings.APP_ENV)

    def _ensure_indexes(self, asc: int, desc: int) -> None:
        assert self.db is not None
        self.db["users"].create_index([("email", asc)], unique=True)
        self.db["analysis_sessions"].create_index([("user_id", asc), ("created_at", desc)])
        self.db["recommendations"].create_index([("session_id", asc), ("created_at", asc)])
        self.db["generated_images"].create_index([("session_id", asc), ("created_at", desc)])
        self.db["generated_images"].create_index([("recommendation_id", asc)])
        self.db["generation_jobs"].create_index([("session_id", asc), ("status", asc)])
        self.db["generation_jobs"].create_index([("user_id", asc), ("created_at", desc)])
        self.db["saved_hairstyles"].create_index([("user_id", asc), ("generated_image_id", asc)], unique=True)
        self.db["image_assets"].create_index([("user_id", asc), ("created_at", desc)])
        self.db["revoked_tokens"].create_index([("jti", asc)], unique=True)

    def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None

    def is_ready(self) -> bool:
        if self.db is None:
            return False
        if self.backend_type == "mongodb" and self.client is not None:
            try:
                self.client.admin.command("ping")
                return True
            except Exception:
                return False
        return True

    def collection(self, name: str):
        if self.db is None:
            self.connect()
        return self.db[name]


db_manager = DatabaseManager()
