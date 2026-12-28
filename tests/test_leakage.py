import unittest

import numpy as np
import pandas as pd

from src.anomaly import SCORE_COLUMNS, score_days
from src.classification import fit_classifiers
from src.cleaning import HOUR, load_and_clean
from src.clustering import build_days, fit_day_clusters
from src.features import (
    FORECAST_FEATURES, NUMERIC_FEATURES, TRAIN_END, VALIDATION_END, VOLUME_LAGS, build_forecast_data,
)


class LeakageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hourly, cls.checks = load_and_clean()

    def test_splits_follow_target_hour_across_year_boundary(self):
        data = build_forecast_data(self.hourly)
        expected_targets = data.samples.index + HOUR
        self.assertTrue((expected_targets == data.samples["target_at"]).all())
        self.assertEqual(len(data.samples), self.checks["valid_next_hours"])
        for first_target, split_name in ((TRAIN_END, "Validation"), (VALIDATION_END, "Test")):
            row = data.samples.loc[first_target - HOUR]
            self.assertEqual(row["split"], split_name)
            self.assertEqual(row["target_at"], first_target)
        train = data.samples["split"].eq("Train")
        self.assertTrue(data.samples.loc[train, "target_at"].lt(TRAIN_END).all())
        self.assertEqual(list(data.inputs.columns), FORECAST_FEATURES)
        self.assertFalse({"cluster", "target_volume", "target_at", "weekly_target_volume"} & set(data.inputs.columns))

    def test_gaps_and_lags_use_clock_time(self):
        hourly = self.hourly.iloc[:18].copy().reset_index(drop=True)
        missing = hourly.loc[3, "date_time"]
        hourly = hourly.drop(index=3)
        data = build_forecast_data(hourly)
        self.assertNotIn(missing - HOUR, data.samples.index)
        self.assertTrue(pd.isna(data.inputs.at[missing + HOUR, "volume_t_1"]))
        volume = hourly.set_index("date_time")["traffic_volume"]
        for col, lag in VOLUME_LAGS.items():
            expected = volume.reindex(data.inputs.index - lag * HOUR)
            np.testing.assert_allclose(data.inputs[col], expected, equal_nan=True)

    def test_future_volumes_and_weather_do_not_change_existing_features(self):
        split = TRAIN_END + 6 * HOUR
        original = build_forecast_data(self.hourly)
        perturbed = self.hourly.copy()
        later = perturbed["date_time"].gt(split)
        perturbed.loc[later, ["traffic_volume", "temp"]] += 9000
        perturbed.loc[later, "weather_main"] = "Future weather"
        modified = build_forecast_data(perturbed)
        pd.testing.assert_frame_equal(original.inputs.loc[:split], modified.inputs.loc[:split])

    def test_test_and_validation_do_not_fit_classifier_or_imputers(self):
        # Hai tuần đủ mốc giờ trước ranh giới cho các phép đối chiếu mốc trễ.
        window = self.hourly.loc[self.hourly["date_time"].between(
            TRAIN_END - 14 * 24 * HOUR, TRAIN_END + 10 * 24 * HOUR
        )].copy()
        initial = build_forecast_data(window)
        baseline = fit_classifiers(initial)
        later = window["date_time"].ge(TRAIN_END)
        window.loc[later, ["traffic_volume", "temp"]] += 10_000
        window.loc[later, "weather_main"] = "Exclusive to evaluation"
        changed = fit_classifiers(build_forecast_data(window))
        train = initial.samples.loc[initial.samples["split"].eq("Train")]
        np.testing.assert_allclose(baseline.cutoffs, train["target_volume"].quantile([0.33, 0.67]))
        np.testing.assert_array_equal(baseline.cutoffs, changed.cutoffs)
        for name, model in baseline.models.items():
            steps = model["preprocess"].named_transformers_
            changed_steps = changed.models[name]["preprocess"].named_transformers_
            np.testing.assert_allclose(steps["numeric"]["imputer"].statistics_, train[NUMERIC_FEATURES].median())
            np.testing.assert_allclose(steps["numeric"]["imputer"].statistics_,
                                       changed_steps["numeric"]["imputer"].statistics_)
            np.testing.assert_array_equal(steps["categorical"]["imputer"].statistics_,
                                          changed_steps["categorical"]["imputer"].statistics_)
            self.assertNotIn("Exclusive to evaluation", steps["categorical"]["onehot"].categories_[3])
            if name == "Logistic Regression":
                np.testing.assert_allclose(steps["numeric"]["scaler"].mean_,
                                           changed_steps["numeric"]["scaler"].mean_)
            np.testing.assert_allclose(model.predict_proba(train[FORECAST_FEATURES]),
                                       changed.models[name].predict_proba(train[FORECAST_FEATURES]))

    def test_test_and_validation_do_not_fit_clusters_or_anomaly_thresholds(self):
        original_days = build_days(self.hourly)
        original_clusters = fit_day_clusters(original_days)
        original = score_days(self.hourly, original_days, original_clusters)
        altered = self.hourly.copy()
        later = altered["date_time"].ge(TRAIN_END)
        altered.loc[later, "traffic_volume"] += altered.loc[later, "date_time"].dt.hour * 500
        altered_days = build_days(altered)
        altered_clusters = fit_day_clusters(altered_days)
        shifted = score_days(altered, altered_days, altered_clusters)
        np.testing.assert_allclose(original_clusters.model.cluster_centers_, altered_clusters.model.cluster_centers_)
        pd.testing.assert_frame_equal(original_clusters.scores, altered_clusters.scores)
        pd.testing.assert_series_equal(original.references, shifted.references)
        pd.testing.assert_series_equal(original.thresholds, shifted.thresholds)
        train = original.days.loc[original.days.index < TRAIN_END]
        pd.testing.assert_series_equal(original.thresholds, train[SCORE_COLUMNS].quantile(0.95))
