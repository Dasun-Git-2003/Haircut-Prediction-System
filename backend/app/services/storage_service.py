"""Private image storage service supporting Cloudinary private/signed delivery and local private storage."""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from app.config import Settings, settings

logger = logging.getLogger(__name__)


@dataclass
class StoredImageAsset:
    asset_id: str
    storage_backend: str  # "cloudinary" or "local_private"
    folder: str
    mime_type: str
    size_bytes: int
    local_path: Optional[str] = None
    cloudinary_public_id: Optional[str] = None


class StorageService:
    """
    Handles private image storage and short-lived signed URL generation.
    Uploaded facial portraits are NEVER placed in public unauthenticated static folders.
    """

    def __init__(self, app_settings: Optional[Settings] = None):
        self.settings = app_settings or settings
        self.base_dir = Path(self.settings.LOCAL_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("originals", "generated", "references"):
            (self.base_dir / sub).mkdir(parents=True, exist_ok=True)

        self._cloudinary_ready = False
        if self.settings.cloudinary_enabled:
            try:
                import cloudinary
                cloudinary.config(
                    cloud_name=self.settings.CLOUDINARY_CLOUD_NAME,
                    api_key=self.settings.CLOUDINARY_API_KEY,
                    api_secret=self.settings.CLOUDINARY_API_SECRET,
                    secure=True,
                )
                self._cloudinary_ready = True
                logger.info("StorageService initialized with Cloudinary private storage.")
            except Exception as exc:
                logger.warning("Cloudinary configuration failed, falling back to local private storage: %s", exc)

    def save_image(
        self,
        image_bytes: bytes,
        folder: str = "originals",
        mime_type: str = "image/jpeg",
        owner_id: Optional[str] = None,
    ) -> StoredImageAsset:
        """Persist image privately in Cloudinary (if configured) or local private storage."""
        safe_folder = folder if folder in ("originals", "generated", "references") else "originals"
        ext = ".png" if "png" in mime_type else (".webp" if "webp" in mime_type else ".jpg")
        asset_id = f"{safe_folder}_{uuid.uuid4().hex}"

        if self._cloudinary_ready:
            try:
                import cloudinary.uploader
                public_id = f"stylemorph/{safe_folder}/{owner_id or 'anon'}/{asset_id}"
                upload_res = cloudinary.uploader.upload(
                    image_bytes,
                    public_id=public_id,
                    type="authenticated",
                    resource_type="image",
                    overwrite=True,
                )
                return StoredImageAsset(
                    asset_id=asset_id,
                    storage_backend="cloudinary",
                    folder=safe_folder,
                    mime_type=mime_type,
                    size_bytes=len(image_bytes),
                    cloudinary_public_id=upload_res.get("public_id", public_id),
                )
            except Exception as exc:
                logger.warning("Cloudinary upload failed; falling back to local private storage: %s", exc)

        # Local private storage (not mounted as public static files)
        file_path = self.base_dir / safe_folder / f"{asset_id}{ext}"
        file_path.write_bytes(image_bytes)
        return StoredImageAsset(
            asset_id=asset_id,
            storage_backend="local_private",
            folder=safe_folder,
            mime_type=mime_type,
            size_bytes=len(image_bytes),
            local_path=str(file_path),
        )

    def load_image_bytes(
        self,
        asset_id: str,
        storage_backend: str = "local_private",
        local_path: Optional[str] = None,
        cloudinary_public_id: Optional[str] = None,
    ) -> Tuple[bytes, str]:
        """Read private image bytes by asset metadata."""
        if storage_backend == "cloudinary" and cloudinary_public_id and self._cloudinary_ready:
            import httpx
            signed_url = self._build_cloudinary_signed_url(cloudinary_public_id)
            resp = httpx.get(signed_url, timeout=30.0)
            resp.raise_for_status()
            return resp.content, resp.headers.get("content-type", "image/jpeg")

        target = Path(local_path) if local_path else self._find_local_file(asset_id)
        if not target or not target.exists():
            raise FileNotFoundError(f"Stored image asset '{asset_id}' not found.")
        # Prevent path traversal
        resolved = target.resolve()
        if self.base_dir not in resolved.parents:
            raise PermissionError("Attempted access outside private storage root.")
        ext = resolved.suffix.lower()
        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        return resolved.read_bytes(), mime

    def delete_image(
        self,
        asset_id: str,
        storage_backend: str = "local_private",
        local_path: Optional[str] = None,
        cloudinary_public_id: Optional[str] = None,
    ) -> bool:
        """Permanently delete a stored image from Cloudinary or local private storage."""
        if storage_backend == "cloudinary" and cloudinary_public_id and self._cloudinary_ready:
            try:
                import cloudinary.uploader
                cloudinary.uploader.destroy(
                    cloudinary_public_id,
                    type="authenticated",
                    resource_type="image",
                    invalidate=True,
                )
                return True
            except Exception as exc:
                logger.warning("Failed to delete Cloudinary asset %s: %s", cloudinary_public_id, exc)
                return False

        target = Path(local_path) if local_path else self._find_local_file(asset_id)
        if target and target.exists():
            resolved = target.resolve()
            if self.base_dir in resolved.parents:
                resolved.unlink(missing_ok=True)
                return True
        return False

    def _find_local_file(self, asset_id: str) -> Optional[Path]:
        if "/" in asset_id or "\\" in asset_id or ".." in asset_id:
            return None
        for sub in ("originals", "generated", "references"):
            sub_dir = self.base_dir / sub
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                candidate = sub_dir / f"{asset_id}{ext}"
                if candidate.exists():
                    return candidate
        return None

    def _build_cloudinary_signed_url(self, public_id: str) -> str:
        import cloudinary.utils
        url, _ = cloudinary.utils.cloudinary_url(
            public_id,
            type="authenticated",
            sign_url=True,
            secure=True,
        )
        return url

    def generate_signed_token(self, asset_id: str, user_id: str, ttl_seconds: Optional[int] = None) -> Tuple[str, int]:
        """Generate an HMAC-SHA256 short-lived signature for authorized image streaming."""
        exp = int(time.time()) + (ttl_seconds or self.settings.SIGNED_URL_TTL_SECONDS)
        payload = f"{asset_id}:{user_id}:{exp}".encode("utf-8")
        sig = hmac.new(self.settings.JWT_SECRET.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return sig, exp

    def verify_signed_token(self, asset_id: str, user_id: str, exp: int, sig: str) -> bool:
        if exp < int(time.time()):
            return False
        payload = f"{asset_id}:{user_id}:{exp}".encode("utf-8")
        expected = hmac.new(self.settings.JWT_SECRET.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, sig)

    def build_authorized_image_url(
        self,
        image_id: str,
        user_id: str,
        api_prefix: str = "/api",
        storage_backend: str = "local_private",
        cloudinary_public_id: Optional[str] = None,
    ) -> str:
        """Return a short-lived signed URL for displaying a private image in <img> tags."""
        if storage_backend == "cloudinary" and cloudinary_public_id and self._cloudinary_ready:
            return self._build_cloudinary_signed_url(cloudinary_public_id)
        sig, exp = self.generate_signed_token(image_id, user_id)
        return f"{api_prefix}/images/{image_id}?uid={user_id}&exp={exp}&sig={sig}"
