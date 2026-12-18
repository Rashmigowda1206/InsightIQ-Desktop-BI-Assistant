from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_paths
from app.core.database import DatasetRecord, User, get_db
from app.models.schemas import CleanDatasetRequest, DatasetImportPathRequest, DatasetRenameRequest
from app.services.duckdb_engine import (
    clean_parquet_dataset,
    ingest_file_to_parquet,
    preview_parquet,
    profile_parquet,
)
from app.services.sample_data import generate_sample_retail_csv

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".parquet"}


def serialize_dataset(ds: DatasetRecord, include_schema: bool = False) -> dict:
    payload = {
        "id": ds.id,
        "name": ds.name,
        "original_filename": ds.original_filename,
        "file_format": ds.file_format,
        "table_name": ds.table_name,
        "row_count": ds.row_count,
        "column_count": ds.column_count,
        "missing_count": ds.missing_count,
        "duplicate_count": ds.duplicate_count,
        "quality_score": ds.quality_score,
        "file_size_bytes": ds.file_size_bytes,
        "is_sample": ds.is_sample,
        "created_at": ds.created_at.isoformat() if ds.created_at else None,
        "updated_at": ds.updated_at.isoformat() if ds.updated_at else None,
    }
    if include_schema:
        payload["schema"] = json.loads(ds.schema_json or "[]")
        payload["profile"] = json.loads(ds.profile_json or "{}")
    return payload


def get_owned_dataset(dataset_id: str, user: User, db: Session) -> DatasetRecord:
    ds = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
    if not ds or (ds.user_id != user.id and not ds.is_shared):
        raise HTTPException(status_code=404, detail="Dataset not found or access denied.")
    return ds


def _register_ingested_dataset(
    db: Session,
    user: User,
    src_path: Path,
    original_filename: str,
    display_name: str,
    file_format: str,
    is_sample: bool = False,
) -> DatasetRecord:
    paths = get_paths()
    ds_id = str(uuid.uuid4())
    table_name = f"ds_{ds_id.replace('-', '')[:12]}"
    parquet_path = paths.parquet_dir / f"{ds_id}.parquet"

    ingest_file_to_parquet(src_path, parquet_path, file_format)
    profile = profile_parquet(parquet_path, table_name)

    record = DatasetRecord(
        id=ds_id,
        user_id=user.id,
        name=display_name,
        original_filename=original_filename,
        file_format=file_format.lower().lstrip("."),
        source_path=str(src_path),
        parquet_path=str(parquet_path),
        table_name=table_name,
        row_count=profile["row_count"],
        column_count=profile["column_count"],
        missing_count=profile["missing_count"],
        duplicate_count=profile["duplicate_count"],
        quality_score=profile["quality_score"],
        file_size_bytes=src_path.stat().st_size if src_path.exists() else 0,
        schema_json=json.dumps(profile["schema"]),
        profile_json=json.dumps({"roles": profile["roles"]}),
        is_sample=is_sample,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("")
def list_datasets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(DatasetRecord)
        .filter((DatasetRecord.user_id == user.id) | (DatasetRecord.is_shared == True))
        .order_by(DatasetRecord.created_at.desc())
        .all()
    )
    return {"datasets": [serialize_dataset(r, include_schema=False) for r in rows]}


@router.post("/load-sample")
def load_sample_dataset(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = (
        db.query(DatasetRecord)
        .filter(DatasetRecord.user_id == user.id, DatasetRecord.is_sample == True)
        .first()
    )
    if existing:
        return {"dataset": serialize_dataset(existing, include_schema=True), "reused": True}

    paths = get_paths()
    sample_csv = paths.datasets_dir / f"sample_retail_{user.id[:8]}.csv"
    generate_sample_retail_csv(sample_csv, n_rows=10000, seed=42)
    record = _register_ingested_dataset(
        db=db,
        user=user,
        src_path=sample_csv,
        original_filename="InsightIQ_Retail_Sales_10K.csv",
        display_name="Retail Sales Performance (10,000 Records)",
        file_format="csv",
        is_sample=True,
    )
    return {"dataset": serialize_dataset(record, include_schema=True), "reused": False}


@router.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = Path(file.filename or "dataset.csv").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported types: CSV, XLSX, XLS, Parquet.",
        )

    paths = get_paths()
    safe_id = str(uuid.uuid4())
    dest = paths.datasets_dir / f"{safe_id}{ext}"
    with dest.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            out.write(chunk)

    try:
        display_name = (name or Path(filename).stem).strip()[:250] or "Uploaded Dataset"
        record = _register_ingested_dataset(
            db=db,
            user=user,
            src_path=dest,
            original_filename=filename,
            display_name=display_name,
            file_format=ext.lstrip("."),
        )
        return {"dataset": serialize_dataset(record, include_schema=True)}
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Failed to process dataset: {exc}") from exc


@router.post("/import-path")
def import_local_path(
    req: DatasetImportPathRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    src = Path(req.file_path).expanduser().resolve()
    if not src.exists() or not src.is_file():
        raise HTTPException(status_code=404, detail="Selected local file does not exist.")
    ext = src.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file format: {ext}")

    paths = get_paths()
    copied = paths.datasets_dir / f"{uuid.uuid4()}{ext}"
    shutil.copy2(src, copied)
    try:
        display_name = (req.name or src.stem).strip()[:250]
        record = _register_ingested_dataset(
            db=db,
            user=user,
            src_path=copied,
            original_filename=src.name,
            display_name=display_name,
            file_format=ext.lstrip("."),
        )
        return {"dataset": serialize_dataset(record, include_schema=True)}
    except Exception as exc:
        copied.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Failed to import dataset: {exc}") from exc


@router.get("/{dataset_id}")
def get_dataset_detail(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(dataset_id, user, db)
    return {"dataset": serialize_dataset(ds, include_schema=True)}


@router.get("/{dataset_id}/preview")
def get_dataset_preview(
    dataset_id: str,
    limit: int = 100,
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = get_owned_dataset(dataset_id, user, db)
    p = Path(ds.parquet_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Dataset storage file missing.")
    return preview_parquet(p, limit=min(max(limit, 1), 500), offset=max(offset, 0))


@router.patch("/{dataset_id}")
def rename_dataset(
    dataset_id: str,
    req: DatasetRenameRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = get_owned_dataset(dataset_id, user, db)
    ds.name = req.name.strip()
    db.commit()
    db.refresh(ds)
    return {"dataset": serialize_dataset(ds, include_schema=True)}


@router.post("/{dataset_id}/clean")
def clean_dataset(
    dataset_id: str,
    req: CleanDatasetRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = get_owned_dataset(dataset_id, user, db)
    p = Path(ds.parquet_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Dataset parquet file not found.")
    clean_parquet_dataset(
        p,
        drop_duplicates=req.drop_duplicates,
        fill_numeric_missing=req.fill_numeric_missing,
        fill_categorical_missing=req.fill_categorical_missing,
    )
    profile = profile_parquet(p, ds.table_name)
    ds.row_count = profile["row_count"]
    ds.column_count = profile["column_count"]
    ds.missing_count = profile["missing_count"]
    ds.duplicate_count = profile["duplicate_count"]
    ds.quality_score = profile["quality_score"]
    ds.schema_json = json.dumps(profile["schema"])
    ds.profile_json = json.dumps({"roles": profile["roles"]})
    db.commit()
    db.refresh(ds)
    return {"dataset": serialize_dataset(ds, include_schema=True)}


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(dataset_id, user, db)
    if ds.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the dataset owner can delete it.")
    Path(ds.parquet_path).unlink(missing_ok=True)
    if ds.source_path and get_paths().datasets_dir in Path(ds.source_path).parents:
        Path(ds.source_path).unlink(missing_ok=True)
    db.delete(ds)
    db.commit()
    return {"ok": True}
