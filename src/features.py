from dataclasses import dataclass

import pandas as pd

from .cleaning import CATEGORICAL_WEATHER, HOUR, NUMERIC_WEATHER


TRAIN_END = pd.Timestamp("2017-01-01")
VALIDATION_END = pd.Timestamp("2018-01-01")
TEST_END = pd.Timestamp("2019-01-01")
SPLITS = ("Train", "Validation", "Test")
VOLUME_LAGS = {"volume_t": 0, "volume_t_1": 1, "volume_t_2": 2, "volume_t_24": 24, "volume_t_168": 168}
NUMERIC_FEATURES = list(VOLUME_LAGS) + NUMERIC_WEATHER
CALENDAR_FEATURES = ["next_hour", "next_day_of_week", "next_month"]
CATEGORICAL_FEATURES = CALENDAR_FEATURES + CATEGORICAL_WEATHER
FORECAST_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def assign_split(times) -> pd.Categorical:
    return pd.cut(
        pd.DatetimeIndex(times),
        bins=[pd.Timestamp.min, TRAIN_END, VALIDATION_END, TEST_END],
        labels=SPLITS,
        right=False,
    )


def next_calendar(target_at) -> dict:
    return {
        "next_hour": target_at.hour,
        "next_day_of_week": target_at.day_of_week,
        "next_month": target_at.month,
    }


@dataclass
class ForecastData:
    inputs: pd.DataFrame
    samples: pd.DataFrame
    coverage: pd.DataFrame


def build_forecast_data(hourly: pd.DataFrame) -> ForecastData:
    lookup = hourly.set_index("date_time").sort_index()
    if not lookup.index.is_unique:
        raise ValueError("Cần gộp các bản ghi trùng giờ trước khi tạo đặc trưng.")
    volume = lookup["traffic_volume"]
    inputs = lookup[NUMERIC_WEATHER + CATEGORICAL_WEATHER].copy()
    inputs.index.name = "feature_at"
    for key, lag in VOLUME_LAGS.items():
        inputs[key] = volume.reindex(lookup.index - lag * HOUR).to_numpy()
    target_at = lookup.index + HOUR
    inputs = inputs.assign(**next_calendar(target_at)).loc[:, FORECAST_FEATURES]

    samples = inputs.assign(
        target_at=target_at,
        target_volume=volume.reindex(target_at).to_numpy(),
        weekly_target_volume=volume.reindex(target_at - 168 * HOUR).to_numpy(),
    ).dropna(subset=["target_volume"])
    samples["split"] = assign_split(samples["target_at"])
    if samples["split"].isna().any():
        raise ValueError("Có mốc dự báo hợp lệ nằm ngoài giai đoạn phân tập của đồ án.")
    coverage = (
        samples.groupby("split", observed=True)["weekly_target_volume"]
        .agg(pairs="size", common_pairs="count").reindex(SPLITS, fill_value=0)
    )
    return ForecastData(inputs, samples, coverage)
