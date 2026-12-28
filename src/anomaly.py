from dataclasses import dataclass

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .clustering import DayClusters, DayData
from .features import SPLITS, TRAIN_END, assign_split


SCORE_COLUMNS = ["shape_distance", "volume_deviation_abs"]


@dataclass
class AnomalyReport:
    days: pd.DataFrame
    references: pd.Series
    thresholds: pd.Series
    summary: pd.DataFrame


def score_days(hourly: pd.DataFrame, days: DayData, clusters: DayClusters) -> AnomalyReport:
    with threadpool_limits(limits=1):
        distances = clusters.model.transform(days.shapes)
    result = clusters.assignments.assign(
        total_volume=days.profiles.sum(axis=1), shape_distance=distances.min(axis=1)
    )
    train = result.index < TRAIN_END
    references = result.loc[train].groupby("cluster")["total_volume"].median()
    typical = result["cluster"].map(references)
    if not typical.gt(0).all():
        raise ValueError("Cần trung vị tổng lưu lượng dương trên tập train cho mỗi cụm.")
    result["cluster_median_volume"] = typical
    result["volume_deviation"] = result["total_volume"].sub(typical).div(typical)
    result["volume_deviation_abs"] = result["volume_deviation"].abs()
    thresholds = result.loc[train, SCORE_COLUMNS].quantile(0.95)
    result["shape_flag"] = result["shape_distance"].gt(thresholds["shape_distance"])
    result["volume_flag"] = result["volume_deviation_abs"].gt(thresholds["volume_deviation_abs"])
    result["both_flags"] = result["shape_flag"] & result["volume_flag"]
    result["is_anomaly"] = result["shape_flag"] | result["volume_flag"]
    result["flag_type"] = np.select(
        [result["both_flags"], result["shape_flag"], result["volume_flag"]],
        ["Cả hai", "Chỉ hình dạng", "Chỉ tổng lưu lượng"], default="Trong ngưỡng",
    )
    result["split"] = assign_split(result.index)

    observed = hourly.assign(date=hourly["date_time"].dt.normalize())
    observed = observed.loc[observed["date"].isin(result.index)]
    weather_counts = observed.groupby(["date", "weather_main"]).size().rename("hours").reset_index()
    result["dominant_weather"] = (
        weather_counts.sort_values(["hours", "weather_main"], ascending=[False, True])
        .drop_duplicates("date").set_index("date")["weather_main"]
    )
    precipitation = observed.groupby("date")[["rain_1h", "snow_1h"]].sum(min_count=1)
    result["observed_rain"] = precipitation["rain_1h"]
    result["observed_snow"] = precipitation["snow_1h"]
    summary = result.groupby("split", observed=True).agg(
        days=("is_anomaly", "size"), shape_flags=("shape_flag", "sum"),
        volume_flags=("volume_flag", "sum"), both=("both_flags", "sum"), flagged=("is_anomaly", "sum"),
    ).reindex(SPLITS, fill_value=0)
    return AnomalyReport(result, references, thresholds, summary)
