from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.datasets import get_owned_dataset, serialize_dataset
from app.core.config import get_paths
from app.core.database import ReportRecord, User, get_db
from app.models.schemas import ReportCreateRequest, ReportRenameRequest
from app.services.analytics import compute_overview_dashboard, compute_studio_analytics
from app.services.insights import generate_insights_and_recommendations
from app.services.reporting import generate_report_file

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _serialize_report(r: ReportRecord) -> dict:
    return {
        "id": r.id,
        "dataset_id": r.dataset_id,
        "title": r.title,
        "report_format": r.report_format,
        "file_path": r.file_path,
        "file_size_bytes": r.file_size_bytes,
        "sections": json.loads(r.sections_json or "[]"),
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("")
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ReportRecord).filter(ReportRecord.user_id == user.id).order_by(ReportRecord.created_at.desc()).all()
    return {"reports": [_serialize_report(r) for r in rows]}


@router.post("/generate")
def create_report(req: ReportCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(req.dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    ds_meta = serialize_dataset(ds, include_schema=False)

    report_id = str(uuid.uuid4())
    title = (req.title or f"{ds.name} — Executive BI Report").strip()
    ext = req.report_format.lower()
    out_file = get_paths().reports_dir / f"InsightIQ_Report_{report_id[:8]}.{ext}"

    generate_report_file(
        dataset_name=ds.name,
        dataset_meta=ds_meta,
        parquet_path=Path(ds.parquet_path),
        roles=roles,
        output_path=out_file,
        report_format=ext,
        title=title,
        sections=req.sections,
    )

    rec = ReportRecord(
        id=report_id,
        user_id=user.id,
        dataset_id=ds.id,
        title=title,
        report_format=ext,
        file_path=str(out_file),
        file_size_bytes=out_file.stat().st_size if out_file.exists() else 0,
        sections_json=json.dumps(req.sections),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"report": _serialize_report(rec)}


@router.get("/{report_id}/preview")
def preview_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id, ReportRecord.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    if not rec.dataset_id:
        return {"report": _serialize_report(rec), "overview": None}
    ds = get_owned_dataset(rec.dataset_id, user, db)
    roles = json.loads(ds.profile_json or "{}").get("roles", {})
    return {
        "report": _serialize_report(rec),
        "dataset": serialize_dataset(ds, include_schema=False),
        "overview": compute_overview_dashboard(Path(ds.parquet_path), roles, ds.quality_score),
        "customers": compute_studio_analytics(Path(ds.parquet_path), roles, "customers"),
        "insights": generate_insights_and_recommendations(Path(ds.parquet_path), roles, ds.quality_score),
    }


@router.get("/{report_id}/download")
def download_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id, ReportRecord.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    p = Path(rec.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk.")
    media_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv",
    }
    safe_name = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in rec.title).strip() or "InsightIQ_Report"
    return FileResponse(
        path=str(p),
        media_type=media_map.get(rec.report_format, "application/octet-stream"),
        filename=f"{safe_name}.{rec.report_format}",
    )


@router.patch("/{report_id}")
def rename_report(
    report_id: str,
    req: ReportRenameRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id, ReportRecord.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    rec.title = req.title.strip()
    db.commit()
    db.refresh(rec)
    return {"report": _serialize_report(rec)}


@router.delete("/{report_id}")
def delete_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id, ReportRecord.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    Path(rec.file_path).unlink(missing_ok=True)
    db.delete(rec)
    db.commit()
    return {"ok": True}
