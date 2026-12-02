from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from energy_dashboard.data import DashboardData


def parse_date_filters(
    args: Any,
    readings: pd.DataFrame,
) -> tuple[str, str]:
    default_start = readings["date"].min().date().isoformat()
    default_end = readings["date"].max().date().isoformat()
    start = args.get("from_date", default_start)
    end = args.get("to_date", default_end)
    try:
        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end)
    except (TypeError, ValueError) as exc:
        raise ValueError("Choose valid start and end dates.") from exc
    if start_date > end_date:
        raise ValueError("The start date must be on or before the end date.")
    return start_date.isoformat(), end_date.isoformat()


def filter_readings(
    readings: pd.DataFrame,
    start: str,
    end: str,
) -> pd.DataFrame:
    start_at = pd.Timestamp(start)
    end_exclusive = pd.Timestamp(end) + pd.Timedelta(days=1)
    return readings.loc[
        readings["date"].ge(start_at) & readings["date"].lt(end_exclusive)
    ].copy()


def build_overview(readings: pd.DataFrame) -> dict[str, Any]:
    if readings.empty:
        return {
            "total_kwh": 0.0,
            "average_wh": None,
            "peak_wh": None,
            "peak_timestamp": None,
            "anomaly_count": 0,
            "daily_labels": [],
            "daily_kwh": [],
            "daily_anomaly_counts": [],
        }

    daily = readings.assign(day=readings["date"].dt.strftime("%Y-%m-%d")).groupby("day")
    peak = readings.loc[readings["Appliances"].idxmax()]
    daily_energy = daily["Appliances"].sum().div(1000)
    daily_anomalies = daily["is_anomaly"].sum()
    daily_anomalies = daily_anomalies.reindex(daily_energy.index, fill_value=0)
    return {
        "total_kwh": float(readings["Appliances"].sum() / 1000),
        "average_wh": float(readings["Appliances"].mean()),
        "peak_wh": float(peak["Appliances"]),
        "peak_timestamp": peak["date"].strftime("%Y-%m-%d %H:%M"),
        "anomaly_count": int(readings["is_anomaly"].sum()),
        "daily_labels": daily_energy.index.tolist(),
        "daily_kwh": daily_energy.round(3).tolist(),
        "daily_anomaly_counts": daily_anomalies.astype(int).tolist(),
    }


def build_patterns(readings: pd.DataFrame) -> dict[str, Any]:
    if readings.empty:
        return {
            "hour_labels": [],
            "hour_means": [],
            "weekday_labels": [],
            "weekday_means": [],
            "temperature_points": [],
        }

    by_hour = readings.assign(hour=readings["date"].dt.hour).groupby("hour")["Appliances"].mean()
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    by_weekday = readings.assign(
        weekday=readings["date"].dt.day_name()
    ).groupby("weekday")["Appliances"].mean().reindex(weekday_order).dropna()
    daily = (
        readings.assign(day=readings["date"].dt.strftime("%Y-%m-%d"))
        .groupby("day")
        .agg(outdoor_temp=("T_out", "mean"), appliance_wh=("Appliances", "mean"))
        .dropna()
    )
    points = [
        {
            "x": round(float(row.outdoor_temp), 2),
            "y": round(float(row.appliance_wh), 2),
            "day": day,
        }
        for day, row in daily.iterrows()
    ]
    return {
        "hour_labels": [str(hour).zfill(2) for hour in by_hour.index],
        "hour_means": by_hour.round(2).tolist(),
        "weekday_labels": by_weekday.index.tolist(),
        "weekday_means": by_weekday.round(2).tolist(),
        "temperature_points": points,
    }


def build_forecast(data: DashboardData, readings: pd.DataFrame) -> dict[str, Any]:
    holdout = readings.loc[readings["predicted_Wh"].notna()].copy()
    if holdout.empty:
        return {
            "count": 0,
            "mae_wh": None,
            "baseline_mae_wh": None,
            "mae_improvement_percent": None,
            "rmse_wh": None,
            "flagged_count": 0,
            "baseline_name": "Selected baseline",
            "threshold_wh": data.anomaly_threshold_wh,
            "hourly_labels": [],
            "hourly_actual": [],
            "hourly_predicted": [],
            "hourly_baseline": [],
            "hourly_residuals": [],
            "alerts": [],
        }

    error = holdout["residual_Wh"].to_numpy(dtype=float)
    baseline_error = (
        holdout["Appliances"] - holdout["baseline_Wh"]
    ).to_numpy(dtype=float)
    model_mae = float(np.mean(np.abs(error)))
    baseline_mae = float(np.mean(np.abs(baseline_error)))
    hourly = holdout.set_index("date").resample("1h").agg(
        actual_wh=("Appliances", "mean"),
        predicted_wh=("predicted_Wh", "mean"),
        baseline_wh=("baseline_Wh", "mean"),
        residual_wh=("residual_Wh", "mean"),
    ).dropna()
    alerts = holdout.loc[holdout["is_anomaly"]].sort_values(
        "absolute_error_Wh", ascending=False
    ).head(50)
    alert_rows = [
        {
            "timestamp": row.date.strftime("%Y-%m-%d %H:%M"),
            "actual_wh": float(row.Appliances),
            "predicted_wh": float(row.predicted_Wh),
            "residual_wh": float(row.residual_Wh),
            "absolute_error_wh": float(row.absolute_error_Wh),
        }
        for row in alerts.itertuples()
    ]
    return {
        "count": int(len(holdout)),
        "mae_wh": model_mae,
        "baseline_mae_wh": baseline_mae,
        "mae_improvement_percent": (
            100 * (baseline_mae - model_mae) / baseline_mae
            if baseline_mae
            else None
        ),
        "rmse_wh": float(np.sqrt(np.mean(np.square(error)))),
        "flagged_count": int(holdout["is_anomaly"].sum()),
        "baseline_name": (
            "Same time yesterday"
            if data.metadata["baseline_selected_on_validation"]
            == "same_time_yesterday_lag_144"
            else "Previous interval (persistence)"
        ),
        "threshold_wh": data.anomaly_threshold_wh,
        "hourly_labels": hourly.index.strftime("%Y-%m-%d %H:%M").tolist(),
        "hourly_actual": hourly["actual_wh"].round(2).tolist(),
        "hourly_predicted": hourly["predicted_wh"].round(2).tolist(),
        "hourly_baseline": hourly["baseline_wh"].round(2).tolist(),
        "hourly_residuals": hourly["residual_wh"].round(2).tolist(),
        "alerts": alert_rows,
    }
