from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import ensure_user_defaults, get_current_user, get_or_create_local_user
from app.core.database import User, get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.schemas import (
    LocalModeRequest,
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "workspace_name": user.workspace_name,
        "mode": user.mode,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/local")
def enter_local_mode(req: LocalModeRequest | None = None, db: Session = Depends(get_db)):
    user = get_or_create_local_user(db)
    if req and req.full_name and user.full_name == "Local Analyst" and req.full_name != "Local Analyst":
        user.full_name = req.full_name
        user.workspace_name = req.workspace_name
        db.commit()
        db.refresh(user)
    token = create_access_token(user.id, user.email, mode="local")
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    user = User(
        email=email,
        full_name=req.full_name.strip(),
        password_hash=hash_password(req.password),
        workspace_name=req.workspace_name.strip(),
        mode=req.mode,
        role="owner",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    ensure_user_defaults(db, user)
    token = create_access_token(user.id, user.email, mode=user.mode)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    ensure_user_defaults(db, user)
    token = create_access_token(user.id, user.email, mode=user.mode)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": _serialize_user(user)}


@router.patch("/profile")
def update_profile(req: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if req.full_name is not None:
        user.full_name = req.full_name.strip()
    if req.workspace_name is not None:
        user.workspace_name = req.workspace_name.strip()
    if req.mode is not None:
        user.mode = req.mode
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}


@router.post("/password")
def change_password(req: PasswordChangeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.mode == "local" and user.email.endswith("@insightiq.desktop"):
        # Local quick-start profile may set a custom password anytime
        user.password_hash = hash_password(req.new_password)
        db.commit()
        return {"ok": True, "message": "Password updated."}
    if not verify_password(req.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(req.new_password)
    db.commit()
    return {"ok": True, "message": "Password updated successfully."}
