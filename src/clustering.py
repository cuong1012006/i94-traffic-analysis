from dataclasses import dataclass

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

from .features import SPLITS, TRAIN_END, assign_split


SELECTED_K = 2


@dataclass
class DayData:
    observed: pd.DataFrame
    profiles: pd.DataFrame
    shapes: pd.DataFrame
    counts: pd.Series
    holidays: pd.Series
    coverage: pd.DataFrame


@dataclass
class DayClusters:
    model: KMeans
    scores: pd.DataFrame
    elbow_k: int
    silhouette_k: int
    elbow_centers: pd.DataFrame
    assignments: pd.DataFrame
    summary: pd.DataFrame


def build_days(hourly: pd.DataFrame) -> DayData:
    time = hourly["date_time"].dt
    records = hourly.assign(date=time.normalize(), hour=time.hour)
    observed = records.pivot(index="date", columns="hour", values="traffic_volume").reindex(columns=range(24))
    counts = observed.notna().sum(axis=1)
    eligible = observed.loc[counts.ge(22)]
    profiles = eligible.interpolate(axis=1, limit_area="inside").ffill(axis=1).bfill(axis=1)
    sigma = profiles.std(axis=1, ddof=0).replace(0, 1)
    shapes = profiles.sub(profiles.mean(axis=1), axis=0).div(sigma, axis=0)
    holidays = records.drop_duplicates("date").set_index("date")["holiday"]
    coverage = pd.DataFrame({
        "observed_days": pd.Series(assign_split(observed.index)).value_counts(),
        "eligible_days": pd.Series(assign_split(shapes.index)).value_counts(),
    }).reindex(SPLITS).fillna(0).astype(int)
    return DayData(observed, profiles, shapes, counts, holidays, coverage)


def fit_day_clusters(days: DayData) -> DayClusters:
    train = days.shapes.loc[days.shapes.index < TRAIN_END]
    models, rows = {}, []
    with threadpool_limits(limits=1):
        for k in range(2, 9):
            model = KMeans(n_clusters=k, n_init=20, random_state=42).fit(train)
            models[k] = model
            rows.append({"k": k, "inertia": model.inertia_, "silhouette": silhouette_score(train, model.labels_)})
        selected = models[SELECTED_K]
        labels = selected.predict(days.shapes)
    scores = pd.DataFrame(rows).set_index("k")
    inertia = scores["inertia"]
    relative_drop = (inertia.iloc[0] - inertia) / (inertia.iloc[0] - inertia.iloc[-1])
    relative_k = (scores.index - scores.index.min()) / (scores.index.max() - scores.index.min())
    elbow = int((relative_drop - relative_k).idxmax())
    silhouette = int(scores["silhouette"].idxmax())

    morning_peak = int(selected.cluster_centers_[:, 7].argmax())
    day_types = {morning_peak: "Hai đỉnh sáng và chiều", 1 - morning_peak: "Cao từ trưa đến chiều"}
    assignments = pd.DataFrame({
        "cluster": labels,
        "hours_observed": days.counts.reindex(days.shapes.index),
        "is_weekend": days.shapes.index.day_of_week >= 5,
        "holiday": days.holidays.reindex(days.shapes.index),
    }, index=days.shapes.index)
    assignments["day_type"] = assignments["cluster"].map(day_types)
    train_labels = assignments.loc[train.index]
    summary = train_labels.assign(is_holiday=train_labels["holiday"].ne("None")).groupby("cluster").agg(
        days=("cluster", "size"), weekends=("is_weekend", "sum"), holidays=("is_holiday", "sum")
    )
    return DayClusters(selected, scores, elbow, silhouette, pd.DataFrame(models[elbow].cluster_centers_),
                       assignments, summary)
