from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.core.database import User, get_db
from app.core.security import SQLValidationError
from app.models.schemas import ExecuteSqlRequest
from app.services.analytics import compute_overview_dashboard, compute_studio_analytics
from app.services.duckdb_engine import execute_safe_query

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/{dataset_id}/overview")
def get_overview(
    dataset_id: str,
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    category: str | None = Query(default=None),
    region: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = get_owned_dataset(dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    return compute_overview_dashboard(
        parquet_path=Path(ds.parquet_path),
        roles=roles,
        quality_score=ds.quality_score,
        date_from=date_from,
        date_to=date_to,
        category=category,
        region=region,
    )


@router.get("/{dataset_id}/studio/{section}")
def get_studio(
    dataset_id: str,
    section: str,
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    category: str | None = Query(default=None),
    region: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if section not in ("sales", "customers", "products", "profit"):
        raise HTTPException(status_code=400, detail="Invalid studio section.")
    ds = get_owned_dataset(dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    return compute_studio_analytics(
        parquet_path=Path(ds.parquet_path),
        roles=roles,
        section=section,
        date_from=date_from,
        date_to=date_to,
        category=category,
        region=region,
    )


@router.post("/query")
def run_safe_sql(req: ExecuteSqlRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(req.dataset_id, user, db)
    try:
        return execute_safe_query(Path(ds.parquet_path), ds.table_name, req.sql)
    except SQLValidationError as exc:
        raise HTTPException(status_code=400, detail=f"SQL security validation failed: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
