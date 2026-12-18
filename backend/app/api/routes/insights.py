from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.core.database import User, get_db
from app.services.insights import generate_insights_and_recommendations

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("/{dataset_id}")
def get_dataset_insights(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    return generate_insights_and_recommendations(
        parquet_path=Path(ds.parquet_path),
        roles=roles,
        quality_score=ds.quality_score,
    )
