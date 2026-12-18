from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_paths


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False, default="InsightIQ Analyst")
    password_hash = Column(String(255), nullable=False)
    mode = Column(String(32), nullable=False, default="local")  # local | cloud
    workspace_name = Column(String(255), nullable=False, default="Personal Workspace")
    role = Column(String(32), nullable=False, default="owner")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DatasetRecord(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_format = Column(String(32), nullable=False)
    source_path = Column(Text, nullable=False)
    parquet_path = Column(Text, nullable=False)
    table_name = Column(String(128), nullable=False, unique=True)
    row_count = Column(Integer, nullable=False, default=0)
    column_count = Column(Integer, nullable=False, default=0)
    missing_count = Column(Integer, nullable=False, default=0)
    duplicate_count = Column(Integer, nullable=False, default=0)
    quality_score = Column(Float, nullable=False, default=100.0)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    schema_json = Column(Text, nullable=False, default="[]")
    profile_json = Column(Text, nullable=False, default="{}")
    is_sample = Column(Boolean, nullable=False, default=False)
    is_shared = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False, default="New Analysis")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    sql_query = Column(Text, nullable=True)
    chart_spec_json = Column(Text, nullable=True)
    data_preview_json = Column(Text, nullable=True)
    insights_json = Column(Text, nullable=True)
    error_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SavedQuery(Base):
    __tablename__ = "saved_queries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    question = Column(Text, nullable=False)
    sql_query = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class DatabaseConnection(Base):
    __tablename__ = "database_connections"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    db_type = Column(String(32), nullable=False)  # postgresql | clickhouse | qdrant | duckdb | redis
    host = Column(String(255), nullable=False, default="localhost")
    port = Column(Integer, nullable=False, default=5432)
    database_name = Column(String(128), nullable=False, default="")
    username = Column(String(128), nullable=False, default="")
    encrypted_password = Column(Text, nullable=True)
    extra_json = Column(Text, nullable=False, default="{}")
    status = Column(String(32), nullable=False, default="unconfigured")
    last_tested_at = Column(DateTime(timezone=True), nullable=True)
    last_message = Column(Text, nullable=True)
    latency_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ConnectionLog(Base):
    __tablename__ = "connection_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connection_id = Column(String(36), ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(String(16), nullable=False, default="info")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ReportRecord(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    report_format = Column(String(16), nullable=False)  # pdf | xlsx | csv
    file_path = Column(Text, nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    sections_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    theme = Column(String(16), nullable=False, default="dark")
    accent_color = Column(String(32), nullable=False, default="#8B5CF6")
    font_preference = Column(String(32), nullable=False, default="Inter / Manrope")
    language = Column(String(32), nullable=False, default="English")
    currency = Column(String(16), nullable=False, default="USD")
    ai_provider = Column(String(32), nullable=False, default="gemini")  # gemini | openai | ollama | local
    ai_model = Column(String(128), nullable=False, default="gemini-2.5-flash")
    encrypted_api_key = Column(Text, nullable=True)
    ai_endpoint = Column(String(255), nullable=True)
    ai_detail_level = Column(String(32), nullable=False, default="executive")
    local_only_privacy = Column(Boolean, nullable=False, default=True)
    notifications_enabled = Column(Boolean, nullable=False, default=True)
    default_import_dir = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


_engine = None
_SessionLocal = None


def init_db(db_url: str | None = None):
    global _engine, _SessionLocal
    if db_url is None:
        db_file = get_paths().meta_db_file
        db_url = f"sqlite:///{db_file.as_posix()}"
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    _engine = create_engine(db_url, connect_args=connect_args, future=True)
    _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=_engine)
    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        init_db()
    return _SessionLocal


def dispose_db() -> None:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
    _SessionLocal = None


def get_db() -> Generator[Session, None, None]:
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
