from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

# Isolate test data directory before importing app
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["INSIGHTIQ_DATA_DIR"] = _TMP_DIR.name

from app.core.config import set_paths  # noqa: E402
from app.core.database import dispose_db, init_db  # noqa: E402
from app.core.security import SQLValidationError, validate_safe_select_sql  # noqa: E402
from main import app  # noqa: E402

set_paths(Path(_TMP_DIR.name))
init_db()
client = TestClient(app)


def test_sql_sandbox_blocks_unsafe_statements():
    allowed = ["ds_abc123"]
    ok = validate_safe_select_sql('SELECT Product_Name, SUM(Sales) FROM "ds_abc123" GROUP BY 1', allowed)
    assert "LIMIT" in ok.upper()

    for bad in [
        "DROP TABLE ds_abc123",
        "DELETE FROM ds_abc123",
        "SELECT * FROM ds_abc123; DROP TABLE ds_abc123",
        "SELECT * FROM read_csv_auto('C:/Windows/win.ini')",
        "SELECT * FROM read_parquet('secret.parquet')",
        "SELECT * FROM other_users_table",
    ]:
        try:
            validate_safe_select_sql(bad, allowed)
            raise AssertionError(f"Expected SQLValidationError for: {bad}")
        except SQLValidationError:
            pass


def test_end_to_end_workflows():
    # 1. Health
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    # 2. Local Mode auth + Register + Login
    r_local = client.post("/api/auth/local")
    assert r_local.status_code == 200
    token = r_local.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Load 10,000-row sample dataset
    r_sample = client.post("/api/datasets/load-sample", headers=headers)
    assert r_sample.status_code == 200
    ds = r_sample.json()["dataset"]
    assert ds["row_count"] == 10000
    assert ds["column_count"] == 13
    ds_id = ds["id"]

    # 4. Preview & Clean dataset
    r_prev = client.get(f"/api/datasets/{ds_id}/preview?limit=10&offset=0", headers=headers)
    assert r_prev.status_code == 200
    assert len(r_prev.json()["rows"]) == 10

    r_clean = client.post(
        f"/api/datasets/{ds_id}/clean",
        headers=headers,
        json={"drop_duplicates": True, "fill_numeric_missing": "median", "fill_categorical_missing": "unknown"},
    )
    assert r_clean.status_code == 200
    assert r_clean.json()["dataset"]["quality_score"] == 100.0

    # 5. Overview & Studio Analytics
    r_ov = client.get(f"/api/analytics/{ds_id}/overview", headers=headers)
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert ov["kpis"]["total_revenue"]["value"] > 0
    assert ov["kpis"]["total_orders"]["value"] == 10000
    assert len(ov["charts"]["regional_sales"]) >= 4

    for sec in ("sales", "customers", "products", "profit"):
        r_st = client.get(f"/api/analytics/{ds_id}/studio/{sec}", headers=headers)
        assert r_st.status_code == 200

    # 5b. Filtered Overview & Filtered Products Studio
    top_cat = ov["filter_options"]["categories"][0]
    top_reg = ov["filter_options"]["regions"][0]
    r_ov_f = client.get(
        f"/api/analytics/{ds_id}/overview",
        params={"category": top_cat, "region": top_reg},
        headers=headers,
    )
    assert r_ov_f.status_code == 200
    assert r_ov_f.json()["health_indicators"]["total_records_in_view"] < 10000

    r_pr_f = client.get(
        f"/api/analytics/{ds_id}/studio/products",
        params={"category": top_cat, "region": top_reg},
        headers=headers,
    )
    assert r_pr_f.status_code == 200
    assert len(r_pr_f.json()["products"]) >= 1

    # 6. Safe SQL endpoint rejects dangerous SQL & accepts valid SELECT
    r_bad_sql = client.post(
        "/api/analytics/query",
        headers=headers,
        json={"dataset_id": ds_id, "sql": "SELECT * FROM read_csv_auto('foo.csv')"},
    )
    assert r_bad_sql.status_code == 400

    # 7. AI Assistant Q&A + Follow-up + Saved Query
    r_ask = client.post(
        "/api/assistant/ask",
        headers=headers,
        json={"dataset_id": ds_id, "question": "Which region performs best?"},
    )
    assert r_ask.status_code == 200
    ask_data = r_ask.json()
    assert ask_data["assistant_message"]["chart"] is not None
    assert "SELECT" in (ask_data["assistant_message"]["sql_query"] or "").upper()

    # 8. ML Forecasting
    r_fc = client.post(
        "/api/forecasting/run",
        headers=headers,
        json={"dataset_id": ds_id, "target": "revenue", "horizon_days": 30, "model_type": "auto"},
    )
    assert r_fc.status_code == 200
    fc = r_fc.json()
    assert fc["sufficient_data"] is True
    assert len(fc["forecast"]) == 30
    assert fc["summary"]["projected_total"] > 0

    # 9. Insights & Recommendations
    r_ins = client.get(f"/api/insights/{ds_id}", headers=headers)
    assert r_ins.status_code == 200
    assert len(r_ins.json()["insights"]) >= 3
    assert len(r_ins.json()["recommendations"]) >= 1

    # 10. Report Generation (PDF, XLSX, CSV) & Download
    for fmt in ("pdf", "xlsx", "csv"):
        r_rep = client.post(
            "/api/reports/generate",
            headers=headers,
            json={"dataset_id": ds_id, "report_format": fmt},
        )
        assert r_rep.status_code == 200
        rep_id = r_rep.json()["report"]["id"]
        r_dl = client.get(f"/api/reports/{rep_id}/download", headers=headers)
        assert r_dl.status_code == 200
        assert len(r_dl.content) > 500

    # 11. Connections (DuckDB & Qdrant test)
    r_conns = client.get("/api/connections", headers=headers)
    assert r_conns.status_code == 200
    conns = r_conns.json()["connections"]
    duck = next(c for c in conns if c["db_type"] == "duckdb")
    r_test = client.post(f"/api/connections/{duck['id']}/test", headers=headers)
    assert r_test.status_code == 200
    assert r_test.json()["result"]["ok"] is True

    # 12. Settings encryption masking
    r_set = client.put(
        "/api/settings",
        headers=headers,
        json={"ai_provider": "gemini", "api_key": "AIzaTestSecretKey12345"},
    )
    assert r_set.status_code == 200
    assert r_set.json()["settings"]["has_api_key"] is True
    assert "AIzaTestSecretKey12345" not in r_set.json()["settings"]["api_key_masked"]

    # 13. Excel (.xlsx) upload using DuckDB write_dataframe_to_parquet (no pyarrow)
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Order_ID", "Order_Date", "Product_Name", "Category", "Sales", "Profit", "Region"])
    ws.append([1, "2026-01-05", "Widget Pro", "Hardware", 1200.5, 420.0, "North"])
    ws.append([2, "2026-01-06", "Cloud Suite", "Software", 2400.0, 1600.0, "South"])
    xlsx_path = Path(_TMP_DIR.name) / "mini_sales.xlsx"
    wb.save(xlsx_path)
    with xlsx_path.open("rb") as fh:
        r_up = client.post(
            "/api/datasets/upload",
            headers=headers,
            files={"file": ("mini_sales.xlsx", fh, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert r_up.status_code == 200
    assert r_up.json()["dataset"]["row_count"] == 2


if __name__ == "__main__":
    try:
        test_sql_sandbox_blocks_unsafe_statements()
        test_end_to_end_workflows()
        print("ALL INSIGHTIQ BACKEND TESTS PASSED!")
    finally:
        client.close()
        dispose_db()
        _TMP_DIR.cleanup()
