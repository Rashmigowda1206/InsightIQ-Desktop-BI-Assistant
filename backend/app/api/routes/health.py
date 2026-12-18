from __future__ import annotations

import time
import duckdb
from fastapi import APIRouter

from app.core.config import APP_NAME, APP_VERSION, get_paths

router = APIRouter(prefix="/api", tags=["health"])
_START_TIME = time.time()


@router.get("/health")
def health_check():
    paths = get_paths()
    return {
        "status": "ok",
        "app": APP_NAME,
        "version": APP_VERSION,
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "duckdb_version": duckdb.__version__,
        "data_dir": str(paths.root),
    }
