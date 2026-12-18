from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

_TRACE_BOOT = os.environ.get("INSIGHTIQ_TRACE_BOOT") == "1"
_T0 = time.perf_counter()
if _TRACE_BOOT:
    import faulthandler

    faulthandler.enable()
    faulthandler.dump_traceback_later(25, repeat=True)
    print(f"[BOOT 0.00s] starting main imports", flush=True)


def _trace(msg: str) -> None:
    if _TRACE_BOOT:
        print(f"[BOOT {time.perf_counter() - _T0:6.2f}s] {msg}", flush=True)


import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

_trace("fastapi+uvicorn imported")

from app.core.config import APP_NAME, APP_VERSION, set_paths
from app.core.database import dispose_db, init_db

_trace("core config+database imported")

from app.api.routes import health, auth, settings

_trace("light routes imported")
from app.api.routes import datasets, analytics, assistant, forecasting, insights, reports, connections

_trace("all routes imported")


def configure_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logging.getLogger("insightiq").info("InsightIQ backend started cleanly.")
    try:
        yield
    finally:
        logging.getLogger("insightiq").info("InsightIQ backend shutting down.")
        dispose_db()


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{APP_NAME} Analytical Engine",
        version=APP_VERSION,
        lifespan=lifespan,
    )

    extra_origins = [
        origin.strip()
        for origin in os.environ.get("INSIGHTIQ_CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:1420",
            "http://127.0.0.1:1420",
            "http://tauri.localhost",
            "https://tauri.localhost",
            "tauri://localhost",
            *extra_origins,
        ],
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(datasets.router)
    app.include_router(analytics.router)
    app.include_router(assistant.router)
    app.include_router(forecasting.router)
    app.include_router(insights.router)
    app.include_router(reports.router)
    app.include_router(connections.router)
    app.include_router(settings.router)
    return app


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="InsightIQ Desktop Backend")
    parser.add_argument("--host", default=os.environ.get("INSIGHTIQ_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("INSIGHTIQ_PORT", "8765")))
    parser.add_argument("--data-dir", default=os.environ.get("INSIGHTIQ_DATA_DIR"))
    args = parser.parse_args()

    paths = set_paths(Path(args.data_dir)) if args.data_dir else set_paths(Path(os.environ["INSIGHTIQ_DATA_DIR"])) if os.environ.get("INSIGHTIQ_DATA_DIR") else None
    if paths is None:
        from app.core.config import get_paths
        paths = get_paths()

    configure_logging(paths.logs_dir / "backend.log")
    init_db()
    if _TRACE_BOOT:
        faulthandler.cancel_dump_traceback_later()
        _trace("starting uvicorn server")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info", access_log=False)


if __name__ == "__main__":
    main()
