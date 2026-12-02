from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"date", "Appliances", "lights", "T_out"}
EXPECTED_FEATURES = [
    "lag_1",
    "lag_6",
    "lag_144",
    "rolling_mean_6",
    "rolling_mean_144",
    "time_of_day_sin",
    "time_of_day_cos",
    "day_of_week_sin",
    "day_of_week_cos",
    "is_weekend",
]


@dataclass(frozen=True)
class DashboardData:
    readings: pd.DataFrame
    metadata: dict[str, Any]
    anomaly_threshold_wh: float


def make_supervised_features(readings: pd.DataFrame) -> pd.DataFrame:
    values = readings["Appliances"].astype(float)
    dates = readings["date"]
    features = pd.DataFrame(index=readings.index)
    features["lag_1"] = values.shift(1)
    features["lag_6"] = values.shift(6)
    features["lag_144"] = values.shift(144)
    features["rolling_mean_6"] = values.shift(1).rolling(window=6).mean()
    features["rolling_mean_144"] = values.shift(1).rolling(window=144).mean()
    minute_of_day = dates.dt.hour * 60 + dates.dt.minute
    features["time_of_day_sin"] = np.sin(2 * np.pi * minute_of_day / 1440)
    features["time_of_day_cos"] = np.cos(2 * np.pi * minute_of_day / 1440)
    features["day_of_week_sin"] = np.sin(2 * np.pi * dates.dt.day_of_week / 7)
    features["day_of_week_cos"] = np.cos(2 * np.pi * dates.dt.day_of_week / 7)
    features["is_weekend"] = (dates.dt.day_of_week >= 5).astype(int)
    return features


def load_dashboard_data(csv_path: Path, artifact_path: Path) -> DashboardData:
    if not csv_path.is_file():
        raise FileNotFoundError(
            f"Energy CSV not found at {csv_path}. Set ENERGY_DATA_PATH to its location."
        )
    if not artifact_path.is_file():
        raise FileNotFoundError(
            f"Model artifact not found at {artifact_path}. Set ENERGY_MODEL_PATH to its location."
        )

    readings = pd.read_csv(csv_path, parse_dates=["date"])
    missing_columns = REQUIRED_COLUMNS.difference(readings.columns)
    if missing_columns:
        raise ValueError(f"Energy CSV is missing required columns: {sorted(missing_columns)}")
    if readings["date"].isna().any():
        raise ValueError("Energy CSV contains an invalid timestamp.")
    if readings["date"].duplicated().any():
        raise ValueError("Energy CSV contains duplicate timestamps.")

    readings = readings.sort_values("date").reset_index(drop=True)
    intervals = readings["date"].diff().dropna()
    if not intervals.eq(pd.Timedelta(minutes=10)).all():
        raise ValueError(
            "Energy CSV must have regular 10-minute intervals; inspect gaps before using row-based lags."
        )

    bundle = joblib.load(artifact_path)
    required_bundle_keys = {"pipeline", "feature_names", "metadata", "anomaly_threshold_Wh"}
    missing_bundle_keys = required_bundle_keys.difference(bundle)
    if missing_bundle_keys:
        raise ValueError(f"Model artifact is missing required keys: {sorted(missing_bundle_keys)}")
    if bundle["feature_names"] != EXPECTED_FEATURES:
        raise ValueError("Model artifact feature order does not match the dashboard feature builder.")

    metadata = bundle["metadata"]
    test_start = pd.Timestamp(metadata["test_start"])
    test_end = pd.Timestamp(metadata["test_end"])
    features = make_supervised_features(readings)
    valid_features = features.notna().all(axis=1)
    test_mask = (
        valid_features
        & readings["date"].between(test_start, test_end, inclusive="both")
    )
    if not test_mask.any():
        raise ValueError("No complete readings were found in the model's held-out test period.")

    test_features = features.loc[test_mask, EXPECTED_FEATURES]
    predictions = bundle["pipeline"].predict(test_features)
    readings["predicted_Wh"] = np.nan
    readings.loc[test_mask, "predicted_Wh"] = predictions
    readings["baseline_Wh"] = np.nan
    baseline_feature = (
        "lag_144"
        if metadata["baseline_selected_on_validation"] == "same_time_yesterday_lag_144"
        else "lag_1"
    )
    readings.loc[test_mask, "baseline_Wh"] = features.loc[test_mask, baseline_feature]
    readings["residual_Wh"] = readings["Appliances"] - readings["predicted_Wh"]
    readings["absolute_error_Wh"] = readings["residual_Wh"].abs()
    threshold = float(bundle["anomaly_threshold_Wh"])
    readings["is_anomaly"] = readings["absolute_error_Wh"].gt(threshold).fillna(False)

    return DashboardData(
        readings=readings,
        metadata=metadata,
        anomaly_threshold_wh=threshold,
    )
