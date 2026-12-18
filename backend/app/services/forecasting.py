from __future__ import annotations

import math
from datetime import timedelta
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd


def _q(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


def _sql_literal_path(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def _build_features(dates: pd.DatetimeIndex, start_ord: int) -> np.ndarray:
    t = np.array([(d.toordinal() - start_ord) for d in dates], dtype=float)
    dow = np.array([d.dayofweek for d in dates], dtype=float)
    dom = np.array([d.day for d in dates], dtype=float)
    month = np.array([d.month for d in dates], dtype=float)
    is_weekend = (dow >= 5).astype(float)
    sin_w = np.sin(2.0 * np.pi * dow / 7.0)
    cos_w = np.cos(2.0 * np.pi * dow / 7.0)
    sin_y = np.sin(2.0 * np.pi * month / 12.0)
    cos_y = np.cos(2.0 * np.pi * month / 12.0)
    return np.column_stack([t, t ** 2 / 10000.0, is_weekend, sin_w, cos_w, sin_y, cos_y, dom / 31.0])


def run_forecast(
    parquet_path: Path,
    roles: dict[str, str | None],
    target: str = "revenue",
    horizon_days: int = 30,
    model_type: str = "auto",
) -> dict[str, Any]:
    """
    Generate daily time-series forecast using Scikit-learn models with holdout evaluation
    and 95% prediction uncertainty intervals. Never fabricates forecasts for insufficient data.
    """
    date_col = roles.get("date_col")
    if not date_col:
        return {
            "sufficient_data": False,
            "reason": "No date/timestamp column was detected in this dataset. Forecasting requires chronological timestamps.",
        }

    metric_col = None
    agg_sql = None
    if target in ("revenue", "sales"):
        metric_col = roles.get("revenue_col")
        agg_sql = f"COALESCE(SUM(TRY_CAST({_q(metric_col)} AS DOUBLE)), 0)" if metric_col else None
    elif target == "profit":
        metric_col = roles.get("profit_col")
        if metric_col:
            agg_sql = f"COALESCE(SUM(TRY_CAST({_q(metric_col)} AS DOUBLE)), 0)"
        elif roles.get("revenue_col") and roles.get("cost_col"):
            agg_sql = f"COALESCE(SUM(TRY_CAST({_q(roles['revenue_col'])} AS DOUBLE) - COALESCE(TRY_CAST({_q(roles['cost_col'])} AS DOUBLE), 0)), 0)"
    elif target == "quantity":
        metric_col = roles.get("quantity_col")
        agg_sql = f"COALESCE(SUM(TRY_CAST({_q(metric_col)} AS DOUBLE)), 0)" if metric_col else "COUNT(*)"
    elif target == "orders":
        order_col = roles.get("order_col")
        agg_sql = f"COUNT(DISTINCT {_q(order_col)})" if order_col else "COUNT(*)"
    elif target == "customers":
        cust_col = roles.get("customer_col")
        if not cust_col:
            return {"sufficient_data": False, "reason": "No customer identifier column detected for customer forecasting."}
        agg_sql = f"COUNT(DISTINCT {_q(cust_col)})"

    if not agg_sql:
        return {"sufficient_data": False, "reason": f"No numeric column mapped for target '{target}'."}

    con = duckdb.connect(":memory:")
    try:
        con.execute(f"CREATE VIEW dataset AS SELECT * FROM read_parquet({_sql_literal_path(parquet_path)})")
        rows = con.execute(
            f"""
            SELECT TRY_CAST({_q(date_col)} AS DATE) AS dt, {agg_sql} AS val
            FROM dataset
            WHERE TRY_CAST({_q(date_col)} AS DATE) IS NOT NULL
            GROUP BY 1
            ORDER BY 1 ASC
            """
        ).fetchall()
    finally:
        con.close()

    if len(rows) < 14:
        return {
            "sufficient_data": False,
            "observations": len(rows),
            "reason": f"Only {len(rows)} distinct daily observations found. At least 14 daily periods are required for reliable ML forecasting.",
        }

    df = pd.DataFrame(rows, columns=["date", "value"])
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce").fillna(0.0)
    df = df.sort_values("date").reset_index(drop=True)

    # Reindex to continuous daily frequency for clean time-series intervals
    full_idx = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    series_df = df.set_index("date").reindex(full_idx, fill_value=0.0).rename_axis("date").reset_index()

    if len(series_df) < 14:
        return {
            "sufficient_data": False,
            "observations": len(series_df),
            "reason": "Time span is shorter than 14 days; insufficient history for forecasting.",
        }

    # Lazy import scikit-learn so FastAPI sidecar health check responds immediately on boot
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression, Ridge
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    start_ord = series_df["date"].iloc[0].toordinal()
    X_all = _build_features(pd.DatetimeIndex(series_df["date"]), start_ord)
    y_all = series_df["value"].to_numpy(dtype=float)

    split_idx = max(10, int(len(series_df) * 0.8))
    if len(series_df) - split_idx < 4:
        split_idx = len(series_df) - 4

    X_train, X_test = X_all[:split_idx], X_all[split_idx:]
    y_train, y_test = y_all[:split_idx], y_all[split_idx:]

    candidates = {
        "linear": LinearRegression(),
        "ridge_trend": Ridge(alpha=2.5),
        "random_forest": RandomForestRegressor(n_estimators=160, max_depth=8, min_samples_leaf=3, random_state=42),
    }

    if model_type in candidates:
        selected_names = [model_type]
    else:
        selected_names = list(candidates.keys())

    best_name = selected_names[0]
    best_rmse = float("inf")
    best_test_preds = None
    model_comparison: list[dict[str, Any]] = []

    for name in selected_names:
        mdl = candidates[name]
        mdl.fit(X_train, y_train)
        preds = np.maximum(0.0, mdl.predict(X_test))
        rmse = float(math.sqrt(mean_squared_error(y_test, preds)))
        mae = float(mean_absolute_error(y_test, preds))
        non_zero = y_test > 0
        mape = float(np.mean(np.abs((y_test[non_zero] - preds[non_zero]) / y_test[non_zero])) * 100.0) if non_zero.any() else 0.0
        r2 = float(r2_score(y_test, preds)) if len(y_test) > 1 and np.var(y_test) > 0 else 0.0
        model_comparison.append(
            {
                "model": name,
                "rmse": round(rmse, 2),
                "mae": round(mae, 2),
                "mape_pct": round(mape, 2),
                "r2": round(r2, 4),
            }
        )
        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_test_preds = preds

    # Refit winning model on 100% of historical series for future projection
    final_model = candidates[best_name]
    final_model.fit(X_all, y_all)
    in_sample_preds = np.maximum(0.0, final_model.predict(X_all))

    residuals = y_test - (best_test_preds if best_test_preds is not None else in_sample_preds[split_idx:])
    resid_std = float(np.std(residuals)) if len(residuals) > 1 else float(np.std(y_all) * 0.15)
    if resid_std <= 0:
        resid_std = max(float(np.mean(y_all)) * 0.08, 1.0)

    # Historical window (cap at last 120 days for clean chart readability while showing validation fit)
    hist_start = max(0, len(series_df) - 120)
    historical = []
    for i in range(hist_start, len(series_df)):
        dt_str = series_df["date"].iloc[i].strftime("%Y-%m-%d")
        val = round(float(y_all[i]), 2)
        fitted = round(float(best_test_preds[i - split_idx] if i >= split_idx and best_test_preds is not None else in_sample_preds[i]), 2)
        historical.append(
            {
                "date": dt_str,
                "actual": val,
                "predicted": fitted,
                "is_validation": i >= split_idx,
            }
        )

    last_date = series_df["date"].iloc[-1]
    future_dates = pd.date_range(last_date + timedelta(days=1), periods=horizon_days, freq="D")
    X_future = _build_features(future_dates, start_ord)
    future_preds = np.maximum(0.0, final_model.predict(X_future))

    forecast_points = []
    for h_idx, (dt, pred) in enumerate(zip(future_dates, future_preds), start=1):
        # Prediction interval widens modestly with horizon sqrt(1 + h/N)
        interval = 1.96 * resid_std * math.sqrt(1.0 + (h_idx / max(len(series_df), 1)) * 2.5)
        p_val = round(float(pred), 2)
        lo = round(max(0.0, float(pred - interval)), 2)
        hi = round(float(pred + interval), 2)
        forecast_points.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "predicted": p_val,
                "lower_bound": lo,
                "upper_bound": hi,
            }
        )

    recent_avg = float(np.mean(y_all[-min(horizon_days, len(y_all)) :]))
    proj_avg = float(np.mean(future_preds))
    projected_total = round(float(np.sum(future_preds)), 2)
    projected_change_pct = round(((proj_avg - recent_avg) / max(abs(recent_avg), 1e-6)) * 100.0, 2)

    best_metrics = next(m for m in model_comparison if m["model"] == best_name)
    return {
        "sufficient_data": True,
        "target": target,
        "horizon_days": horizon_days,
        "selected_model": best_name,
        "observations_days": len(series_df),
        "model_metrics": best_metrics,
        "model_comparison": model_comparison,
        "summary": {
            "projected_total": projected_total,
            "projected_daily_avg": round(proj_avg, 2),
            "recent_daily_avg": round(recent_avg, 2),
            "projected_change_pct": projected_change_pct,
            "confidence_level": "95% prediction interval (empirical residual scaling)",
            "uncertainty_note": "Forecasts reflect historical trends and weekly/seasonal patterns; treat confidence bands as statistical estimates rather than guarantees.",
        },
        "historical": historical,
        "forecast": forecast_points,
    }
