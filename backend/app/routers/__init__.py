from .analysis import router as analysis_router
from .auth import router as auth_router
from .generation import generation_router, results_router
from .hairstyles import router as hairstyles_router
from .history import favorites_router, history_router
from .recommendations import router as recommendations_router
from .upload import router as upload_router

__all__ = [
    "auth_router",
    "upload_router",
    "analysis_router",
    "recommendations_router",
    "generation_router",
    "results_router",
    "hairstyles_router",
    "history_router",
    "favorites_router",
]
