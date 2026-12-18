from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import ensure_user_defaults, get_current_user
from app.api.routes.datasets import serialize_dataset
from app.core.config import get_paths
from app.core.database import ConnectionLog, DatabaseConnection, DatasetRecord, User, get_db
from app.core.security import decrypt_secret, encrypt_secret
from app.models.schemas import ConnectionCreateRequest, ConnectionUpdateRequest
from app.services.connectors import (
    import_remote_table_to_parquet,
    list_remote_tables,
    test_database_connection,
)
from app.services.duckdb_engine import profile_parquet

router = APIRouter(prefix="/api/connections", tags=["connections"])


class RemoteImportRequest(BaseModel):
    table_name: str
    dataset_name: str | None = None


def _serialize_conn(c: DatabaseConnection) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "db_type": c.db_type,
        "host": c.host,
        "port": c.port,
        "database_name": c.database_name,
        "username": c.username,
        "has_password": bool(c.encrypted_password),
        "extra": json.loads(c.extra_json or "{}"),
        "status": c.status,
        "last_tested_at": c.last_tested_at.isoformat() if c.last_tested_at else None,
        "last_message": c.last_message,
        "latency_ms": c.latency_ms,
    }


def _log_conn(db: Session, user_id: str, conn_id: str | None, level: str, message: str) -> None:
    db.add(ConnectionLog(user_id=user_id, connection_id=conn_id, level=level, message=message))


@router.get("")
def list_connections(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_user_defaults(db, user)
    rows = (
        db.query(DatabaseConnection)
        .filter(DatabaseConnection.user_id == user.id)
        .order_by(DatabaseConnection.created_at.asc())
        .all()
    )
    return {"connections": [_serialize_conn(r) for r in rows]}


@router.get("/logs")
def get_connection_logs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = (
        db.query(ConnectionLog)
        .filter(ConnectionLog.user_id == user.id)
        .order_by(ConnectionLog.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "logs": [
            {
                "id": l.id,
                "connection_id": l.connection_id,
                "level": l.level,
                "message": l.message,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ]
    }


@router.post("")
def create_connection(req: ConnectionCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = DatabaseConnection(
        user_id=user.id,
        name=req.name.strip(),
        db_type=req.db_type,
        host=req.host.strip(),
        port=req.port,
        database_name=req.database_name.strip(),
        username=req.username.strip(),
        encrypted_password=encrypt_secret(req.password),
        extra_json=json.dumps(req.extra),
        status="unconfigured",
        last_message="Connection saved. Click Test Connection to verify.",
    )
    db.add(conn)
    db.flush()
    _log_conn(db, user.id, conn.id, "info", f"Created {req.db_type} connection '{conn.name}'.")
    db.commit()
    db.refresh(conn)
    return {"connection": _serialize_conn(conn)}


@router.patch("/{conn_id}")
def update_connection(
    conn_id: str,
    req: ConnectionUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = db.query(DatabaseConnection).filter(DatabaseConnection.id == conn_id, DatabaseConnection.user_id == user.id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found.")
    if req.name is not None:
        conn.name = req.name.strip()
    if req.host is not None:
        conn.host = req.host.strip()
    if req.port is not None:
        conn.port = req.port
    if req.database_name is not None:
        conn.database_name = req.database_name.strip()
    if req.username is not None:
        conn.username = req.username.strip()
    if req.password is not None and req.password != "":
        conn.encrypted_password = encrypt_secret(req.password)
    if req.extra is not None:
        conn.extra_json = json.dumps(req.extra)
    _log_conn(db, user.id, conn.id, "info", f"Updated {conn.db_type} connection '{conn.name}'.")
    db.commit()
    db.refresh(conn)
    return {"connection": _serialize_conn(conn)}


@router.post("/{conn_id}/test")
def test_connection(conn_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = db.query(DatabaseConnection).filter(DatabaseConnection.id == conn_id, DatabaseConnection.user_id == user.id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found.")

    pwd = decrypt_secret(conn.encrypted_password)
    res = test_database_connection(
        db_type=conn.db_type,
        host=conn.host,
        port=conn.port,
        database_name=conn.database_name,
        username=conn.username,
        password=pwd,
        extra=json.loads(conn.extra_json or "{}"),
    )
    conn.status = res["status"]
    conn.latency_ms = res.get("latency_ms")
    conn.last_message = res.get("message")
    conn.last_tested_at = datetime.now(timezone.utc)
    _log_conn(
        db,
        user.id,
        conn.id,
        "info" if res["ok"] else "error",
        f"[{conn.name}] {res.get('message')}",
    )
    db.commit()
    db.refresh(conn)
    return {"result": res, "connection": _serialize_conn(conn)}


@router.get("/{conn_id}/tables")
def get_tables(conn_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = db.query(DatabaseConnection).filter(DatabaseConnection.id == conn_id, DatabaseConnection.user_id == user.id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found.")
    try:
        tables = list_remote_tables(conn)
        return {"tables": tables}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{conn_id}/import-table")
def import_table(
    conn_id: str,
    req: RemoteImportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = db.query(DatabaseConnection).filter(DatabaseConnection.id == conn_id, DatabaseConnection.user_id == user.id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found.")
    ds_id = str(uuid.uuid4())
    table_name = f"ds_{ds_id.replace('-', '')[:12]}"
    parquet_path = get_paths().parquet_dir / f"{ds_id}.parquet"
    try:
        import_remote_table_to_parquet(conn, req.table_name, parquet_path)
        profile = profile_parquet(parquet_path, table_name)
        record = DatasetRecord(
            id=ds_id,
            user_id=user.id,
            name=(req.dataset_name or f"{conn.name}: {req.table_name}").strip(),
            original_filename=f"{req.table_name}.parquet",
            file_format="parquet",
            source_path=f"{conn.db_type}://{conn.host}:{conn.port}/{req.table_name}",
            parquet_path=str(parquet_path),
            table_name=table_name,
            row_count=profile["row_count"],
            column_count=profile["column_count"],
            missing_count=profile["missing_count"],
            duplicate_count=profile["duplicate_count"],
            quality_score=profile["quality_score"],
            file_size_bytes=parquet_path.stat().st_size if parquet_path.exists() else 0,
            schema_json=json.dumps(profile["schema"]),
            profile_json=json.dumps({"roles": profile["roles"]}),
        )
        db.add(record)
        _log_conn(db, user.id, conn.id, "info", f"Imported table '{req.table_name}' ({profile['row_count']} rows).")
        db.commit()
        db.refresh(record)
        return {"dataset": serialize_dataset(record, include_schema=True)}
    except Exception as exc:
        parquet_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Failed to import remote table: {exc}") from exc


@router.delete("/{conn_id}")
def delete_connection(conn_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = db.query(DatabaseConnection).filter(DatabaseConnection.id == conn_id, DatabaseConnection.user_id == user.id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found.")
    db.delete(conn)
    db.commit()
    return {"ok": True}
