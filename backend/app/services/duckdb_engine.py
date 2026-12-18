from __future__ import annotations

import math
import re
import threading
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from app.core.security import SQLValidationError, validate_safe_select_sql


def _sql_literal_path(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def _q_ident(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def write_dataframe_to_parquet(df: pd.DataFrame, parquet_path: Path) -> None:
    """Persist a Pandas DataFrame as a ZSTD-compressed Parquet file using DuckDB."""
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = parquet_path.with_suffix(".tmp.parquet")
    con = duckdb.connect(":memory:")
    try:
        con.register("input_df", df)
        con.execute(f"COPY input_df TO {_sql_literal_path(tmp_path)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    finally:
        con.close()
    tmp_path.replace(parquet_path)


def _sanitize_col(name: str, idx: int) -> str:
    clean = re.sub(r"[^A-Za-z0-9_]+", "_", str(name).strip()).strip("_")
    return clean or f"col_{idx}"


def _classify_dtype(duck_type: str) -> str:
    t = duck_type.upper()
    if any(k in t for k in ("INT", "BIGINT", "SMALLINT", "TINYINT", "HUGEINT")):
        return "integer"
    if any(k in t for k in ("DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "REAL")):
        return "float"
    if any(k in t for k in ("DATE", "TIMESTAMP", "TIME")):
        return "date"
    if "BOOL" in t:
        return "boolean"
    return "string"


def detect_business_roles(columns: list[dict[str, Any]]) -> dict[str, str | None]:
    """Heuristically identify semantic BI roles across arbitrary schemas."""
    roles: dict[str, str | None] = {
        "date_col": None,
        "revenue_col": None,
        "profit_col": None,
        "cost_col": None,
        "quantity_col": None,
        "unit_price_col": None,
        "product_col": None,
        "category_col": None,
        "region_col": None,
        "customer_col": None,
        "order_col": None,
        "payment_col": None,
    }

    def match_first(candidates: list[str], allowed_types: set[str] | None = None) -> str | None:
        # Pass 1: exact normalized match
        for cand in candidates:
            for col in columns:
                if allowed_types and col["semantic_type"] not in allowed_types:
                    continue
                if col["name"].lower() == cand:
                    return col["name"]
        # Pass 2: substring match
        for cand in candidates:
            for col in columns:
                if allowed_types and col["semantic_type"] not in allowed_types:
                    continue
                if cand in col["name"].lower():
                    return col["name"]
        return None

    num_types = {"integer", "float"}
    roles["date_col"] = match_first(
        ["order_date", "sale_date", "transaction_date", "date", "created_at", "timestamp", "month", "period"],
        {"date", "string"},
    )
    # Prefer actual date-typed columns if substring matched string
    date_typed = [c["name"] for c in columns if c["semantic_type"] == "date"]
    if date_typed and (not roles["date_col"] or all(c["name"] != roles["date_col"] or c["semantic_type"] != "date" for c in columns)):
        for c in date_typed:
            if "date" in c.lower() or "time" in c.lower():
                roles["date_col"] = c
                break
        if not roles["date_col"]:
            roles["date_col"] = date_typed[0]

    roles["revenue_col"] = match_first(
        ["sales", "revenue", "total_sales", "total_revenue", "amount", "total_amount", "gross_sales", "value", "total"],
        num_types,
    )
    roles["profit_col"] = match_first(["profit", "net_profit", "gross_profit", "margin", "earnings"], num_types)
    roles["cost_col"] = match_first(["cost", "cogs", "total_cost", "expense", "unit_cost"], num_types)
    roles["quantity_col"] = match_first(["quantity", "qty", "units", "units_sold", "volume", "count"], num_types)
    roles["unit_price_col"] = match_first(["unit_price", "price", "rate"], num_types)
    roles["product_col"] = match_first(["product_name", "product", "item_name", "item", "sku", "service"], {"string"})
    roles["category_col"] = match_first(["category", "product_category", "department", "segment", "type", "group"], {"string"})
    roles["region_col"] = match_first(["region", "territory", "country", "state", "city", "location", "market", "area"], {"string"})
    roles["customer_col"] = match_first(["customer_id", "customer_name", "customer", "client_id", "client", "account", "buyer"], {"string", "integer"})
    roles["order_col"] = match_first(["order_id", "invoice_id", "transaction_id", "order_no", "receipt_id"], {"string", "integer"})
    roles["payment_col"] = match_first(["payment_method", "payment_type", "payment", "channel"], {"string"})

    # Fallbacks for generic numerical/categorical schemas
    if not roles["revenue_col"]:
        nums = [c["name"] for c in columns if c["semantic_type"] in num_types and c["name"] not in (roles["quantity_col"], roles["customer_col"], roles["order_col"])]
        if nums:
            roles["revenue_col"] = nums[0]
    if not roles["category_col"]:
        cats = [c["name"] for c in columns if c["semantic_type"] == "string" and 2 <= c.get("unique_count", 0) <= 40]
        if cats:
            roles["category_col"] = cats[0]

    return roles


def ingest_file_to_parquet(src_path: Path, parquet_path: Path, file_format: str) -> None:
    """Convert CSV, XLSX, XLS, or Parquet into a normalized ZSTD Parquet file for fast DuckDB analytics."""
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    fmt = file_format.lower().lstrip(".")

    if fmt == "parquet":
        con = duckdb.connect(":memory:")
        try:
            con.execute(
                f"COPY (SELECT * FROM read_parquet({_sql_literal_path(src_path)})) "
                f"TO {_sql_literal_path(parquet_path)} (FORMAT PARQUET, COMPRESSION ZSTD)"
            )
        finally:
            con.close()
        return

    if fmt == "csv":
        con = duckdb.connect(":memory:")
        try:
            con.execute(
                f"COPY (SELECT * FROM read_csv_auto({_sql_literal_path(src_path)}, header=true, normalize_names=false, sample_size=20480)) "
                f"TO {_sql_literal_path(parquet_path)} (FORMAT PARQUET, COMPRESSION ZSTD)"
            )
            return
        except Exception:
            pass
        finally:
            con.close()

        # Fallback via pandas for exotic encodings or malformed quotes
        df = None
        for enc in ("utf-8", "utf-8-sig", "cp1252", "latin1"):
            try:
                df = pd.read_csv(src_path, encoding=enc)
                break
            except Exception:
                continue
        if df is None:
            raise ValueError("Unable to parse CSV file with supported encodings.")
    elif fmt in ("xlsx", "xls"):
        engine = "openpyxl" if fmt == "xlsx" else "xlrd"
        df = pd.read_excel(src_path, engine=engine)
    else:
        raise ValueError(f"Unsupported file format: {fmt}")

    # Normalize column names safely and parse date-like columns
    seen: set[str] = set()
    new_cols: list[str] = []
    for idx, c in enumerate(df.columns):
        base = _sanitize_col(str(c), idx)
        candidate = base
        suffix = 1
        while candidate.lower() in seen:
            suffix += 1
            candidate = f"{base}_{suffix}"
        seen.add(candidate.lower())
        new_cols.append(candidate)
    df.columns = new_cols

    for col in df.columns:
        if df[col].dtype == object and ("date" in col.lower() or "time" in col.lower()):
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().mean() > 0.7:
                df[col] = parsed.dt.date

    write_dataframe_to_parquet(df, parquet_path)


def profile_parquet(parquet_path: Path, table_name: str) -> dict[str, Any]:
    """Compute full schema, data quality metrics, descriptive stats, and semantic roles via DuckDB."""
    con = duckdb.connect(":memory:")
    q_table = _q_ident(table_name)
    try:
        con.execute(f"CREATE VIEW {q_table} AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        row_count = int(con.execute(f"SELECT COUNT(*) FROM {q_table}").fetchone()[0])
        desc_rows = con.execute(f"DESCRIBE {q_table}").fetchall()
        column_count = len(desc_rows)

        # Duplicate check across entire row
        if row_count > 0 and column_count > 0:
            distinct_count = int(con.execute(f'SELECT COUNT(*) FROM (SELECT DISTINCT * FROM "{table_name}")').fetchone()[0])
            duplicate_count = max(0, row_count - distinct_count)
        else:
            duplicate_count = 0

        schema_info: list[dict[str, Any]] = []
        total_missing = 0

        for col_name, col_type, null_flag, *_ in desc_rows:
            sem_type = _classify_dtype(str(col_type))
            q_col = '"' + col_name.replace('"', '""') + '"'

            if sem_type == "string":
                missing_sql = f'SELECT COUNT(*) FROM "{table_name}" WHERE {q_col} IS NULL OR TRIM(CAST({q_col} AS VARCHAR)) = \'\''
            else:
                missing_sql = f'SELECT COUNT(*) FROM "{table_name}" WHERE {q_col} IS NULL'
            missing = int(con.execute(missing_sql).fetchone()[0])
            total_missing += missing

            unique_count = int(con.execute(f'SELECT COUNT(DISTINCT {q_col}) FROM "{table_name}" WHERE {q_col} IS NOT NULL').fetchone()[0])

            samples_raw = con.execute(
                f'SELECT DISTINCT CAST({q_col} AS VARCHAR) FROM "{table_name}" WHERE {q_col} IS NOT NULL LIMIT 5'
            ).fetchall()
            samples = [r[0] for r in samples_raw]

            col_entry: dict[str, Any] = {
                "name": col_name,
                "duckdb_type": str(col_type),
                "semantic_type": sem_type,
                "missing": missing,
                "missing_pct": round((missing / row_count * 100.0), 2) if row_count else 0.0,
                "unique_count": unique_count,
                "samples": samples,
            }

            if sem_type in ("integer", "float") and row_count > 0:
                stats = con.execute(
                    f'SELECT MIN({q_col}), MAX({q_col}), AVG({q_col}), STDDEV_SAMP({q_col}), SUM({q_col}) FROM "{table_name}"'
                ).fetchone()
                col_entry["stats"] = {
                    "min": None if stats[0] is None else round(float(stats[0]), 4),
                    "max": None if stats[1] is None else round(float(stats[1]), 4),
                    "mean": None if stats[2] is None else round(float(stats[2]), 4),
                    "std": None if stats[3] is None else round(float(stats[3]), 4),
                    "sum": None if stats[4] is None else round(float(stats[4]), 4),
                }
            elif sem_type == "date" and row_count > 0:
                dstats = con.execute(
                    f'SELECT MIN(CAST({q_col} AS VARCHAR)), MAX(CAST({q_col} AS VARCHAR)) FROM "{table_name}"'
                ).fetchone()
                col_entry["stats"] = {"min": dstats[0], "max": dstats[1]}
            elif sem_type == "string" and row_count > 0:
                top_vals = con.execute(
                    f'SELECT CAST({q_col} AS VARCHAR) AS val, COUNT(*) AS cnt FROM "{table_name}" '
                    f'WHERE {q_col} IS NOT NULL AND TRIM(CAST({q_col} AS VARCHAR)) != \'\' '
                    f'GROUP BY 1 ORDER BY cnt DESC LIMIT 6'
                ).fetchall()
                col_entry["top_values"] = [{"value": r[0], "count": int(r[1])} for r in top_vals]

            schema_info.append(col_entry)

        total_cells = max(row_count * max(column_count, 1), 1)
        penalty_cells = total_missing + duplicate_count * max(column_count, 1)
        quality_score = round(max(0.0, min(100.0, 100.0 * (1.0 - penalty_cells / total_cells))), 2)

        roles = detect_business_roles(schema_info)
        return {
            "row_count": row_count,
            "column_count": column_count,
            "missing_count": total_missing,
            "duplicate_count": duplicate_count,
            "quality_score": quality_score,
            "schema": schema_info,
            "roles": roles,
        }
    finally:
        con.close()


def clean_parquet_dataset(
    parquet_path: Path,
    drop_duplicates: bool = True,
    fill_numeric_missing: str = "none",
    fill_categorical_missing: str = "none",
) -> None:
    """Apply user-approved data cleaning operations to the dataset's Parquet store using DuckDB."""
    tmp_path = parquet_path.with_suffix(".cleaned.parquet")
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE VIEW raw_ds AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        desc_rows = con.execute("DESCRIBE raw_ds").fetchall()

        select_exprs: list[str] = []
        for col_name, col_type, *_ in desc_rows:
            q_col = _q_ident(col_name)
            sem_type = _classify_dtype(str(col_type))
            expr = q_col

            if sem_type in ("integer", "float"):
                if fill_numeric_missing == "median":
                    med = con.execute(f"SELECT MEDIAN({q_col}) FROM raw_ds WHERE {q_col} IS NOT NULL").fetchone()[0]
                    if med is not None:
                        fill_val = int(round(float(med))) if sem_type == "integer" else float(med)
                        expr = f"CAST(COALESCE({q_col}, {fill_val}) AS {col_type}) AS {q_col}"
                elif fill_numeric_missing == "zero":
                    expr = f"CAST(COALESCE({q_col}, 0) AS {col_type}) AS {q_col}"
            elif sem_type == "string" and fill_categorical_missing == "unknown":
                expr = (
                    f"CASE WHEN {q_col} IS NULL OR TRIM(CAST({q_col} AS VARCHAR)) = '' "
                    f"THEN 'Unknown' ELSE CAST({q_col} AS VARCHAR) END AS {q_col}"
                )

            select_exprs.append(expr)

        distinct_kw = "DISTINCT " if drop_duplicates else ""
        cols_sql = ", ".join(select_exprs) if select_exprs else "*"
        con.execute(
            f"COPY (SELECT {distinct_kw}{cols_sql} FROM raw_ds) "
            f"TO {_sql_literal_path(tmp_path)} (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    finally:
        con.close()

    tmp_path.replace(parquet_path)


def preview_parquet(parquet_path: Path, limit: int = 100, offset: int = 0) -> dict[str, Any]:
    con = duckdb.connect(":memory:")
    try:
        cur = con.execute(
            f"SELECT * FROM read_parquet({_sql_literal_path(parquet_path)}) LIMIT ? OFFSET ?",
            [int(limit), int(offset)],
        )
        cols = [d[0] for d in cur.description]
        rows = []
        for r in cur.fetchall():
            rows.append([_json_safe(v) for v in r])
        return {"columns": cols, "rows": rows}
    finally:
        con.close()


def _json_safe(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    if isinstance(val, (int, float, str, bool)):
        return val
    return str(val)


def execute_safe_query(
    parquet_path: Path,
    table_name: str,
    sql: str,
    timeout_seconds: float = 10.0,
    default_limit: int = 500,
) -> dict[str, Any]:
    """
    Validate and execute a strictly read-only SELECT query inside an isolated DuckDB sandbox
    with external access disabled and query timeout enforced.
    """
    safe_sql = validate_safe_select_sql(sql, allowed_tables=[table_name], default_limit=default_limit)

    con = duckdb.connect(":memory:")
    q_table = _q_ident(table_name)
    timer: threading.Timer | None = None
    t0 = time.perf_counter()
    try:
        con.execute(f"CREATE TABLE {q_table} AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")

        def _timeout_abort():
            try:
                con.interrupt()
            except Exception:
                pass

        timer = threading.Timer(timeout_seconds, _timeout_abort)
        timer.daemon = True
        timer.start()

        cur = con.execute(safe_sql)
        cols = [d[0] for d in cur.description]
        raw_rows = cur.fetchall()
        rows = [{cols[i]: _json_safe(row[i]) for i in range(len(cols))} for row in raw_rows]
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "sql": safe_sql,
            "columns": cols,
            "rows": rows,
            "row_count": len(rows),
            "execution_ms": elapsed_ms,
        }
    except SQLValidationError:
        raise
    except Exception as exc:
        raise ValueError(f"Query execution error: {exc}") from exc
    finally:
        if timer is not None:
            timer.cancel()
        con.close()
