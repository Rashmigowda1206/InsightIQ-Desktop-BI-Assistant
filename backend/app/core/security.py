from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Iterable

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_paths


def _load_or_create_fernet_key() -> bytes:
    env_key = os.environ.get("INSIGHTIQ_FERNET_KEY", "").strip()
    if env_key:
        return env_key.encode("utf-8")
    key_file = get_paths().secret_key_file
    if key_file.exists():
        data = key_file.read_bytes().strip()
        if data:
            return data
    key = Fernet.generate_key()
    key_file.write_bytes(key)
    return key


def _load_or_create_jwt_secret() -> str:
    env_secret = os.environ.get("INSIGHTIQ_JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    jwt_file = get_paths().jwt_secret_file
    if jwt_file.exists():
        data = jwt_file.read_text(encoding="utf-8").strip()
        if data:
            return data
    secret = secrets.token_urlsafe(48)
    jwt_file.write_text(secret, encoding="utf-8")
    return secret


def get_fernet() -> Fernet:
    return Fernet(_load_or_create_fernet_key())


def encrypt_secret(plaintext: str | None) -> str | None:
    if not plaintext:
        return None
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    try:
        return get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def mask_secret(plaintext: str | None) -> str:
    if not plaintext:
        return ""
    if len(plaintext) <= 6:
        return "•" * len(plaintext)
    return f"{plaintext[:3]}{'•' * 8}{plaintext[-4:]}"


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str, mode: str = "local", expires_hours: int = 168) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "mode": mode,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, _load_or_create_jwt_secret(), algorithm="HS256")


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, _load_or_create_jwt_secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


# Strict SQL validation for LLM-generated or user analytical queries
FORBIDDEN_SQL_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "REPLACE",
    "TRUNCATE",
    "ATTACH",
    "DETACH",
    "COPY",
    "EXPORT",
    "IMPORT",
    "PRAGMA",
    "CALL",
    "EXEC",
    "EXECUTE",
    "LOAD",
    "INSTALL",
    "SET",
    "RESET",
    "VACUUM",
    "GRANT",
    "REVOKE",
    "MERGE",
    "UPSERT",
    "COMMENT",
    "CHECKPOINT",
    "USE",
    "SHOW",
    "DESCRIBE",
    "EXPLAIN",
    "ANALYZE",
    # Block DuckDB external I/O / file-read / remote extension functions
    "READ_CSV",
    "READ_CSV_AUTO",
    "READ_PARQUET",
    "READ_JSON",
    "READ_JSON_AUTO",
    "READ_TEXT",
    "READ_BLOB",
    "GLOB",
    "PARQUET_SCAN",
    "CSV_SCAN",
    "SQLITE_SCAN",
    "POSTGRES_SCAN",
    "MYSQL_SCAN",
    "ICEBERG_SCAN",
    "DELTA_SCAN",
    "HTTPFS",
    "GETENV",
    "CURRENT_SETTING",
}


class SQLValidationError(ValueError):
    """Raised when a SQL statement violates read-only sandbox rules."""


def _strip_sql_comments_and_strings(sql: str) -> tuple[str, str]:
    """Return (sql_without_comments, sql_without_strings_or_comments)."""
    # Remove /* ... */ block comments and -- ... line comments outside strings
    out_chars: list[str] = []
    out_no_str: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if not in_single and not in_double:
            if ch == "-" and nxt == "-":
                while i < n and sql[i] != "\n":
                    i += 1
                out_chars.append(" ")
                out_no_str.append(" ")
                continue
            if ch == "/" and nxt == "*":
                i += 2
                while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                    i += 1
                i += 2
                out_chars.append(" ")
                out_no_str.append(" ")
                continue
            if ch == "'":
                in_single = True
                out_chars.append(ch)
                out_no_str.append(" ")
                i += 1
                continue
            if ch == '"':
                in_double = True
                out_chars.append(ch)
                out_no_str.append(ch)
                i += 1
                continue
            out_chars.append(ch)
            out_no_str.append(ch)
            i += 1
        elif in_single:
            out_chars.append(ch)
            if ch == "'" and nxt == "'":
                out_chars.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
        else:
            out_chars.append(ch)
            out_no_str.append(ch)
            if ch == '"' and nxt == '"':
                out_chars.append(nxt)
                out_no_str.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_double = False
            i += 1

    if in_single or in_double:
        raise SQLValidationError("Unterminated SQL string or identifier quote.")
    return "".join(out_chars).strip(), "".join(out_no_str).strip()


def validate_safe_select_sql(
    sql: str,
    allowed_tables: Iterable[str],
    default_limit: int = 1000,
) -> str:
    """
    Validate that SQL is a single read-only SELECT/WITH query touching ONLY allowed tables.
    Returns normalized SQL with safe LIMIT if none present.
    """
    if not sql or not sql.strip():
        raise SQLValidationError("Empty SQL query.")

    cleaned, no_strings = _strip_sql_comments_and_strings(sql)
    # Allow a single trailing semicolon, forbid any internal semicolons (stacked statements)
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if no_strings.endswith(";"):
        no_strings = no_strings[:-1].strip()
    if ";" in no_strings:
        raise SQLValidationError("Multiple SQL statements are not permitted.")

    if not re.match(r"^(SELECT|WITH)\b", no_strings, flags=re.IGNORECASE):
        raise SQLValidationError("Only read-only SELECT queries are permitted.")

    tokens = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", no_strings.upper()))
    blocked = tokens.intersection(FORBIDDEN_SQL_KEYWORDS)
    if blocked:
        raise SQLValidationError(f"Disallowed SQL operation(s): {', '.join(sorted(blocked))}")

    # Collect CTE names defined in WITH clauses so they aren't mistaken for unauthorized tables
    cte_names = {
        m.group(1).lower()
        for m in re.finditer(r"(?:\bWITH\b|,)\s*\"?([A-Za-z_][A-Za-z0-9_]*)\"?\s+AS\s*\(", no_strings, flags=re.IGNORECASE)
    }
    allowed_lower = {t.lower() for t in allowed_tables} | cte_names

    # Check FROM / JOIN referenced table identifiers (when not subquery '(' or function)
    for m in re.finditer(r"\b(?:FROM|JOIN)\s+([^\s,(;]+)", no_strings, flags=re.IGNORECASE):
        raw_ident = m.group(1).strip().strip('"').strip("'")
        # Reject schema-qualified external catalogs like main.evil or system.tables
        if "." in raw_ident:
            parts = [p.strip('"').lower() for p in raw_ident.split(".")]
            if len(parts) != 2 or parts[0] not in ("main", "temp") or parts[1] not in allowed_lower:
                raise SQLValidationError(f"Unauthorized table reference: {raw_ident}")
        else:
            if raw_ident.lower() not in allowed_lower:
                raise SQLValidationError(f"Unauthorized table reference: {raw_ident}")

    # Enforce row limit if not already bounded
    if not re.search(r"\bLIMIT\s+\d+\b", no_strings, flags=re.IGNORECASE):
        cleaned = f"{cleaned} LIMIT {int(default_limit)}"
    return cleaned
