from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx

from app.core.security import SQLValidationError
from app.services.duckdb_engine import execute_safe_query
from app.services.forecasting import run_forecast
from app.services.insights import generate_insights_and_recommendations


def _q(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


def _build_schema_prompt(table_name: str, schema: list[dict[str, Any]], roles: dict[str, str | None]) -> str:
    col_lines = []
    for c in schema:
        samples = ", ".join(str(s) for s in c.get("samples", [])[:3])
        col_lines.append(f"- {c['name']} ({c['duckdb_type']}, role={c['semantic_type']}, samples=[{samples}])")
    role_lines = ", ".join(f"{k}={v}" for k, v in roles.items() if v)
    return (
        f"DuckDB Table Name: \"{table_name}\"\n"
        f"Detected Business Roles: {role_lines}\n"
        f"Columns:\n" + "\n".join(col_lines)
    )


def _infer_chart_from_rows(rows: list[dict[str, Any]], question: str) -> dict[str, Any] | None:
    if not rows:
        return None
    cols = list(rows[0].keys())
    if len(cols) < 2 or len(rows) < 2:
        return None

    x_col = cols[0]
    numeric_cols = [c for c in cols[1:] if isinstance(rows[0].get(c), (int, float))]
    if not numeric_cols:
        return None

    q_lower = question.lower()
    chart_type = "bar"
    if any(k in q_lower for k in ("trend", "monthly", "over time", "daily", "year", "history", "growth", "yoy")):
        chart_type = "area" if "order" in q_lower or "volume" in q_lower else "line"
    elif any(k in q_lower for k in ("share", "distribution", "breakdown", "proportion", "payment", "category")):
        chart_type = "pie" if len(rows) <= 8 else "bar"
    elif any(k in q_lower for k in ("region", "top", "best", "highest", "product", "compare", "comparison")):
        chart_type = "horizontal_bar" if len(rows) <= 10 else "bar"

    y_col = numeric_cols[0]
    return {
        "type": chart_type,
        "title": question.strip().rstrip("?"),
        "x_key": x_col,
        "y_keys": numeric_cols[:2],
        "y_key": y_col,
        "data": rows[:25],
    }


def _local_semantic_sql_and_answer(
    question: str,
    table_name: str,
    parquet_path: Path,
    roles: dict[str, str | None],
    schema: list[dict[str, Any]],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Deterministic DuckDB SQL translator for common BI & follow-up questions when no external LLM
    API key is configured. All numbers are computed directly from the active dataset.
    """
    q = question.lower().strip()
    date_col = roles.get("date_col")
    rev_col = roles.get("revenue_col")
    profit_col = roles.get("profit_col")
    cost_col = roles.get("cost_col")
    qty_col = roles.get("quantity_col")
    prod_col = roles.get("product_col")
    cat_col = roles.get("category_col")
    reg_col = roles.get("region_col")
    cust_col = roles.get("customer_col")
    order_col = roles.get("order_col")
    pay_col = roles.get("payment_col")

    rev_expr = f"ROUND(COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE)), 0), 2)" if rev_col else "COUNT(*)"
    if profit_col:
        profit_expr = f"ROUND(COALESCE(SUM(TRY_CAST({_q(profit_col)} AS DOUBLE)), 0), 2)"
    elif rev_col and cost_col:
        profit_expr = f"ROUND(COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE) - COALESCE(TRY_CAST({_q(cost_col)} AS DOUBLE), 0)), 0), 2)"
    else:
        profit_expr = "0"
    orders_expr = f"COUNT(DISTINCT {_q(order_col)})" if order_col else "COUNT(*)"
    qty_expr = f"COALESCE(SUM(TRY_CAST({_q(qty_col)} AS DOUBLE)), 0)" if qty_col else "COUNT(*)"

    # Detect conversational follow-up context
    prev_context = " ".join(m.get("content", "") for m in history[-4:]).lower()
    if any(w in q for w in ("chart", "plot", "graph", "visualize", "comparison", "compare")) and "region" in prev_context and "region" not in q:
        q = q + " region"
    elif any(w in q for w in ("chart", "plot", "graph", "visualize")) and "product" in prev_context and "product" not in q:
        q = q + " product"

    # Special intent: forecasting
    if any(w in q for w in ("predict", "forecast", "next month", "future")):
        fc = run_forecast(parquet_path, roles, target="revenue", horizon_days=30, model_type="auto")
        if not fc.get("sufficient_data"):
            return {
                "answer": f"Forecast cannot be generated reliably: {fc.get('reason')}",
                "sql": None,
                "chart": None,
                "rows": [],
                "insights": [],
                "mode": "local_ml_engine",
            }
        s = fc["summary"]
        chart_data = [{"date": p["date"], "predicted": p["predicted"], "lower": p["lower_bound"], "upper": p["upper_bound"]} for p in fc["forecast"]]
        return {
            "answer": (
                f"Based on {fc['observations_days']} days of historical data using **{fc['selected_model']}** "
                f"(validation RMSE: {fc['model_metrics']['rmse']:,.2f}, MAPE: {fc['model_metrics']['mape_pct']}%), "
                f"projected revenue over the next 30 days is **{s['projected_total']:,.2f}** "
                f"(daily avg **{s['projected_daily_avg']:,.2f}**, {s['projected_change_pct']:+.1f}% vs recent period). "
                f"Note: {s['uncertainty_note']}"
            ),
            "sql": f"-- Scikit-learn {fc['selected_model']} trained on daily aggregated {rev_col or 'records'}",
            "chart": {
                "type": "line",
                "title": "30-Day Revenue Forecast (95% Prediction Interval)",
                "x_key": "date",
                "y_keys": ["predicted", "upper", "lower"],
                "y_key": "predicted",
                "data": chart_data,
            },
            "rows": chart_data[:10],
            "insights": [s["uncertainty_note"]],
            "mode": "local_ml_engine",
        }

    # Special intent: why did sales decrease / root cause
    if any(w in q for w in ("why", "decline", "declining", "decrease", "drop", "underperform", "anomal")):
        ins = generate_insights_and_recommendations(parquet_path, roles, 100.0)
        if prod_col and date_col and rev_col:
            sql = f"""
            WITH bounds AS (SELECT MAX(TRY_CAST({_q(date_col)} AS DATE)) AS max_d FROM "{table_name}")
            SELECT CAST(d.{_q(prod_col)} AS VARCHAR) AS product,
                   ROUND(SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '90 days' THEN TRY_CAST(d.{_q(rev_col)} AS DOUBLE) ELSE 0 END), 2) AS recent_90d_revenue,
                   ROUND(SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) <= b.max_d - INTERVAL '90 days' AND TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '180 days' THEN TRY_CAST(d.{_q(rev_col)} AS DOUBLE) ELSE 0 END), 2) AS prior_90d_revenue
            FROM "{table_name}" d CROSS JOIN bounds b
            GROUP BY 1
            HAVING prior_90d_revenue > 0
            ORDER BY (recent_90d_revenue - prior_90d_revenue) / prior_90d_revenue ASC
            LIMIT 8
            """.strip()
            res = execute_safe_query(parquet_path, table_name, sql)
            findings = [f"• {i['title']} — {i['description']}" for i in ins["insights"][:3]]
            return {
                "answer": "Diagnostic analysis of recent performance shifts:\n" + ("\n".join(findings) if findings else "No major negative anomalies detected."),
                "sql": res["sql"],
                "chart": _infer_chart_from_rows(res["rows"], "Recent vs Prior 90-Day Product Revenue"),
                "rows": res["rows"],
                "insights": [r["recommendation"] for r in ins["recommendations"][:2]],
                "mode": "local_sql_engine",
            }

    sql = ""
    answer_builder = None

    # Year-over-year comparison
    if date_col and any(w in q for w in ("yoy", "year over year", "year-over-year", "compare 20", "years", "annual")):
        sql = f"""
        SELECT STRFTIME(TRY_CAST({_q(date_col)} AS DATE), '%Y') AS year,
               {rev_expr} AS revenue,
               {profit_expr} AS profit,
               {orders_expr} AS orders
        FROM "{table_name}"
        WHERE TRY_CAST({_q(date_col)} AS DATE) IS NOT NULL
        GROUP BY 1 ORDER BY 1 ASC
        """.strip()

        def _ans(rows):
            parts = [f"**{r['year']}**: revenue {r['revenue']:,.2f} ({r['orders']:,} orders)" for r in rows]
            return "Annual performance comparison across available years:\n" + " | ".join(parts)

        answer_builder = _ans

    # Monthly trend / highest profit month
    elif date_col and any(w in q for w in ("monthly", "month", "trend", "over time")):
        order_dir = "profit DESC" if "highest profit" in q or "best month" in q else "month ASC"
        sql = f"""
        SELECT STRFTIME(DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)), '%Y-%m') AS month,
               {rev_expr} AS revenue,
               {profit_expr} AS profit,
               {orders_expr} AS orders
        FROM "{table_name}"
        WHERE TRY_CAST({_q(date_col)} AS DATE) IS NOT NULL
        GROUP BY 1 ORDER BY {order_dir}
        LIMIT 36
        """.strip()

        def _ans(rows):
            if not rows:
                return "No dated rows found."
            best = max(rows, key=lambda r: r.get("profit" if "profit" in q else "revenue", 0))
            metric = "profit" if "profit" in q else "revenue"
            return f"Analyzed {len(rows)} monthly periods. Peak {metric} occurred in **{best['month']}** at **{best[metric]:,.2f}**."

        answer_builder = _ans

    # Average order value
    elif any(w in q for w in ("average order", "aov", "order value", "avg order")):
        sql = f"""
        SELECT {orders_expr} AS total_orders,
               {rev_expr} AS total_revenue,
               ROUND({rev_expr} / NULLIF({orders_expr}, 0), 2) AS avg_order_value
        FROM "{table_name}"
        """.strip()

        def _ans(rows):
            r = rows[0]
            return f"Across **{r['total_orders']:,}** orders totaling **{r['total_revenue']:,.2f}**, your Average Order Value (AOV) is **{r['avg_order_value']:,.2f}**."

        answer_builder = _ans

    # Regional comparison
    elif reg_col and any(w in q for w in ("region", "location", "territory", "country", "state", "where")):
        sql = f"""
        SELECT COALESCE(CAST({_q(reg_col)} AS VARCHAR), 'Unknown') AS region,
               {rev_expr} AS revenue,
               {profit_expr} AS profit,
               {orders_expr} AS orders
        FROM "{table_name}"
        GROUP BY 1 ORDER BY revenue DESC
        LIMIT 15
        """.strip()

        def _ans(rows):
            tot = sum(r["revenue"] for r in rows) or 1.0
            top = rows[0]
            share = round(top["revenue"] / tot * 100.0, 1)
            return f"**{top['region']}** is the top-performing region with **{top['revenue']:,.2f}** in revenue (**{share}%** of total) and **{top['profit']:,.2f}** profit."

        answer_builder = _ans

    # Category breakdown
    elif cat_col and any(w in q for w in ("category", "categories", "department", "segment")):
        sql = f"""
        SELECT COALESCE(CAST({_q(cat_col)} AS VARCHAR), 'Uncategorized') AS category,
               {rev_expr} AS revenue,
               {profit_expr} AS profit,
               {orders_expr} AS orders
        FROM "{table_name}"
        GROUP BY 1 ORDER BY revenue DESC
        LIMIT 15
        """.strip()

        def _ans(rows):
            top = rows[0]
            return f"**{top['category']}** leads all categories with **{top['revenue']:,.2f}** in revenue and **{top['profit']:,.2f}** in profit."

        answer_builder = _ans

    # Top products / best selling / highest profit product
    elif prod_col and any(w in q for w in ("product", "item", "selling", "sold", "top", "best", "sku")):
        sort_col = "profit" if "profit" in q else ("units_sold" if "most" in q and "sell" in q else "revenue")
        limit_m = re.search(r"\b(?:top|best)\s+(\d+)\b", q)
        lim = min(int(limit_m.group(1)), 25) if limit_m else 10
        sql = f"""
        SELECT COALESCE(CAST({_q(prod_col)} AS VARCHAR), 'Unknown') AS product,
               {rev_expr} AS revenue,
               {profit_expr} AS profit,
               {qty_expr} AS units_sold,
               {orders_expr} AS orders
        FROM "{table_name}"
        GROUP BY 1 ORDER BY {sort_col} DESC
        LIMIT {lim}
        """.strip()

        def _ans(rows):
            top = rows[0]
            return f"**{top['product']}** ranks #1 by {sort_col.replace('_', ' ')} (**{top[sort_col]:,.2f}**; revenue {top['revenue']:,.2f}, profit {top['profit']:,.2f}, {int(top['units_sold']):,} units)."

        answer_builder = _ans

    # Payment method
    elif pay_col and any(w in q for w in ("payment", "pay", "method")):
        sql = f"""
        SELECT COALESCE(NULLIF(TRIM(CAST({_q(pay_col)} AS VARCHAR)), ''), 'Unspecified') AS payment_method,
               {rev_expr} AS revenue,
               {orders_expr} AS orders
        FROM "{table_name}"
        GROUP BY 1 ORDER BY revenue DESC
        """.strip()

        def _ans(rows):
            top = rows[0]
            return f"**{top['payment_method']}** is the leading payment method with **{top['orders']:,}** orders and **{top['revenue']:,.2f}** in revenue."

        answer_builder = _ans

    # Customer metrics
    elif cust_col and any(w in q for w in ("customer", "client", "buyer")):
        sql = f"""
        SELECT CAST({_q(cust_col)} AS VARCHAR) AS customer,
               {orders_expr} AS orders,
               {rev_expr} AS revenue,
               {profit_expr} AS profit
        FROM "{table_name}"
        WHERE {_q(cust_col)} IS NOT NULL
        GROUP BY 1 ORDER BY revenue DESC LIMIT 10
        """.strip()

        def _ans(rows):
            top = rows[0]
            return f"Top customer is **{top['customer']}** with **{top['revenue']:,.2f}** across **{top['orders']}** orders."

        answer_builder = _ans

    # Total revenue / profit / orders summary
    elif any(w in q for w in ("total", "how much", "revenue", "sales", "profit", "orders", "summary", "kpi")):
        sql = f"""
        SELECT COUNT(*) AS records,
               {orders_expr} AS total_orders,
               {rev_expr} AS total_revenue,
               {profit_expr} AS total_profit,
               ROUND({rev_expr} / NULLIF({orders_expr}, 0), 2) AS avg_order_value
        FROM "{table_name}"
        """.strip()

        def _ans(rows):
            r = rows[0]
            return (
                f"Across **{r['records']:,}** records (**{r['total_orders']:,}** orders), "
                f"total revenue is **{r['total_revenue']:,.2f}**, total profit is **{r['total_profit']:,.2f}**, "
                f"and average order value is **{r['avg_order_value']:,.2f}**."
            )

        answer_builder = _ans

    else:
        # Generic fallback: summarize top dimension or overall table
        group_col = prod_col or cat_col or reg_col
        if group_col:
            sql = f"""
            SELECT COALESCE(CAST({_q(group_col)} AS VARCHAR), 'Unknown') AS "{group_col}",
                   {rev_expr} AS revenue,
                   {profit_expr} AS profit,
                   COUNT(*) AS records
            FROM "{table_name}"
            GROUP BY 1 ORDER BY revenue DESC LIMIT 10
            """.strip()

            def _ans(rows):
                return (
                    f"Here is an aggregated breakdown by **{group_col}** from the active dataset. "
                    f"Configure a Gemini or OpenAI API key in Settings for open-ended natural-language SQL generation."
                )

            answer_builder = _ans
        else:
            sql = f'SELECT COUNT(*) AS row_count FROM "{table_name}"'
            answer_builder = lambda rows: f"The active dataset contains **{rows[0]['row_count']:,}** rows."

    res = execute_safe_query(parquet_path, table_name, sql)
    rows = res["rows"]
    answer = answer_builder(rows) if rows else "The query returned 0 matching rows."
    chart = _infer_chart_from_rows(rows, question)
    return {
        "answer": answer,
        "sql": res["sql"],
        "chart": chart,
        "rows": rows[:25],
        "insights": [],
        "execution_ms": res["execution_ms"],
        "mode": "local_sql_engine",
    }


def _call_llm_json(
    provider: str,
    model: str,
    api_key: str | None,
    endpoint: str | None,
    system_prompt: str,
    user_prompt: str,
) -> str:
    if provider == "gemini":
        if not api_key:
            raise ValueError("Gemini API key is not configured.")
        from google import genai

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model or "gemini-2.5-flash",
            contents=f"{system_prompt}\n\n{user_prompt}",
        )
        return resp.text or ""

    if provider == "openai":
        if not api_key:
            raise ValueError("OpenAI API key is not configured.")
        base = (endpoint or "https://api.openai.com/v1").rstrip("/")
        r = httpx.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model or "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.1,
            },
            timeout=45.0,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    if provider == "ollama":
        base = (endpoint or "http://127.0.0.1:11434").rstrip("/")
        r = httpx.post(
            f"{base}/api/chat",
            json={
                "model": model or "llama3.1",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
            },
            timeout=60.0,
        )
        r.raise_for_status()
        return r.json()["message"]["content"]

    raise ValueError(f"Unsupported LLM provider: {provider}")


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        cleaned = m.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def ask_business_question(
    question: str,
    table_name: str,
    parquet_path: Path,
    schema: list[dict[str, Any]],
    roles: dict[str, str | None],
    history: list[dict[str, Any]],
    ai_config: dict[str, Any],
) -> dict[str, Any]:
    """
    Full Text-to-SQL + Safe DuckDB Execution + Explanation + Chart pipeline.
    Uses configured LLM (Gemini/OpenAI/Ollama) when available; otherwise uses
    the local DuckDB semantic SQL engine with an explicit notice (never fake answers).
    """
    provider = (ai_config.get("ai_provider") or "local").lower()
    api_key = ai_config.get("api_key")
    model = ai_config.get("ai_model") or "gemini-2.5-flash"
    endpoint = ai_config.get("ai_endpoint")

    can_use_llm = (provider in ("gemini", "openai") and bool(api_key)) or (provider == "ollama")

    if not can_use_llm:
        result = _local_semantic_sql_and_answer(question, table_name, parquet_path, roles, schema, history)
        result["provider_notice"] = (
            "Executed via local DuckDB analytical engine (no external LLM API key configured in Settings)."
        )
        return result

    schema_ctx = _build_schema_prompt(table_name, schema, roles)
    hist_txt = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-6:])

    sql_sys_prompt = (
        "You are InsightIQ, an expert DuckDB SQL business intelligence analyst. "
        "Generate ONLY a single read-only DuckDB SELECT (or WITH ... SELECT) query to answer the user's question. "
        "Return strict JSON with keys: {\"sql\": \"...\", \"chart_type\": \"bar|horizontal_bar|line|area|pie|table\", \"chart_title\": \"...\"}. "
        "Quote column names with double quotes if needed, use TRY_CAST(... AS DATE) for date strings if needed, and ALWAYS query only the given table."
    )
    sql_user_prompt = f"{schema_ctx}\n\nConversation History:\n{hist_txt}\n\nUser Question: {question}"

    try:
        raw_plan = _call_llm_json(provider, model, api_key, endpoint, sql_sys_prompt, sql_user_prompt)
        plan = _extract_json_block(raw_plan)
        candidate_sql = str(plan.get("sql", "")).strip()

        try:
            exec_res = execute_safe_query(parquet_path, table_name, candidate_sql)
        except (SQLValidationError, ValueError) as first_err:
            # Single safe repair attempt on DuckDB syntax errors (never bypasses SQLValidationError rules)
            if isinstance(first_err, SQLValidationError):
                raise
            repair_prompt = (
                f"{sql_user_prompt}\n\nPrevious SQL:\n{candidate_sql}\n"
                f"DuckDB Error: {first_err}\nFix the SELECT query and return strict JSON."
            )
            raw_repair = _call_llm_json(provider, model, api_key, endpoint, sql_sys_prompt, repair_prompt)
            plan = _extract_json_block(raw_repair)
            candidate_sql = str(plan.get("sql", "")).strip()
            exec_res = execute_safe_query(parquet_path, table_name, candidate_sql)

        rows = exec_res["rows"]
        # Synthesize executive explanation strictly from executed query results
        explain_sys = (
            "You are InsightIQ, a concise executive BI analyst. "
            "Explain the query results accurately in plain English using ONLY the provided query rows. "
            "Never invent numbers not present in the rows. Provide 1-2 short actionable insights."
        )
        explain_user = (
            f"Question: {question}\n"
            f"SQL Executed: {exec_res['sql']}\n"
            f"Rows ({exec_res['row_count']} total, showing up to 25):\n{json.dumps(rows[:25], default=str)}"
        )
        explanation = _call_llm_json(provider, model, api_key, endpoint, explain_sys, explain_user).strip()

        chart = _infer_chart_from_rows(rows, plan.get("chart_title") or question)
        if chart and plan.get("chart_type") in ("bar", "horizontal_bar", "line", "area", "pie", "table"):
            if plan["chart_type"] == "table":
                chart = None
            else:
                chart["type"] = plan["chart_type"]

        return {
            "answer": explanation,
            "sql": exec_res["sql"],
            "chart": chart,
            "rows": rows[:25],
            "insights": [],
            "execution_ms": exec_res["execution_ms"],
            "mode": f"{provider}:{model}",
            "provider_notice": None,
        }
    except Exception as exc:
        # Graceful fallback to local semantic engine while surfacing exact LLM error cleanly
        fallback = _local_semantic_sql_and_answer(question, table_name, parquet_path, roles, schema, history)
        fallback["provider_notice"] = f"LLM provider ({provider}) unavailable ({exc}); answered using local DuckDB engine."
        return fallback
