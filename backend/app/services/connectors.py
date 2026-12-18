from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from app.core.config import get_paths
from app.core.security import decrypt_secret
from app.services.duckdb_engine import write_dataframe_to_parquet


def test_database_connection(
    db_type: str,
    host: str,
    port: int,
    database_name: str,
    username: str,
    password: str | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Actively test connectivity to DuckDB, PostgreSQL, ClickHouse, Qdrant, or Redis."""
    t0 = time.perf_counter()
    extra = extra or {}

    try:
        if db_type == "duckdb":
            db_file = Path(database_name) if database_name else get_paths().duckdb_file
            con = duckdb.connect(str(db_file))
            ver = con.execute("SELECT version()").fetchone()[0]
            con.close()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": True,
                "status": "connected",
                "latency_ms": ms,
                "message": f"Embedded DuckDB {ver} ready at {db_file.name}",
                "details": {"version": ver, "path": str(db_file)},
            }

        if db_type == "postgresql":
            import psycopg2

            conn = psycopg2.connect(
                host=host,
                port=int(port or 5432),
                dbname=database_name or "postgres",
                user=username or "postgres",
                password=password or "",
                connect_timeout=4,
            )
            cur = conn.cursor()
            cur.execute("SELECT version();")
            ver = cur.fetchone()[0]
            cur.close()
            conn.close()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": True,
                "status": "connected",
                "latency_ms": ms,
                "message": f"PostgreSQL connected ({ver.split(',')[0]})",
                "details": {"version": ver},
            }

        if db_type == "clickhouse":
            import clickhouse_connect

            client = clickhouse_connect.get_client(
                host=host,
                port=int(port or 8123),
                username=username or "default",
                password=password or "",
                database=database_name or "default",
                connect_timeout=4,
            )
            ver = client.server_version
            client.close()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": True,
                "status": "connected",
                "latency_ms": ms,
                "message": f"ClickHouse v{ver} connected",
                "details": {"version": ver},
            }

        if db_type == "qdrant":
            from qdrant_client import QdrantClient

            if host in ("embedded", "local-file", ""):
                client = QdrantClient(path=str(get_paths().qdrant_dir))
                cols = client.get_collections()
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return {
                    "ok": True,
                    "status": "connected",
                    "latency_ms": ms,
                    "message": f"Embedded Qdrant vector store ready ({len(cols.collections)} collections)",
                    "details": {"collections": [c.name for c in cols.collections], "mode": "embedded"},
                }
            client = QdrantClient(host=host, port=int(port or 6333), api_key=password or None, timeout=4.0)
            cols = client.get_collections()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": True,
                "status": "connected",
                "latency_ms": ms,
                "message": f"Qdrant connected ({len(cols.collections)} collections)",
                "details": {"collections": [c.name for c in cols.collections]},
            }

        if db_type == "redis":
            import redis

            client = redis.Redis(
                host=host,
                port=int(port or 6379),
                db=int(database_name or 0) if str(database_name).isdigit() else 0,
                username=username or None,
                password=password or None,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            pong = client.ping()
            info = client.info(section="memory")
            client.close()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": bool(pong),
                "status": "connected",
                "latency_ms": ms,
                "message": f"Redis connected (used memory: {info.get('used_memory_human', 'N/A')})",
                "details": {"used_memory_human": info.get("used_memory_human")},
            }

        return {"ok": False, "status": "error", "latency_ms": None, "message": f"Unsupported database type: {db_type}"}

    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "status": "error",
            "latency_ms": ms,
            "message": str(exc),
        }


def list_remote_tables(conn_record) -> list[str]:
    password = decrypt_secret(conn_record.encrypted_password)
    if conn_record.db_type == "postgresql":
        import psycopg2

        conn = psycopg2.connect(
            host=conn_record.host,
            port=int(conn_record.port or 5432),
            dbname=conn_record.database_name or "postgres",
            user=conn_record.username or "postgres",
            password=password or "",
            connect_timeout=5,
        )
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT table_schema || '.' || table_name FROM information_schema.tables "
                "WHERE table_schema NOT IN ('pg_catalog', 'information_schema') ORDER BY 1 LIMIT 100"
            )
            return [r[0] for r in cur.fetchall()]
        finally:
            conn.close()

    if conn_record.db_type == "clickhouse":
        import clickhouse_connect

        client = clickhouse_connect.get_client(
            host=conn_record.host,
            port=int(conn_record.port or 8123),
            username=conn_record.username or "default",
            password=password or "",
            database=conn_record.database_name or "default",
            connect_timeout=5,
        )
        try:
            res = client.query("SHOW TABLES")
            return [r[0] for r in res.result_rows]
        finally:
            client.close()

    raise ValueError(f"Table listing not applicable for {conn_record.db_type}")


def import_remote_table_to_parquet(conn_record, table_ref: str, parquet_path: Path, limit: int = 100000) -> None:
    """Safely extract a remote PostgreSQL/ClickHouse table into local Parquet for DuckDB analytics."""
    import re

    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$", table_ref):
        raise ValueError("Invalid remote table name.")

    password = decrypt_secret(conn_record.encrypted_password)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    if conn_record.db_type == "postgresql":
        import psycopg2

        conn = psycopg2.connect(
            host=conn_record.host,
            port=int(conn_record.port or 5432),
            dbname=conn_record.database_name or "postgres",
            user=conn_record.username or "postgres",
            password=password or "",
            connect_timeout=6,
        )
        try:
            parts = ".".join('"' + p + '"' for p in table_ref.split("."))
            df = pd.read_sql(f"SELECT * FROM {parts} LIMIT {int(limit)}", conn)
            write_dataframe_to_parquet(df, parquet_path)
            return
        finally:
            conn.close()

    if conn_record.db_type == "clickhouse":
        import clickhouse_connect

        client = clickhouse_connect.get_client(
            host=conn_record.host,
            port=int(conn_record.port or 8123),
            username=conn_record.username or "default",
            password=password or "",
            database=conn_record.database_name or "default",
            connect_timeout=6,
        )
        try:
            quoted = '"' + table_ref.replace('"', '') + '"'
            df = client.query_df(f"SELECT * FROM {quoted} LIMIT {int(limit)}")
            write_dataframe_to_parquet(df, parquet_path)
            return
        finally:
            client.close()

    raise ValueError(f"Remote SQL import is not supported for {conn_record.db_type}")
