from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import ensure_user_defaults, get_current_user
from app.core.config import APP_VERSION, get_paths
from app.core.database import ChatMessage, Conversation, DatasetRecord, ReportRecord, User, UserSettings, get_db
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models.schemas import SettingsUpdateRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _serialize_settings(s: UserSettings) -> dict:
    raw_key = decrypt_secret(s.encrypted_api_key)
    return {
        "theme": s.theme,
        "accent_color": s.accent_color,
        "font_preference": s.font_preference,
        "language": s.language,
        "currency": s.currency,
        "ai_provider": s.ai_provider,
        "ai_model": s.ai_model,
        "has_api_key": bool(raw_key),
        "api_key_masked": mask_secret(raw_key),
        "ai_endpoint": s.ai_endpoint or "",
        "ai_detail_level": s.ai_detail_level,
        "local_only_privacy": s.local_only_privacy,
        "notifications_enabled": s.notifications_enabled,
        "default_import_dir": s.default_import_dir or "",
        "app_version": APP_VERSION,
        "data_dir": str(get_paths().root),
    }


@router.get("")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_user_defaults(db, user)
    s = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    return {"settings": _serialize_settings(s)}


@router.put("")
def update_settings(req: SettingsUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_user_defaults(db, user)
    s = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()

    for field in (
        "theme",
        "accent_color",
        "font_preference",
        "language",
        "currency",
        "ai_provider",
        "ai_model",
        "ai_endpoint",
        "ai_detail_level",
        "local_only_privacy",
        "notifications_enabled",
        "default_import_dir",
    ):
        val = getattr(req, field)
        if val is not None:
            setattr(s, field, val)

    if req.clear_api_key:
        s.encrypted_api_key = None
    elif req.api_key is not None and req.api_key.strip():
        s.encrypted_api_key = encrypt_secret(req.api_key.strip())

    db.commit()
    db.refresh(s)
    return {"settings": _serialize_settings(s)}


@router.post("/clear-data")
def clear_workspace_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Remove reports, conversations, and datasets owned by this user cleanly
    for rep in db.query(ReportRecord).filter(ReportRecord.user_id == user.id).all():
        Path(rep.file_path).unlink(missing_ok=True)
        db.delete(rep)

    for ds in db.query(DatasetRecord).filter(DatasetRecord.user_id == user.id).all():
        Path(ds.parquet_path).unlink(missing_ok=True)
        db.delete(ds)

    for conv in db.query(Conversation).filter(Conversation.user_id == user.id).all():
        db.query(ChatMessage).filter(ChatMessage.conversation_id == conv.id).delete()
        db.delete(conv)

    db.commit()
    return {"ok": True, "message": "Workspace datasets, reports, and chat history cleared."}
