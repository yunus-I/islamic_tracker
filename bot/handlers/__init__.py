from .fard import router as fard_router
from .others import router as others_router
from .settings import router as settings_router
from .start import router as start_router
from .sunnah import router as sunnah_router
from .progress import router as progress_router

router = start_router

__all__ = ["fard_router", "others_router", "progress_router", "router", "settings_router", "start_router", "sunnah_router"]
