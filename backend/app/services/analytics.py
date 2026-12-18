from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import duckdb


def _q(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


def _sql_literal_path(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def _safe_float(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        f = float(v)
        return default if (math.isnan(f) or math.isinf(f)) else round(f, 2)
    except Exception:
        return default


def _pct_change(curr: float, prev: float) -> float:
    if prev == 0:
        return 0.0 if curr == 0 else 100.0
    return round(((curr - prev) / abs(prev)) * 100.0, 2)


def _build_where_clause(
    roles: dict[str, str | None],
    date_from: str | None = None,
    date_to: str | None = None,
    category: str | None = None,
    region: str | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    date_col = roles.get("date_col")
    cat_col = roles.get("category_col")
    reg_col = roles.get("region_col")

    if date_col and date_from:
        clauses.append(f"TRY_CAST({_q(date_col)} AS DATE) >= TRY_CAST(? AS DATE)")
        params.append(date_from)
    if date_col and date_to:
        clauses.append(f"TRY_CAST({_q(date_col)} AS DATE) <= TRY_CAST(? AS DATE)")
        params.append(date_to)
    if cat_col and category and category != "All":
        clauses.append(f"CAST({_q(cat_col)} AS VARCHAR) = ?")
        params.append(category)
    if reg_col and region and region != "All":
        clauses.append(f"CAST({_q(reg_col)} AS VARCHAR) = ?")
        params.append(region)

    if not clauses:
        return "", []
    return "WHERE " + " AND ".join(clauses), params


def compute_overview_dashboard(
    parquet_path: Path,
    roles: dict[str, str | None],
    quality_score: float,
    date_from: str | None = None,
    date_to: str | None = None,
    category: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    """Compute all Overview KPIs, charts, top products, recent transactions, and filter options."""
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE VIEW dataset AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")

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

        # Global filter options across full dataset
        filter_options: dict[str, Any] = {"min_date": None, "max_date": None, "categories": [], "regions": []}
        if date_col:
            dminmax = con.execute(
                f"SELECT MIN(TRY_CAST({_q(date_col)} AS DATE)), MAX(TRY_CAST({_q(date_col)} AS DATE)) FROM dataset"
            ).fetchone()
            if dminmax[0]:
                filter_options["min_date"] = dminmax[0].isoformat()
            if dminmax[1]:
                filter_options["max_date"] = dminmax[1].isoformat()
        if cat_col:
            cats = con.execute(
                f"SELECT DISTINCT CAST({_q(cat_col)} AS VARCHAR) FROM dataset WHERE {_q(cat_col)} IS NOT NULL ORDER BY 1 LIMIT 50"
            ).fetchall()
            filter_options["categories"] = [c[0] for c in cats if c[0]]
        if reg_col:
            regs = con.execute(
                f"SELECT DISTINCT CAST({_q(reg_col)} AS VARCHAR) FROM dataset WHERE {_q(reg_col)} IS NOT NULL ORDER BY 1 LIMIT 50"
            ).fetchall()
            filter_options["regions"] = [r[0] for r in regs if r[0]]

        where_sql, params = _build_where_clause(roles, date_from, date_to, category, region)

        rev_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE)), 0)" if rev_col else "COUNT(*)"
        if profit_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(profit_col)} AS DOUBLE)), 0)"
        elif rev_col and cost_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE) - COALESCE(TRY_CAST({_q(cost_col)} AS DOUBLE), 0)), 0)"
        else:
            profit_expr = "0.0"
        orders_expr = f"COUNT(DISTINCT {_q(order_col)})" if order_col else "COUNT(*)"
        cust_expr = f"COUNT(DISTINCT {_q(cust_col)})" if cust_col else "0"
        qty_expr = f"COALESCE(SUM(TRY_CAST({_q(qty_col)} AS DOUBLE)), 0)" if qty_col else "COUNT(*)"

        row = con.execute(
            f"SELECT {rev_expr}, {profit_expr}, {orders_expr}, {cust_expr}, {qty_expr}, COUNT(*) FROM dataset {where_sql}",
            params,
        ).fetchone()

        total_rev = _safe_float(row[0])
        total_profit = _safe_float(row[1])
        total_orders = int(row[2] or 0)
        active_customers = int(row[3] or 0)
        total_units = _safe_float(row[4])
        total_rows = int(row[5] or 0)
        aov = round(total_rev / total_orders, 2) if total_orders > 0 else 0.0
        margin_pct = round((total_profit / total_rev) * 100.0, 2) if total_rev > 0 else 0.0

        # Period-over-period trend (monthly time series)
        monthly_series: list[dict[str, Any]] = []
        if date_col:
            m_rows = con.execute(
                f"""
                SELECT
                    STRFTIME(DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)), '%Y-%m') AS period,
                    {rev_expr} AS revenue,
                    {profit_expr} AS profit,
                    {orders_expr} AS orders,
                    {cust_expr} AS customers,
                    {qty_expr} AS units
                FROM dataset
                {where_sql}
                GROUP BY 1
                HAVING period IS NOT NULL
                ORDER BY 1 ASC
                """,
                params,
            ).fetchall()
            for mr in m_rows:
                r_val = _safe_float(mr[1])
                p_val = _safe_float(mr[2])
                o_val = int(mr[3] or 0)
                monthly_series.append(
                    {
                        "period": mr[0],
                        "revenue": r_val,
                        "profit": p_val,
                        "orders": o_val,
                        "customers": int(mr[4] or 0),
                        "units": _safe_float(mr[5]),
                        "aov": round(r_val / o_val, 2) if o_val > 0 else 0.0,
                    }
                )

        # Compute growth percentages comparing last period vs previous period (or second half vs first half)
        rev_change = 0.0
        profit_change = 0.0
        orders_change = 0.0
        cust_change = 0.0
        aov_change = 0.0
        growth_rate = 0.0

        if len(monthly_series) >= 2:
            curr = monthly_series[-1]
            prev = monthly_series[-2]
            rev_change = _pct_change(curr["revenue"], prev["revenue"])
            profit_change = _pct_change(curr["profit"], prev["profit"])
            orders_change = _pct_change(curr["orders"], prev["orders"])
            cust_change = _pct_change(curr["customers"], prev["customers"])
            aov_change = _pct_change(curr["aov"], prev["aov"])

            mid = len(monthly_series) // 2
            first_half_rev = sum(x["revenue"] for x in monthly_series[:mid])
            second_half_rev = sum(x["revenue"] for x in monthly_series[mid:])
            growth_rate = _pct_change(second_half_rev, first_half_rev)

        spark_rev = [m["revenue"] for m in monthly_series[-12:]]
        spark_profit = [m["profit"] for m in monthly_series[-12:]]
        spark_orders = [m["orders"] for m in monthly_series[-12:]]
        spark_cust = [m["customers"] for m in monthly_series[-12:]]
        spark_aov = [m["aov"] for m in monthly_series[-12:]]
        spark_growth = []
        for idx in range(1, len(monthly_series[-13:])):
            sub = monthly_series[-13:]
            spark_growth.append(_pct_change(sub[idx]["revenue"], sub[idx - 1]["revenue"]))

        # Category breakdown (Donut)
        category_breakdown: list[dict[str, Any]] = []
        if cat_col:
            c_rows = con.execute(
                f"""
                SELECT COALESCE(CAST({_q(cat_col)} AS VARCHAR), 'Uncategorized') AS name,
                       {rev_expr} AS revenue,
                       {profit_expr} AS profit,
                       {orders_expr} AS orders
                FROM dataset {where_sql}
                GROUP BY 1 ORDER BY revenue DESC LIMIT 10
                """,
                params,
            ).fetchall()
            for cr in c_rows:
                rv = _safe_float(cr[1])
                pv = _safe_float(cr[2])
                category_breakdown.append(
                    {
                        "name": str(cr[0]),
                        "revenue": rv,
                        "profit": pv,
                        "orders": int(cr[3] or 0),
                        "share_pct": round((rv / total_rev) * 100.0, 1) if total_rev > 0 else 0.0,
                    }
                )

        # Regional sales (Horizontal Bar)
        regional_sales: list[dict[str, Any]] = []
        if reg_col:
            r_rows = con.execute(
                f"""
                SELECT COALESCE(CAST({_q(reg_col)} AS VARCHAR), 'Unknown') AS name,
                       {rev_expr} AS revenue,
                       {profit_expr} AS profit,
                       {orders_expr} AS orders
                FROM dataset {where_sql}
                GROUP BY 1 ORDER BY revenue DESC LIMIT 12
                """,
                params,
            ).fetchall()
            for rr in r_rows:
                rv = _safe_float(rr[1])
                pv = _safe_float(rr[2])
                regional_sales.append(
                    {
                        "name": str(rr[0]),
                        "revenue": rv,
                        "profit": pv,
                        "orders": int(rr[3] or 0),
                        "margin_pct": round((pv / rv) * 100.0, 1) if rv > 0 else 0.0,
                    }
                )

        # Top products
        top_products: list[dict[str, Any]] = []
        if prod_col:
            p_rows = con.execute(
                f"""
                SELECT COALESCE(CAST({_q(prod_col)} AS VARCHAR), 'Unknown') AS name,
                       {rev_expr} AS revenue,
                       {profit_expr} AS profit,
                       {qty_expr} AS quantity,
                       {orders_expr} AS orders
                FROM dataset {where_sql}
                GROUP BY 1 ORDER BY revenue DESC LIMIT 8
                """,
                params,
            ).fetchall()
            for pr in p_rows:
                rv = _safe_float(pr[1])
                pv = _safe_float(pr[2])
                top_products.append(
                    {
                        "name": str(pr[0]),
                        "revenue": rv,
                        "profit": pv,
                        "quantity": _safe_float(pr[3]),
                        "orders": int(pr[4] or 0),
                        "margin_pct": round((pv / rv) * 100.0, 1) if rv > 0 else 0.0,
                    }
                )

        # Recent transactions
        order_by_sql = f"ORDER BY TRY_CAST({_q(date_col)} AS DATE) DESC NULLS LAST" if date_col else ""
        t_cur = con.execute(f"SELECT * FROM dataset {where_sql} {order_by_sql} LIMIT 12", params)
        t_cols = [d[0] for d in t_cur.description]
        recent_transactions = []
        for tr in t_cur.fetchall():
            item = {}
            for i, c in enumerate(t_cols):
                val = tr[i]
                item[c] = val.isoformat() if hasattr(val, "isoformat") else (_safe_float(val) if isinstance(val, float) else val)
            recent_transactions.append(item)

        # Business health indicators
        repeat_rate = 0.0
        if cust_col and active_customers > 0:
            rep_row = con.execute(
                f"""
                SELECT COUNT(*) FROM (
                    SELECT {_q(cust_col)} FROM dataset {where_sql}
                    GROUP BY 1 HAVING COUNT(*) > 1
                )
                """,
                params,
            ).fetchone()
            repeat_rate = round((int(rep_row[0] or 0) / active_customers) * 100.0, 1)

        return {
            "filter_options": filter_options,
            "kpis": {
                "total_revenue": {"value": total_rev, "change_pct": rev_change, "comparison": "vs prior month", "sparkline": spark_rev},
                "total_profit": {"value": total_profit, "change_pct": profit_change, "comparison": "vs prior month", "sparkline": spark_profit},
                "total_orders": {"value": total_orders, "change_pct": orders_change, "comparison": "vs prior month", "sparkline": spark_orders},
                "active_customers": {"value": active_customers, "change_pct": cust_change, "comparison": "vs prior month", "sparkline": spark_cust},
                "avg_order_value": {"value": aov, "change_pct": aov_change, "comparison": "vs prior month", "sparkline": spark_aov},
                "revenue_growth": {"value": growth_rate, "change_pct": rev_change, "comparison": "half-over-half", "sparkline": spark_growth},
            },
            "charts": {
                "revenue_overview": monthly_series,
                "category_breakdown": category_breakdown,
                "regional_sales": regional_sales,
                "monthly_orders": [{"period": m["period"], "orders": m["orders"], "units": m["units"]} for m in monthly_series],
            },
            "top_products": top_products,
            "recent_transactions": {"columns": t_cols, "rows": recent_transactions},
            "health_indicators": {
                "profit_margin_pct": margin_pct,
                "repeat_customer_rate_pct": repeat_rate,
                "data_quality_score": quality_score,
                "avg_units_per_order": round(total_units / total_orders, 2) if total_orders > 0 else 0.0,
                "total_records_in_view": total_rows,
            },
        }
    finally:
        con.close()


def compute_studio_analytics(
    parquet_path: Path,
    roles: dict[str, str | None],
    section: str,
    date_from: str | None = None,
    date_to: str | None = None,
    category: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    """Dedicated analytical datasets for Sales, Customers, Products, and Profit studios."""
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE VIEW dataset AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        where_sql, params = _build_where_clause(roles, date_from, date_to, category, region)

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

        rev_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE)), 0)" if rev_col else "COUNT(*)"
        if profit_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(profit_col)} AS DOUBLE)), 0)"
        elif rev_col and cost_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE) - COALESCE(TRY_CAST({_q(cost_col)} AS DOUBLE), 0)), 0)"
        else:
            profit_expr = "0.0"
        cost_expr = f"COALESCE(SUM(TRY_CAST({_q(cost_col)} AS DOUBLE)), 0)" if cost_col else f"({rev_expr} - {profit_expr})"
        orders_expr = f"COUNT(DISTINCT {_q(order_col)})" if order_col else "COUNT(*)"
        qty_expr = f"COALESCE(SUM(TRY_CAST({_q(qty_col)} AS DOUBLE)), 0)" if qty_col else "COUNT(*)"

        if section == "sales":
            daily_sales = []
            monthly_growth = []
            if date_col:
                drows = con.execute(
                    f"""
                    SELECT CAST(TRY_CAST({_q(date_col)} AS DATE) AS VARCHAR) AS dt,
                           {rev_expr} AS revenue, {orders_expr} AS orders
                    FROM dataset {where_sql}
                    GROUP BY 1 HAVING dt IS NOT NULL ORDER BY 1 DESC LIMIT 90
                    """,
                    params,
                ).fetchall()
                daily_sales = [{"date": r[0], "revenue": _safe_float(r[1]), "orders": int(r[2] or 0)} for r in reversed(drows)]

                mrows = con.execute(
                    f"""
                    SELECT STRFTIME(DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)), '%Y-%m') AS m,
                           {rev_expr} AS revenue, {orders_expr} AS orders
                    FROM dataset {where_sql}
                    GROUP BY 1 HAVING m IS NOT NULL ORDER BY 1 ASC
                    """,
                    params,
                ).fetchall()
                prev_rev = None
                for m, r, o in mrows:
                    rv = _safe_float(r)
                    g = _pct_change(rv, prev_rev) if prev_rev is not None else 0.0
                    monthly_growth.append({"period": m, "revenue": rv, "orders": int(o or 0), "growth_pct": g})
                    prev_rev = rv

            payment_mix = []
            if pay_col:
                prows = con.execute(
                    f"""
                    SELECT COALESCE(NULLIF(TRIM(CAST({_q(pay_col)} AS VARCHAR)), ''), 'Unspecified') AS method,
                           {rev_expr} AS revenue, {orders_expr} AS orders
                    FROM dataset {where_sql}
                    GROUP BY 1 ORDER BY revenue DESC
                    """,
                    params,
                ).fetchall()
                payment_mix = [{"name": r[0], "revenue": _safe_float(r[1]), "orders": int(r[2] or 0)} for r in prows]

            dow_perf = []
            if date_col:
                wrows = con.execute(
                    f"""
                    SELECT STRFTIME(TRY_CAST({_q(date_col)} AS DATE), '%w') AS dow_num,
                           STRFTIME(TRY_CAST({_q(date_col)} AS DATE), '%a') AS dow,
                           {rev_expr} AS revenue, {orders_expr} AS orders
                    FROM dataset {where_sql}
                    GROUP BY 1, 2 HAVING dow IS NOT NULL ORDER BY 1
                    """,
                    params,
                ).fetchall()
                dow_perf = [{"day": r[1], "revenue": _safe_float(r[2]), "orders": int(r[3] or 0)} for r in wrows]

            return {
                "section": "sales",
                "daily_sales": daily_sales,
                "monthly_growth": monthly_growth,
                "payment_mix": payment_mix,
                "weekday_performance": dow_perf,
            }

        if section == "customers":
            if not cust_col:
                return {"section": "customers", "supported": False, "message": "No customer identifier column detected in this dataset."}

            summary = con.execute(
                f"""
                WITH cust_agg AS (
                    SELECT CAST({_q(cust_col)} AS VARCHAR) AS cid,
                           {rev_expr} AS total_spend,
                           {orders_expr} AS order_count,
                           {f"MIN(TRY_CAST({_q(date_col)} AS DATE))" if date_col else "NULL"} AS first_date,
                           {f"MAX(TRY_CAST({_q(date_col)} AS DATE))" if date_col else "NULL"} AS last_date
                    FROM dataset {where_sql}
                    GROUP BY 1 HAVING cid IS NOT NULL
                )
                SELECT COUNT(*) AS total_customers,
                       SUM(CASE WHEN order_count = 1 THEN 1 ELSE 0 END) AS one_time,
                       SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) AS returning,
                       AVG(total_spend) AS avg_ltv,
                       AVG(order_count) AS avg_orders
                FROM cust_agg
                """,
                params,
            ).fetchone()

            total_c = int(summary[0] or 0)
            one_time = int(summary[1] or 0)
            returning = int(summary[2] or 0)
            retention_pct = round((returning / total_c) * 100.0, 2) if total_c > 0 else 0.0

            # Cohort / new vs returning by month
            new_vs_returning = []
            if date_col:
                nr_rows = con.execute(
                    f"""
                    WITH first_seen AS (
                        SELECT CAST({_q(cust_col)} AS VARCHAR) AS cid,
                               DATE_TRUNC('month', MIN(TRY_CAST({_q(date_col)} AS DATE))) AS cohort_m
                        FROM dataset GROUP BY 1
                    ),
                    activity AS (
                        SELECT DISTINCT CAST({_q(cust_col)} AS VARCHAR) AS cid,
                               DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)) AS act_m
                        FROM dataset {where_sql}
                    )
                    SELECT STRFTIME(a.act_m, '%Y-%m') AS period,
                           SUM(CASE WHEN a.act_m = f.cohort_m THEN 1 ELSE 0 END) AS new_customers,
                           SUM(CASE WHEN a.act_m > f.cohort_m THEN 1 ELSE 0 END) AS returning_customers
                    FROM activity a
                    JOIN first_seen f ON a.cid = f.cid
                    WHERE a.act_m IS NOT NULL
                    GROUP BY 1 ORDER BY 1 ASC
                    """,
                    params,
                ).fetchall()
                new_vs_returning = [
                    {"period": r[0], "new": int(r[1] or 0), "returning": int(r[2] or 0)} for r in nr_rows
                ]

            segments_rows = con.execute(
                f"""
                WITH cust_agg AS (
                    SELECT CAST({_q(cust_col)} AS VARCHAR) AS cid,
                           {rev_expr} AS spend,
                           {orders_expr} AS orders
                    FROM dataset {where_sql}
                    GROUP BY 1 HAVING cid IS NOT NULL
                ),
                tiered AS (
                    SELECT cid, spend, orders,
                           CASE
                             WHEN orders >= 8 AND spend >= (SELECT QUANTILE_CONT(spend, 0.75) FROM cust_agg) THEN 'VIP Champions'
                             WHEN orders >= 4 THEN 'Loyal Repeat'
                             WHEN orders >= 2 THEN 'Growing Regulars'
                             ELSE 'Single Purchase'
                           END AS segment
                    FROM cust_agg
                )
                SELECT segment, COUNT(*) AS customers, COALESCE(SUM(spend), 0) AS revenue, AVG(spend) AS avg_spend
                FROM tiered GROUP BY 1 ORDER BY revenue DESC
                """,
                params,
            ).fetchall()
            segments = [
                {
                    "segment": r[0],
                    "customers": int(r[1] or 0),
                    "revenue": _safe_float(r[2]),
                    "avg_spend": _safe_float(r[3]),
                }
                for r in segments_rows
            ]

            top_cust_rows = con.execute(
                f"""
                SELECT CAST({_q(cust_col)} AS VARCHAR) AS customer_id,
                       {orders_expr} AS orders,
                       {rev_expr} AS revenue,
                       {profit_expr} AS profit
                FROM dataset {where_sql}
                GROUP BY 1 HAVING customer_id IS NOT NULL
                ORDER BY revenue DESC LIMIT 12
                """,
                params,
            ).fetchall()
            top_customers = [
                {
                    "customer_id": r[0],
                    "orders": int(r[1] or 0),
                    "revenue": _safe_float(r[2]),
                    "profit": _safe_float(r[3]),
                    "avg_order_value": round(_safe_float(r[2]) / max(int(r[1] or 1), 1), 2),
                }
                for r in top_cust_rows
            ]

            return {
                "section": "customers",
                "supported": True,
                "summary": {
                    "total_customers": total_c,
                    "new_or_onetime": one_time,
                    "returning_customers": returning,
                    "retention_rate_pct": retention_pct,
                    "avg_customer_ltv": _safe_float(summary[3]),
                    "avg_orders_per_customer": round(float(summary[4] or 0.0), 2),
                },
                "new_vs_returning": new_vs_returning,
                "segments": segments,
                "top_customers": top_customers,
            }

        if section == "products":
            if not prod_col:
                return {"section": "products", "supported": False, "message": "No product column detected in this dataset."}

            prod_rows = con.execute(
                f"""
                SELECT CAST({_q(prod_col)} AS VARCHAR) AS product,
                       {f"ANY_VALUE(CAST({_q(cat_col)} AS VARCHAR))" if cat_col else "'General'"} AS category,
                       {rev_expr} AS revenue,
                       {profit_expr} AS profit,
                       {qty_expr} AS units,
                       {orders_expr} AS orders
                FROM dataset {where_sql}
                GROUP BY 1 HAVING product IS NOT NULL
                ORDER BY revenue DESC LIMIT 30
                """,
                params,
            ).fetchall()
            products = []
            for r in prod_rows:
                rv = _safe_float(r[2])
                pv = _safe_float(r[3])
                products.append(
                    {
                        "product": r[0],
                        "category": r[1] or "General",
                        "revenue": rv,
                        "profit": pv,
                        "units": _safe_float(r[4]),
                        "orders": int(r[5] or 0),
                        "margin_pct": round((pv / rv) * 100.0, 1) if rv > 0 else 0.0,
                    }
                )

            # Product momentum (recent 3 months vs prior 3 months) if date exists
            momentum = []
            if date_col:
                row_rev_expr = f"COALESCE(TRY_CAST(d.{_q(rev_col)} AS DOUBLE), 0)" if rev_col else "1.0"
                mom_rows = con.execute(
                    f"""
                    WITH filtered AS (
                        SELECT * FROM dataset {where_sql}
                    ),
                    bounds AS (
                        SELECT MAX(TRY_CAST({_q(date_col)} AS DATE)) AS max_d FROM filtered
                    ),
                    comp AS (
                        SELECT CAST(d.{_q(prod_col)} AS VARCHAR) AS product,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '90 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS recent_rev,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) <= b.max_d - INTERVAL '90 days'
                                         AND TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '180 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS prior_rev
                        FROM filtered d CROSS JOIN bounds b
                        GROUP BY 1
                    )
                    SELECT product, recent_rev, prior_rev FROM comp WHERE prior_rev > 0 ORDER BY (recent_rev - prior_rev) / prior_rev ASC
                    """,
                    params,
                ).fetchall()
                for pr, rrev, prev in mom_rows:
                    rrv = _safe_float(rrev)
                    prv = _safe_float(prev)
                    momentum.append(
                        {
                            "product": pr,
                            "recent_revenue": rrv,
                            "prior_revenue": prv,
                            "change_pct": _pct_change(rrv, prv),
                        }
                    )

            return {
                "section": "products",
                "supported": True,
                "products": products,
                "momentum": momentum,
            }

        if section == "profit":
            monthly_profit = []
            if date_col:
                mrows = con.execute(
                    f"""
                    SELECT STRFTIME(DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)), '%Y-%m') AS period,
                           {rev_expr} AS revenue,
                           {cost_expr} AS cost,
                           {profit_expr} AS profit
                    FROM dataset {where_sql}
                    GROUP BY 1 HAVING period IS NOT NULL ORDER BY 1 ASC
                    """,
                    params,
                ).fetchall()
                for period, rv, cv, pv in mrows:
                    r_f = _safe_float(rv)
                    p_f = _safe_float(pv)
                    monthly_profit.append(
                        {
                            "period": period,
                            "revenue": r_f,
                            "cost": _safe_float(cv),
                            "profit": p_f,
                            "margin_pct": round((p_f / r_f) * 100.0, 2) if r_f > 0 else 0.0,
                        }
                    )

            cat_profit = []
            if cat_col:
                crows = con.execute(
                    f"""
                    SELECT COALESCE(CAST({_q(cat_col)} AS VARCHAR), 'Uncategorized') AS category,
                           {rev_expr} AS revenue,
                           {cost_expr} AS cost,
                           {profit_expr} AS profit
                    FROM dataset {where_sql}
                    GROUP BY 1 ORDER BY profit DESC
                    """,
                    params,
                ).fetchall()
                for c, rv, cv, pv in crows:
                    r_f = _safe_float(rv)
                    p_f = _safe_float(pv)
                    cat_profit.append(
                        {
                            "category": c,
                            "revenue": r_f,
                            "cost": _safe_float(cv),
                            "profit": p_f,
                            "margin_pct": round((p_f / r_f) * 100.0, 2) if r_f > 0 else 0.0,
                        }
                    )

            reg_profit = []
            if reg_col:
                rrows = con.execute(
                    f"""
                    SELECT COALESCE(CAST({_q(reg_col)} AS VARCHAR), 'Unknown') AS region,
                           {rev_expr} AS revenue,
                           {profit_expr} AS profit
                    FROM dataset {where_sql}
                    GROUP BY 1 ORDER BY profit DESC
                    """,
                    params,
                ).fetchall()
                for rg, rv, pv in rrows:
                    r_f = _safe_float(rv)
                    p_f = _safe_float(pv)
                    reg_profit.append(
                        {
                            "region": rg,
                            "revenue": r_f,
                            "profit": p_f,
                            "margin_pct": round((p_f / r_f) * 100.0, 2) if r_f > 0 else 0.0,
                        }
                    )

            return {
                "section": "profit",
                "monthly_profit": monthly_profit,
                "category_profit": cat_profit,
                "regional_profit": reg_profit,
            }

        raise ValueError(f"Unknown analytics section: {section}")
    finally:
        con.close()
