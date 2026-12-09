"""Compatibility shim forwarding to app.config (no hardcoded secrets)."""
from app.config import Settings, get_settings, settings

__all__ = ["Settings", "get_settings", "settings"]
