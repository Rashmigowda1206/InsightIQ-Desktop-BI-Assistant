from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


def resolve_default_data_dir() -> Path:
    env_dir = os.environ.get("INSIGHTIQ_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
        return Path(tempfile.gettempdir()) / "insightiq"
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app_data) / "InsightIQ"
    return Path.home() / ".local" / "share" / "InsightIQ"


@dataclass
class AppPaths:
    root: Path
    datasets_dir: Path
    parquet_dir: Path
    duckdb_dir: Path
    duckdb_file: Path
    reports_dir: Path
    logs_dir: Path
    meta_db_file: Path
    secret_key_file: Path
    jwt_secret_file: Path
    qdrant_dir: Path

    @classmethod
    def initialize(cls, root_dir: Path | None = None) -> "AppPaths":
        root = (root_dir or resolve_default_data_dir()).resolve()
        datasets_dir = root / "datasets"
        parquet_dir = root / "parquet"
        duckdb_dir = root / "duckdb"
        reports_dir = root / "reports"
        logs_dir = root / "logs"
        qdrant_dir = root / "qdrant_local"
        for d in (root, datasets_dir, parquet_dir, duckdb_dir, reports_dir, logs_dir, qdrant_dir):
            d.mkdir(parents=True, exist_ok=True)
        return cls(
            root=root,
            datasets_dir=datasets_dir,
            parquet_dir=parquet_dir,
            duckdb_dir=duckdb_dir,
            duckdb_file=duckdb_dir / "insightiq.duckdb",
            reports_dir=reports_dir,
            logs_dir=logs_dir,
            meta_db_file=root / "insightiq_meta.db",
            secret_key_file=root / ".secret.key",
            jwt_secret_file=root / ".jwt.key",
            qdrant_dir=qdrant_dir,
        )


APP_VERSION = "1.0.0"
APP_NAME = "InsightIQ"
_CURRENT_PATHS: AppPaths | None = None


def get_paths() -> AppPaths:
    global _CURRENT_PATHS
    if _CURRENT_PATHS is None:
        _CURRENT_PATHS = AppPaths.initialize()
    return _CURRENT_PATHS


def set_paths(root_dir: Path) -> AppPaths:
    global _CURRENT_PATHS
    _CURRENT_PATHS = AppPaths.initialize(root_dir)
    return _CURRENT_PATHS
