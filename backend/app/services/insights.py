from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd


def _q(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


def _sql_literal_path(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def generate_insights_and_recommendations(
    parquet_path: Path,
    roles: dict[str, str | None],
    quality_score: float,
) -> dict[str, Any]:
    """
    Analyze the real dataset using statistical tests, period comparisons, and IsolationForest
    anomaly detection to produce evidence-backed insights, anomaly alerts, and recommendations.
    """
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE VIEW dataset AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        date_col = roles.get("date_col")
        rev_col = roles.get("revenue_col")
        row_rev_expr = f"COALESCE(TRY_CAST(d.{_q(rev_col)} AS DOUBLE), 0)" if rev_col else "1.0"
        profit_col = roles.get("profit_col")
        cost_col = roles.get("cost_col")
        cat_col = roles.get("category_col")
        reg_col = roles.get("region_col")
        prod_col = roles.get("product_col")
        cust_col = roles.get("customer_col")

        rev_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE)), 0)" if rev_col else "COUNT(*)"
        if profit_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(profit_col)} AS DOUBLE)), 0)"
        elif rev_col and cost_col:
            profit_expr = f"COALESCE(SUM(TRY_CAST({_q(rev_col)} AS DOUBLE) - COALESCE(TRY_CAST({_q(cost_col)} AS DOUBLE), 0)), 0)"
        else:
            profit_expr = "0.0"

        insights: list[dict[str, Any]] = []
        anomalies: list[dict[str, Any]] = []
        recommendations: list[dict[str, Any]] = []

        # 1. Overall monthly trajectory
        if date_col:
            mrows = con.execute(
                f"""
                SELECT STRFTIME(DATE_TRUNC('month', TRY_CAST({_q(date_col)} AS DATE)), '%Y-%m') AS m,
                       {rev_expr} AS revenue, {profit_expr} AS profit, COUNT(*) AS rows
                FROM dataset WHERE TRY_CAST({_q(date_col)} AS DATE) IS NOT NULL
                GROUP BY 1 ORDER BY 1 ASC
                """
            ).fetchall()
            if len(mrows) >= 2:
                prev_m, prev_r, prev_p, _ = mrows[-2]
                curr_m, curr_r, curr_p, _ = mrows[-1]
                prev_r, curr_r = float(prev_r or 0), float(curr_r or 0)
                if prev_r > 0:
                    pct = round(((curr_r - prev_r) / prev_r) * 100.0, 1)
                    direction = "increased" if pct >= 0 else "decreased"
                    insights.append(
                        {
                            "id": "ins-mom-rev",
                            "category": "Revenue Trend",
                            "title": f"Revenue {direction} by {abs(pct)}% in {curr_m}",
                            "description": f"Monthly revenue moved from {prev_r:,.2f} in {prev_m} to {curr_r:,.2f} in {curr_m}.",
                            "supporting_metric": f"{'+' if pct >= 0 else ''}{pct}% MoM",
                            "analytical_evidence": f"Month {curr_m} ({curr_r:,.2f}) vs {prev_m} ({prev_r:,.2f})",
                            "priority": "high" if abs(pct) >= 12 else "medium",
                            "suggested_action": (
                                "Scale fulfillment and inventory allocation to sustain upward demand."
                                if pct >= 0
                                else "Investigate conversion drop-off, regional discounting, and top product stock levels."
                            ),
                        }
                    )

        # 2. Top Category Concentration
        if cat_col:
            crows = con.execute(
                f"""
                SELECT CAST({_q(cat_col)} AS VARCHAR) AS cat, {rev_expr} AS revenue, {profit_expr} AS profit
                FROM dataset WHERE {_q(cat_col)} IS NOT NULL GROUP BY 1 ORDER BY revenue DESC
                """
            ).fetchall()
            total_cat_rev = sum(float(r[1] or 0) for r in crows)
            if crows and total_cat_rev > 0:
                top_c, top_rv, top_pf = crows[0][0], float(crows[0][1] or 0), float(crows[0][2] or 0)
                share = round((top_rv / total_cat_rev) * 100.0, 1)
                margin = round((top_pf / top_rv) * 100.0, 1) if top_rv > 0 else 0.0
                insights.append(
                    {
                        "id": "ins-top-cat",
                        "category": "Category Leadership",
                        "title": f"{top_c} leads business revenue ({share}% share)",
                        "description": f"{top_c} generated {top_rv:,.2f} in revenue with a {margin}% profit margin.",
                        "supporting_metric": f"{share}% share",
                        "analytical_evidence": f"Category {top_c}: {top_rv:,.2f} of {total_cat_rev:,.2f} total",
                        "priority": "medium",
                        "suggested_action": f"Protect supply continuity for {top_c} while cross-selling adjacent higher-margin categories.",
                    }
                )

        # 3. Regional Opportunities & Declines
        if reg_col:
            rrows = con.execute(
                f"""
                SELECT CAST({_q(reg_col)} AS VARCHAR) AS reg, {rev_expr} AS revenue, {profit_expr} AS profit
                FROM dataset WHERE {_q(reg_col)} IS NOT NULL GROUP BY 1 ORDER BY revenue DESC
                """
            ).fetchall()
            total_reg_rev = sum(float(r[1] or 0) for r in rrows)
            if rrows and total_reg_rev > 0:
                top_r, top_rr = rrows[0][0], float(rrows[0][1] or 0)
                top_share = round((top_rr / total_reg_rev) * 100.0, 1)
                insights.append(
                    {
                        "id": "ins-top-reg",
                        "category": "Regional Performance",
                        "title": f"{top_r} region contributed {top_share}% of total sales",
                        "description": f"{top_r} leads all regions with {top_rr:,.2f} total revenue.",
                        "supporting_metric": f"{top_share}% revenue",
                        "analytical_evidence": f"{top_r} ({top_rr:,.2f}) across {len(rrows)} regions",
                        "priority": "medium",
                        "suggested_action": f"Focus high-ROI acquisition budgets on {top_r} while auditing underperforming territories.",
                    }
                )

            if date_col:
                reg_mom = con.execute(
                    f"""
                    WITH bounds AS (SELECT MAX(TRY_CAST({_q(date_col)} AS DATE)) AS max_d FROM dataset),
                    comp AS (
                        SELECT CAST(d.{_q(reg_col)} AS VARCHAR) AS reg,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '90 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS recent_rev,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) <= b.max_d - INTERVAL '90 days'
                                         AND TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '180 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS prior_rev
                        FROM dataset d CROSS JOIN bounds b
                        WHERE d.{_q(reg_col)} IS NOT NULL
                        GROUP BY 1
                    )
                    SELECT reg, recent_rev, prior_rev FROM comp WHERE prior_rev > 0
                    """
                ).fetchall()
                for reg_name, rec_v, pri_v in reg_mom:
                    rec_f, pri_f = float(rec_v or 0), float(pri_v or 0)
                    chg = round(((rec_f - pri_f) / pri_f) * 100.0, 1)
                    if chg <= -8.0:
                        insights.append(
                            {
                                "id": f"ins-reg-drop-{reg_name}",
                                "category": "Regional Risk",
                                "title": f"{reg_name} region sales declined by {abs(chg)}% over last 90 days",
                                "description": f"Recent 90-day revenue in {reg_name} fell to {rec_f:,.2f} vs {pri_f:,.2f} in the prior 90 days.",
                                "supporting_metric": f"{chg}% QoQ",
                                "analytical_evidence": f"90d window comparison: {rec_f:,.2f} vs {pri_f:,.2f}",
                                "priority": "high",
                                "suggested_action": f"Review product assortment, discount pressure, and retention in {reg_name}.",
                            }
                        )
                        recommendations.append(
                            {
                                "id": f"rec-reg-{reg_name}",
                                "problem": f"Sales in {reg_name} region decreased by {abs(chg)}% in the last 90 days.",
                                "recommendation": f"Launch targeted retention campaigns in {reg_name}, audit regional fulfillment/pricing, and review top-declining SKUs.",
                                "expected_impact": "High — stabilizes regional revenue trajectory",
                                "priority": "high",
                                "evidence": f"Recent 90d: {rec_f:,.2f} vs Prior 90d: {pri_f:,.2f}",
                            }
                        )

        # 4. Product Decline & High-Volume / Low-Margin Recommendations
        if prod_col:
            prows = con.execute(
                f"""
                SELECT CAST({_q(prod_col)} AS VARCHAR) AS prod, {rev_expr} AS revenue, {profit_expr} AS profit
                FROM dataset WHERE {_q(prod_col)} IS NOT NULL GROUP BY 1 ORDER BY revenue DESC
                """
            ).fetchall()
            if prows:
                margins = [
                    (r[0], float(r[1] or 0), float(r[2] or 0), (float(r[2] or 0) / float(r[1] or 1)) * 100.0)
                    for r in prows if float(r[1] or 0) > 0
                ]
                if len(margins) >= 4:
                    avg_margin = float(np.mean([m[3] for m in margins]))
                    median_rev = float(np.median([m[1] for m in margins]))
                    low_margin_stars = [m for m in margins if m[1] >= median_rev and m[3] < avg_margin * 0.78]
                    for prod_name, rv, pv, m_pct in low_margin_stars[:2]:
                        recommendations.append(
                            {
                                "id": f"rec-margin-{prod_name[:12]}",
                                "problem": f"{prod_name} drives strong revenue ({rv:,.2f}) but runs at a low {m_pct:.1f}% margin (avg {avg_margin:.1f}%).",
                                "recommendation": "Review supplier unit costs, limit deep promotional discounting, or bundle with high-margin SaaS/service plans.",
                                "expected_impact": "Medium-High — improves gross profit without sacrificing volume",
                                "priority": "medium",
                                "evidence": f"Revenue {rv:,.2f}, Profit {pv:,.2f} ({m_pct:.1f}% vs portfolio avg {avg_margin:.1f}%)",
                            }
                        )

            if date_col:
                pmom = con.execute(
                    f"""
                    WITH bounds AS (SELECT MAX(TRY_CAST({_q(date_col)} AS DATE)) AS max_d FROM dataset),
                    comp AS (
                        SELECT CAST(d.{_q(prod_col)} AS VARCHAR) AS prod,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '90 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS recent_rev,
                               SUM(CASE WHEN TRY_CAST(d.{_q(date_col)} AS DATE) <= b.max_d - INTERVAL '90 days'
                                         AND TRY_CAST(d.{_q(date_col)} AS DATE) > b.max_d - INTERVAL '180 days'
                                        THEN {row_rev_expr} ELSE 0 END) AS prior_rev
                        FROM dataset d CROSS JOIN bounds b
                        WHERE d.{_q(prod_col)} IS NOT NULL
                        GROUP BY 1
                    )
                    SELECT prod, recent_rev, prior_rev FROM comp WHERE prior_rev > 0
                    ORDER BY (recent_rev - prior_rev) / prior_rev ASC LIMIT 2
                    """
                ).fetchall()
                for pname, rrev, prev in pmom:
                    rr, pr = float(rrev or 0), float(prev or 0)
                    chg = round(((rr - pr) / pr) * 100.0, 1)
                    if chg <= -10.0:
                        insights.append(
                            {
                                "id": f"ins-prod-drop-{pname[:12]}",
                                "category": "Product Performance",
                                "title": f"{pname} experienced a {abs(chg)}% sales decline",
                                "description": f"Revenue dropped from {pr:,.2f} to {rr:,.2f} comparing the last 90 days against the prior 90-day period.",
                                "supporting_metric": f"{chg}% change",
                                "analytical_evidence": f"90d revenue: {rr:,.2f} vs prior {pr:,.2f}",
                                "priority": "high",
                                "suggested_action": f"Assess competitor pricing, customer feedback, and promotional visibility for {pname}.",
                            }
                        )
                        anomalies.append(
                            {
                                "id": f"anom-prod-{pname[:10]}",
                                "severity": "high",
                                "entity": pname,
                                "metric": "90-Day Product Revenue",
                                "observed": round(rr, 2),
                                "expected": round(pr, 2),
                                "deviation_pct": chg,
                                "message": f"{pname} experienced an unusually steep {abs(chg)}% decrease in sales compared to its prior 90-day baseline.",
                            }
                        )

        # 5. Weekend vs Weekday statistical comparison & IsolationForest daily anomaly scan
        if date_col:
            daily_rows = con.execute(
                f"""
                SELECT TRY_CAST({_q(date_col)} AS DATE) AS dt, {rev_expr} AS revenue, COUNT(*) AS orders
                FROM dataset WHERE TRY_CAST({_q(date_col)} AS DATE) IS NOT NULL
                GROUP BY 1 ORDER BY 1 ASC
                """
            ).fetchall()
            if len(daily_rows) >= 20:
                from scipy import stats
                from sklearn.ensemble import IsolationForest

                ddf = pd.DataFrame(daily_rows, columns=["dt", "revenue", "orders"])
                ddf["dt"] = pd.to_datetime(ddf["dt"])
                ddf["revenue"] = pd.to_numeric(ddf["revenue"], errors="coerce").fillna(0.0)
                ddf["is_weekend"] = ddf["dt"].dt.dayofweek >= 5

                wknd = ddf[ddf["is_weekend"]]["revenue"]
                wkdy = ddf[~ddf["is_weekend"]]["revenue"]
                if len(wknd) >= 5 and len(wkdy) >= 5 and wkdy.mean() > 0:
                    _, p_val = stats.ttest_ind(wknd, wkdy, equal_var=False)
                    diff_pct = round(((wknd.mean() - wkdy.mean()) / wkdy.mean()) * 100.0, 1)
                    if abs(diff_pct) >= 5.0:
                        higher_label = "Weekend" if diff_pct > 0 else "Weekday"
                        insights.append(
                            {
                                "id": "ins-weekend-pattern",
                                "category": "Purchasing Behavior",
                                "title": f"{higher_label} daily revenue is {abs(diff_pct)}% higher than {'weekdays' if diff_pct > 0 else 'weekends'}",
                                "description": f"Average weekend day revenue is {wknd.mean():,.2f} vs weekday average {wkdy.mean():,.2f} (Welch t-test p={p_val:.4f}).",
                                "supporting_metric": f"{abs(diff_pct)}% gap",
                                "analytical_evidence": f"Weekend avg {wknd.mean():,.2f} vs Weekday avg {wkdy.mean():,.2f}",
                                "priority": "low" if p_val > 0.05 else "medium",
                                "suggested_action": f"Schedule key email blasts and promotional pushes ahead of peak {higher_label.lower()} demand.",
                            }
                        )

                # IsolationForest + Z-score anomaly detection on daily revenue
                iso = IsolationForest(contamination=0.02, random_state=42)
                vals = ddf[["revenue", "orders"]].to_numpy()
                flags = iso.fit_predict(vals)
                mean_r = float(ddf["revenue"].mean())
                std_r = max(float(ddf["revenue"].std()), 1.0)
                for idx, flag in enumerate(flags):
                    if flag == -1:
                        rv = float(ddf["revenue"].iloc[idx])
                        z = (rv - mean_r) / std_r
                        if abs(z) >= 2.0:
                            dt_s = ddf["dt"].iloc[idx].strftime("%Y-%m-%d")
                            dev_pct = round(((rv - mean_r) / max(mean_r, 1.0)) * 100.0, 1)
                            anomalies.append(
                                {
                                    "id": f"anom-day-{dt_s}",
                                    "severity": "high" if abs(z) >= 2.8 else "medium",
                                    "entity": f"Daily Revenue ({dt_s})",
                                    "metric": "Daily Sales Volume",
                                    "observed": round(rv, 2),
                                    "expected": round(mean_r, 2),
                                    "deviation_pct": dev_pct,
                                    "message": f"On {dt_s}, daily revenue was {rv:,.2f} ({'+' if dev_pct >= 0 else ''}{dev_pct}% vs daily average {mean_r:,.2f}, z={z:.2f}).",
                                }
                            )

        # Data quality recommendation if < 99%
        if quality_score < 99.0:
            recommendations.append(
                {
                    "id": "rec-data-quality",
                    "problem": f"Dataset quality score is {quality_score}% due to missing or duplicate records.",
                    "recommendation": "Use the AI Data Cleaning action in Data Management to standardize missing categorical values and deduplicate rows.",
                    "expected_impact": "Improves downstream ML forecasting accuracy and aggregation completeness",
                    "priority": "low",
                    "evidence": f"Quality Score: {quality_score}%",
                }
            )

        if not recommendations and insights:
            recommendations.append(
                {
                    "id": "rec-growth-momentum",
                    "problem": "Core metrics are healthy; focus shifts to margin expansion and customer retention.",
                    "recommendation": "Invest in repeat-customer loyalty incentives and expand high-margin product bundles in leading regions.",
                    "expected_impact": "Medium — accelerates sustainable LTV growth",
                    "priority": "medium",
                    "evidence": insights[0]["analytical_evidence"],
                }
            )

        return {
            "insights": insights,
            "anomalies": anomalies[:10],
            "recommendations": recommendations,
        }
    finally:
        con.close()
