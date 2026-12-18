from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(default="Analyst", min_length=1, max_length=128)
    workspace_name: str = Field(default="Business Workspace", min_length=1, max_length=128)
    mode: Literal["local", "cloud"] = "local"


class LoginRequest(BaseModel):
    email: str
    password: str


class LocalModeRequest(BaseModel):
    full_name: str = "Local Analyst"
    workspace_name: str = "Local Desktop Workspace"


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = None
    workspace_name: str | None = None
    mode: Literal["local", "cloud"] | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class DatasetRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class DatasetImportPathRequest(BaseModel):
    file_path: str
    name: str | None = None


class CleanDatasetRequest(BaseModel):
    drop_duplicates: bool = True
    fill_numeric_missing: Literal["none", "median", "zero"] = "none"
    fill_categorical_missing: Literal["none", "unknown"] = "none"


class AskQuestionRequest(BaseModel):
    dataset_id: str
    question: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None
    execute_sql: bool = True


class SaveQueryRequest(BaseModel):
    dataset_id: str | None = None
    title: str = Field(..., min_length=1, max_length=255)
    question: str = Field(..., min_length=1, max_length=4000)
    sql_query: str | None = None


class ExecuteSqlRequest(BaseModel):
    dataset_id: str
    sql: str = Field(..., min_length=1, max_length=8000)


class ForecastRequest(BaseModel):
    dataset_id: str
    target: Literal["revenue", "sales", "quantity", "profit", "orders", "customers"] = "revenue"
    horizon_days: Literal[7, 30, 90] = 30
    model_type: Literal["auto", "linear", "random_forest", "ridge_trend"] = "auto"


class ConnectionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    db_type: Literal["postgresql", "clickhouse", "qdrant", "duckdb", "redis"]
    host: str = "localhost"
    port: int = 5432
    database_name: str = ""
    username: str = ""
    password: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ConnectionUpdateRequest(BaseModel):
    name: str | None = None
    host: str | None = None
    port: int | None = None
    database_name: str | None = None
    username: str | None = None
    password: str | None = None
    extra: dict[str, Any] | None = None


class ReportCreateRequest(BaseModel):
    dataset_id: str
    title: str | None = None
    report_format: Literal["pdf", "xlsx", "csv"] = "pdf"
    sections: list[str] = Field(
        default_factory=lambda: [
            "Business Overview",
            "Dataset Summary",
            "Revenue Analysis",
            "Sales Performance",
            "Customer Analysis",
            "Product Performance",
            "Regional Analysis",
            "AI Insights",
            "Recommendations",
            "Charts and Graphs",
        ]
    )


class ReportRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class SettingsUpdateRequest(BaseModel):
    theme: Literal["dark", "light"] | None = None
    accent_color: str | None = None
    font_preference: str | None = None
    language: str | None = None
    currency: str | None = None
    ai_provider: Literal["gemini", "openai", "ollama", "local"] | None = None
    ai_model: str | None = None
    api_key: str | None = None
    clear_api_key: bool = False
    ai_endpoint: str | None = None
    ai_detail_level: Literal["concise", "executive", "technical"] | None = None
    local_only_privacy: bool | None = None
    notifications_enabled: bool | None = None
    default_import_dir: str | None = None
