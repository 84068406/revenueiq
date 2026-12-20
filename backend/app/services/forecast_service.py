from __future__ import annotations

import warnings
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sqlalchemy.orm import Session
from statsmodels.tsa.statespace.sarimax import SARIMAX
from xgboost import XGBRegressor

from app.core.config import get_settings
from app.models.entities import Dataset, ForecastResult, ForecastRun
from app.services.analytics_service import load_orders_df

warnings.filterwarnings("ignore")
settings = get_settings()


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    denom_sum = float(np.sum(np.abs(y_true)))
    wape = (float(np.sum(np.abs(y_true - y_pred))) / denom_sum * 100.0) if denom_sum > 1e-6 else 0.0
    mask = np.abs(y_true) > 1e-6
    mape = float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0) if mask.any() else 0.0
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) >= 3 and np.std(y_true) > 1e-6 else 0.0
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": round(min(mape, 999.0), 2),
        "wape": round(min(wape, 999.0), 2),
        "r2": round(max(-5.0, min(1.0, r2)), 3),
    }


def _build_features(series: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame({"y": series.astype(float)})
    df["t"] = np.arange(len(df), dtype=float)
    idx = pd.to_datetime(df.index)
    df["dow"] = idx.dayofweek.astype(float)
    df["is_weekend"] = (idx.dayofweek >= 5).astype(float)
    df["month"] = idx.month.astype(float)
    df["sin_week"] = np.sin(2 * np.pi * idx.dayofweek / 7.0)
    df["cos_week"] = np.cos(2 * np.pi * idx.dayofweek / 7.0)
    df["sin_year"] = np.sin(2 * np.pi * idx.dayofyear / 365.25)
    df["cos_year"] = np.cos(2 * np.pi * idx.dayofyear / 365.25)
    df["lag_1"] = df["y"].shift(1)
    df["lag_7"] = df["y"].shift(7)
    df["lag_14"] = df["y"].shift(14)
    df["roll_7"] = df["y"].shift(1).rolling(7, min_periods=1).mean()
    df["roll_28"] = df["y"].shift(1).rolling(28, min_periods=1).mean()
    return df


FEATURE_COLS = [
    "t", "dow", "is_weekend", "month",
    "sin_week", "cos_week", "sin_year", "cos_year",
    "lag_1", "lag_7", "lag_14", "roll_7", "roll_28",
]


def _recursive_forecast(
    model: Any,
    history: List[float],
    start_date: pd.Timestamp,
    horizon: int,
    t_start: int,
) -> np.ndarray:
    buf = list(history)
    preds: List[float] = []
    for step in range(horizon):
        dt = start_date + timedelta(days=step + 1)
        row = {
            "t": float(t_start + step),
            "dow": float(dt.dayofweek),
            "is_weekend": 1.0 if dt.dayofweek >= 5 else 0.0,
            "month": float(dt.month),
            "sin_week": float(np.sin(2 * np.pi * dt.dayofweek / 7.0)),
            "cos_week": float(np.cos(2 * np.pi * dt.dayofweek / 7.0)),
            "sin_year": float(np.sin(2 * np.pi * dt.dayofyear / 365.25)),
            "cos_year": float(np.cos(2 * np.pi * dt.dayofyear / 365.25)),
            "lag_1": buf[-1],
            "lag_7": buf[-7] if len(buf) >= 7 else buf[0],
            "lag_14": buf[-14] if len(buf) >= 14 else buf[0],
            "roll_7": float(np.mean(buf[-7:])),
            "roll_28": float(np.mean(buf[-28:])),
        }
        x_row = np.array([[row[c] for c in FEATURE_COLS]], dtype=float)
        p = max(0.0, float(model.predict(x_row)[0]))
        preds.append(p)
        buf.append(p)
    return np.asarray(preds, dtype=float)


def train_and_forecast(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    target: str = "revenue",
    horizon_days: int = 90,
) -> Dict[str, Any]:
    if dataset.has_date_data is False:
        return {
            "error": "This dataset does not contain a Transaction Date column. Time-series ML forecasting is disabled to avoid generating fabricated predictions.",
            "state": "unsupported_module",
            "data_points": 0,
        }
    df = load_orders_df(db, workspace_id, dataset.id)
    if df.empty:
        return {"error": "Dataset has no orders available for forecasting."}

    if target == "orders":
        daily = df.groupby("order_date")["id"].count().astype(float)
    else:
        daily = df.groupby("order_date")["net_revenue"].sum().astype(float)

    full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    series = daily.reindex(full_idx, fill_value=0.0)

    if len(series) < 35:
        return {
            "error": f"Insufficient historical data ({len(series)} days). At least 35 days of history are required for out-of-sample model validation.",
            "data_points": len(series),
        }

    # Chronological holdout split (zero data leakage)
    test_size = min(45, max(10, len(series) // 5))
    feat_df = _build_features(series).dropna().copy()
    if len(feat_df) < 25:
        return {"error": "Insufficient post-lag observations for ML forecasting.", "data_points": len(series)}

    train_df = feat_df.iloc[:-test_size]
    test_df = feat_df.iloc[-test_size:]
    X_train, y_train = train_df[FEATURE_COLS].values, train_df["y"].values
    X_test, y_test = test_df[FEATURE_COLS].values, test_df["y"].values

    candidates: List[Tuple[str, Dict[str, float], Any, str]] = []

    # 1. Seasonal Naive Baseline (7-day lag)
    naive_pred = np.array([series.iloc[len(series) - test_size - 7 + (i % 7)] for i in range(test_size)], dtype=float)
    candidates.append(("Seasonal Naive (Baseline)", _metrics(y_test, naive_pred), None, "naive"))

    # 2. Regularized Linear Regression (Ridge)
    ridge = Ridge(alpha=10.0)
    ridge.fit(X_train, y_train)
    ridge_pred = np.maximum(0.0, ridge.predict(X_test))
    candidates.append(("Linear Regression (Ridge)", _metrics(y_test, ridge_pred), ridge, "ml"))

    # 3. Random Forest Regressor
    rf = RandomForestRegressor(n_estimators=120, max_depth=8, min_samples_leaf=3, random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)
    rf_pred = np.maximum(0.0, rf.predict(X_test))
    candidates.append(("Random Forest Regressor", _metrics(y_test, rf_pred), rf, "ml"))

    # 4. XGBoost Regressor
    xgb = XGBRegressor(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbosity=0,
    )
    xgb.fit(X_train, y_train)
    xgb_pred = np.maximum(0.0, xgb.predict(X_test))
    candidates.append(("XGBoost Regressor", _metrics(y_test, xgb_pred), xgb, "ml"))

    # 5. SARIMA (weekly seasonality on recent series for speed & stability)
    try:
        train_s = series.iloc[:-test_size].tail(365)
        sarima = SARIMAX(train_s.values, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7), enforce_stationarity=False, enforce_invertibility=False)
        sarima_fit = sarima.fit(disp=False, maxiter=50)
        sarima_pred = np.maximum(0.0, sarima_fit.forecast(steps=test_size))
        candidates.append(("SARIMA (1,1,1)(1,0,1,7)", _metrics(y_test, sarima_pred), "sarima", "ts"))
    except Exception:
        pass

    # Select best model by lowest WAPE (fallback RMSE)
    candidates.sort(key=lambda c: (c[1]["wape"], c[1]["rmse"]))
    best_name, best_metrics, best_obj, best_kind = candidates[0]

    # Refit winning model on FULL dataset for forward horizon generation
    last_date = series.index.max()
    artifact_path = ""
    if best_kind == "ml":
        full_X, full_y = feat_df[FEATURE_COLS].values, feat_df["y"].values
        best_obj.fit(full_X, full_y)
        preds = _recursive_forecast(best_obj, list(series.values), last_date, horizon_days, int(feat_df["t"].iloc[-1]) + 1)
        model_file = Path(settings.MODEL_DIR) / f"{dataset.id}_{target}_{horizon_days}.joblib"
        joblib.dump({"model": best_obj, "name": best_name, "features": FEATURE_COLS}, model_file)
        artifact_path = str(model_file)
    elif best_kind == "ts":
        sarima_full = SARIMAX(series.tail(400).values, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7), enforce_stationarity=False, enforce_invertibility=False).fit(disp=False, maxiter=50)
        preds = np.maximum(0.0, sarima_full.forecast(steps=horizon_days))
    else:
        tail7 = list(series.values[-7:])
        preds = np.array([tail7[i % 7] for i in range(horizon_days)], dtype=float)

    # Prediction interval width widens modestly with horizon based on out-of-sample RMSE
    base_sigma = max(best_metrics["rmse"], float(np.std(series.values[-60:])) * 0.25)
    horizon_scale = np.array([1.0 + 0.35 * np.sqrt((i + 1) / max(horizon_days, 1)) for i in range(horizon_days)])
    lower = np.maximum(0.0, preds - 1.28 * base_sigma * horizon_scale)
    upper = preds + 1.28 * base_sigma * horizon_scale

    comparison = [
        {"model": name, "selected": name == best_name, **metrics}
        for name, metrics, _, _ in candidates
    ]
    assumptions = [
        f"Chronological holdout validation used last {test_size} days with zero future data leakage.",
        f"Selected '{best_name}' automatically based on lowest out-of-sample WAPE ({best_metrics['wape']}%).",
        "80% prediction interval derived from out-of-sample RMSE scaled over forecast horizon.",
        "Assumes macroeconomic conditions, pricing policy, and sales channel mix remain comparable to historical window.",
    ]

    run = ForecastRun(
        workspace_id=workspace_id,
        dataset_id=dataset.id,
        target=target,
        horizon_days=horizon_days,
        selected_model=best_name,
        metrics_json=best_metrics,
        model_comparison=comparison,
        assumptions=assumptions,
        data_points=len(series),
        model_artifact_path=artifact_path,
        status="completed",
    )
    db.add(run)
    db.flush()

    # Store recent 90 days of actuals + forward predictions
    actual_tail = series.tail(90)
    results: List[ForecastResult] = []
    for dt_idx, val in actual_tail.items():
        results.append(
            ForecastResult(
                forecast_run_id=run.id,
                target_date=dt_idx.date(),
                predicted_value=round(float(val), 2),
                lower_bound=round(float(val), 2),
                upper_bound=round(float(val), 2),
                is_actual=True,
            )
        )
    for step in range(horizon_days):
        f_dt = (last_date + timedelta(days=step + 1)).date()
        results.append(
            ForecastResult(
                forecast_run_id=run.id,
                target_date=f_dt,
                predicted_value=round(float(preds[step]), 2),
                lower_bound=round(float(lower[step]), 2),
                upper_bound=round(float(upper[step]), 2),
                is_actual=False,
            )
        )
    db.add_all(results)
    db.commit()

    return get_forecast_run_payload(db, run)


def get_forecast_run_payload(db: Session, run: ForecastRun) -> Dict[str, Any]:
    rows = (
        db.query(ForecastResult)
        .filter(ForecastResult.forecast_run_id == run.id)
        .order_by(ForecastResult.target_date.asc())
        .all()
    )
    actuals = [r for r in rows if r.is_actual]
    preds = [r for r in rows if not r.is_actual]

    # Aggregate weekly for clean readability when horizon > 60 days
    chart_series = []
    if run.horizon_days > 60:
        tmp = pd.DataFrame([
            {
                "date": pd.Timestamp(r.target_date),
                "value": float(r.predicted_value),
                "lower": float(r.lower_bound),
                "upper": float(r.upper_bound),
                "is_actual": bool(r.is_actual),
            }
            for r in rows
        ])
        tmp["week"] = tmp["date"].dt.to_period("W").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
        for wk, grp in tmp.groupby("week"):
            act_g = grp[grp["is_actual"]]
            prd_g = grp[~grp["is_actual"]]
            chart_series.append({
                "date": wk,
                "actual": round(float(act_g["value"].sum()), 2) if not act_g.empty else None,
                "predicted": round(float(prd_g["value"].sum()), 2) if not prd_g.empty else None,
                "lower": round(float(prd_g["lower"].sum()), 2) if not prd_g.empty else None,
                "upper": round(float(prd_g["upper"].sum()), 2) if not prd_g.empty else None,
            })
    else:
        for r in rows:
            chart_series.append({
                "date": r.target_date.isoformat(),
                "actual": round(float(r.predicted_value), 2) if r.is_actual else None,
                "predicted": round(float(r.predicted_value), 2) if not r.is_actual else None,
                "lower": round(float(r.lower_bound), 2) if not r.is_actual else None,
                "upper": round(float(r.upper_bound), 2) if not r.is_actual else None,
            })

    total_pred = round(sum(float(p.predicted_value) for p in preds), 2)
    total_low = round(sum(float(p.lower_bound) for p in preds), 2)
    total_high = round(sum(float(p.upper_bound) for p in preds), 2)
    recent_daily_avg = float(np.mean([a.predicted_value for a in actuals[-30:]])) if actuals else 0.0
    pred_daily_avg = total_pred / max(len(preds), 1)
    implied_growth = round(((pred_daily_avg - recent_daily_avg) / max(recent_daily_avg, 1e-6)) * 100.0, 2) if recent_daily_avg > 0 else 0.0

    return {
        "run_id": run.id,
        "target": run.target,
        "horizon_days": run.horizon_days,
        "selected_model": run.selected_model,
        "metrics": run.metrics_json,
        "model_comparison": run.model_comparison,
        "assumptions": run.assumptions,
        "data_points": run.data_points,
        "created_at": run.created_at.isoformat(),
        "summary": {
            "projected_total": total_pred,
            "lower_bound": total_low,
            "upper_bound": total_high,
            "projected_daily_avg": round(pred_daily_avg, 2),
            "historical_daily_avg": round(recent_daily_avg, 2),
            "implied_growth_pct": implied_growth,
        },
        "series": chart_series,
    }


def get_latest_forecast(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    target: str = "revenue",
    horizon_days: int = 90,
) -> Dict[str, Any]:
    run = (
        db.query(ForecastRun)
        .filter(
            ForecastRun.workspace_id == workspace_id,
            ForecastRun.dataset_id == dataset.id,
            ForecastRun.target == target,
            ForecastRun.horizon_days == horizon_days,
        )
        .order_by(ForecastRun.created_at.desc())
        .first()
    )
    if not run:
        return train_and_forecast(db, workspace_id, dataset, target=target, horizon_days=horizon_days)
    return get_forecast_run_payload(db, run)
