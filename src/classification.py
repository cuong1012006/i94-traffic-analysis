from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from .features import (
    CATEGORICAL_FEATURES, FORECAST_FEATURES, NUMERIC_FEATURES, ForecastData, assign_split,
)


CLASS_IDS = [0, 1, 2]
CLASS_NAMES = ["Thấp", "Vừa", "Cao"]
HIGH_CLASS = 2


@dataclass
class Classifiers:
    models: dict[str, Pipeline]
    cutoffs: np.ndarray


@dataclass
class ForecastReport:
    classifiers: Classifiers
    selected_name: str
    evaluation: dict


def classify(volume, cutoffs: np.ndarray) -> np.ndarray:
    return np.searchsorted(cutoffs, volume, side="left")


def fit_classifiers(data: ForecastData) -> Classifiers:
    train = data.samples.loc[assign_split(data.samples["target_at"]) == "Train"]
    cutoffs = train["target_volume"].quantile([0.33, 0.67]).to_numpy()
    if not np.isfinite(cutoffs).all() or not cutoffs[0] < cutoffs[1]:
        raise ValueError("Cần đủ dữ liệu train để xác định hai mốc lưu lượng khác nhau.")
    x_train = train.loc[:, FORECAST_FEATURES]
    y_train = classify(train["target_volume"], cutoffs)
    specs = [
        ("Logistic Regression", LogisticRegression(max_iter=1500), StandardScaler()),
        ("Random Forest", RandomForestClassifier(
            n_estimators=200, min_samples_leaf=2, random_state=42, n_jobs=2
        ), "passthrough"),
    ]
    models = {}
    with threadpool_limits(limits=2):
        for name, estimator, scaler in specs:
            preprocessing = ColumnTransformer([
                ("numeric", Pipeline([
                    ("imputer", SimpleImputer(strategy="median")), ("scaler", scaler),
                ]), NUMERIC_FEATURES),
                ("categorical", Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore")),
                ]), CATEGORICAL_FEATURES),
            ])
            models[name] = Pipeline([("preprocess", preprocessing), ("classifier", estimator)]).fit(x_train, y_train)
    return Classifiers(models, cutoffs)


def evaluate(samples: pd.DataFrame, classifiers: Classifiers) -> list[dict]:
    common = samples.loc[samples["weekly_target_volume"].notna()]
    if common.empty:
        raise ValueError("Tập đánh giá không có cặp giờ chung cho baseline tuần trước.")
    cutoffs = classifiers.cutoffs
    actual = classify(common["target_volume"], cutoffs)
    predictions = {
        "Giữ mức hiện tại": classify(common["volume_t"], cutoffs),
        "Cùng giờ tuần trước": classify(common["weekly_target_volume"], cutoffs),
    }
    with threadpool_limits(limits=2):
        for name, model in classifiers.models.items():
            predictions[name] = model.predict(common[FORECAST_FEATURES])
    return [
        {
            "method": name,
            "samples": len(actual),
            "macro_f1": float(f1_score(actual, guess, labels=CLASS_IDS, average="macro", zero_division=0)),
            "recall_high": float(recall_score(actual == HIGH_CLASS, guess == HIGH_CLASS, zero_division=0)),
            "confusion_matrix": confusion_matrix(actual, guess, labels=CLASS_IDS).tolist(),
        }
        for name, guess in predictions.items()
    ]


def fit_and_evaluate(data: ForecastData) -> ForecastReport:
    classifiers = fit_classifiers(data)
    split = assign_split(data.samples["target_at"])
    validation = evaluate(data.samples.loc[split == "Validation"], classifiers)
    chosen = max(
        (row for row in validation if row["method"] in classifiers.models),
        key=lambda row: row["macro_f1"],
    )
    return ForecastReport(classifiers, chosen["method"], {
        "validation": validation,
        "test": evaluate(data.samples.loc[split == "Test"], classifiers),
    })
