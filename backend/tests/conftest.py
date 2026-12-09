"""Shared pytest configuration for StyleMorph AI backend tests."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

# Ensure test environment variables are set before importing app modules
TEST_STORAGE_DIR = Path(__file__).resolve().parent / ".test_storage"
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("AI_MODE", "mock")
os.environ.setdefault("IMAGE_GENERATION_PROVIDER", "mock")
os.environ.setdefault("MONGODB_URI", "")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-stylemorph-automated-tests-32chars")
os.environ.setdefault("LOCAL_STORAGE_DIR", str(TEST_STORAGE_DIR))


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_storage():
    yield
    if TEST_STORAGE_DIR.exists():
        shutil.rmtree(TEST_STORAGE_DIR, ignore_errors=True)
