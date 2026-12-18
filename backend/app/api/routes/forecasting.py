from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.core.database import User, get_db
from app.models.schemas import ForecastRequest
from app.services.forecasting import run_forecast

router = APIRouter(prefix="/api/forecasting", tags=["forecasting"])


@router.post("/run")
def execute_forecast(req: ForecastRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(req.dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    return run_forecast(
        parquet_path=Path(ds.parquet_path),
        roles=roles,
        target=req.target,
        horizon_days=req.horizon_days,
        model_type=req.model_type,
    )
