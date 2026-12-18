from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import DatabaseConnection, User, UserSettings, get_db
from app.core.security import decode_access_token, hash_password


LOCAL_DEFAULT_EMAIL = "local@insightiq.desktop"


def ensure_user_defaults(db: Session, user: User) -> None:
    """Ensure default user settings and embedded local DB connections (DuckDB & Qdrant) exist."""
    settings = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    if not settings:
        settings = UserSettings(user_id=user.id)
        db.add(settings)

    existing_types = {
        c.db_type for c in db.query(DatabaseConnection).filter(DatabaseConnection.user_id == user.id).all()
    }
    defaults = [
        ("Local Analytical Engine (DuckDB)", "duckdb", "embedded", 0, "insightiq.duckdb", "", "connected", "Embedded local Parquet/SQL engine ready"),
        ("Local Vector Memory (Qdrant)", "qdrant", "embedded", 6333, "qdrant_local", "", "connected", "Embedded Qdrant local context directory ready"),
        ("PostgreSQL Metadata & Warehouse", "postgresql", "localhost", 5432, "insightiq", "postgres", "unconfigured", "Optional remote or local PostgreSQL service"),
        ("ClickHouse Analytical Cluster", "clickhouse", "localhost", 8123, "default", "default", "unconfigured", "Optional ClickHouse high-scale OLAP engine"),
        ("Redis Cache Layer", "redis", "localhost", 6379, "0", "", "unconfigured", "Optional Redis response & query cache"),
    ]
    for name, db_type, host, port, db_name, username, st, msg in defaults:
        if db_type not in existing_types:
            db.add(
                DatabaseConnection(
                    user_id=user.id,
                    name=name,
                    db_type=db_type,
                    host=host,
                    port=port,
                    database_name=db_name,
                    username=username,
                    status=st,
                    last_message=msg,
                )
            )
    db.commit()


def get_or_create_local_user(db: Session) -> User:
    user = db.query(User).filter(User.email == LOCAL_DEFAULT_EMAIL).first()
    if not user:
        user = User(
            email=LOCAL_DEFAULT_EMAIL,
            full_name="Local Analyst",
            password_hash=hash_password("local-desktop-mode"),
            mode="local",
            workspace_name="Local Desktop Workspace",
            role="owner",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    ensure_user_defaults(db, user)
    return user


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session token.")
    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found.")
    return user
