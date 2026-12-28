"""Kiểm thử mô hình đã xuất và các route HTTP của trang I-94."""

import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace

import joblib
import pandas as pd
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.app import BUNDLE_PATH, app, daily_traffic, forecast, manual_forecast, sample
from api.observations import Observation, parse_csv


class TrafficWebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = joblib.load(BUNDLE_PATH)
        cls.request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bundle=cls.bundle)))
        cls.series = cls.bundle["forecast_inputs"].volume_t

    def test_same_input_from_three_sources(self):
        archive = forecast(self.series.index[-1].to_pydatetime(), self.request)
        manual = manual_forecast(Observation(at=archive["at"], **archive["observations"]), self.request)
        uploaded = parse_csv(self.bundle, sample(self.request).body)
        for result in (manual, uploaded):
            self.assertEqual(result["observations"], archive["observations"])
            self.assertEqual(result["target_at"], archive["target_at"])
            for pair, reference in zip(result["probabilities"], archive["probabilities"], strict=True):
                self.assertEqual(pair["level"], reference["level"])
                self.assertAlmostEqual(pair["value"], reference["value"], places=11)
        self.assertEqual(uploaded["history"], archive["history"])

    def test_new_year_and_missing_weather(self):
        obs = Observation(at="2025-12-31T23:00", volume_t=0)
        data = obs.features().iloc[0]
        self.assertEqual((data.next_hour, data.next_day_of_week, data.next_month), (0, 3, 1))
        result = manual_forecast(obs, self.request)
        self.assertEqual(result["target_at"], "2026-01-01T00:00:00")
        self.assertEqual(len(result["missing_features"]), 10)
        self.assertAlmostEqual(sum(item["value"] for item in result["probabilities"]), 1)

    def test_lags_ignore_order_and_do_not_fill_from_archive(self):
        raw = b"""date_time,traffic_volume,temp,rain_1h
2018-09-30 23:00,123,0,9831.3
2018-09-30 21:00,100,280,0
2018-09-23 23:00,93,290,3
2018-09-30 23:00,123,0,9831.3
"""
        result = parse_csv(self.bundle, raw)
        self.assertEqual(result["observed_hours"], 3)
        self.assertEqual(result["observations"]["volume_t_168"], 93)
        self.assertEqual(result["observations"]["volume_t_2"], 100)
        self.assertIsNone(result["observations"]["volume_t_1"])
        self.assertIsNone(result["observations"]["volume_t_24"])
        self.assertIsNone(result["observations"]["temp_c"])
        self.assertIsNone(result["observations"]["rain_1h"])
        self.assertIsNone(result["history"][-2]["volume"])
        self.assertEqual(len(result["history"]), 24)

    def test_csv_weather_and_duplicate_hours(self):
        raw = b"""date_time,traffic_volume,temp,clouds_all,weather_main,weather_description
2025-01-01 03:00,100,278.15,70,Rain,light rain
2025-01-01 03:00,100,280.15,90,Clouds,overcast clouds
"""
        row = parse_csv(self.bundle, raw)["observations"]
        self.assertEqual((row["temp_c"], row["clouds_all"], row["weather_main"]), (6, 80, "Rain"))

    def test_invalid_csv(self):
        for body in (b"", b"2025-12-31 23:00,5\n2025-12-31 23:00,6", b"2025-12-31 23:01,5",
                     b"2025-12-31 23:00,-1", b"invalid,2", b"\xff"):
            with self.subTest(body=body), self.assertRaises(HTTPException) as error:
                parse_csv(self.bundle, b"date_time,traffic_volume\n" + body)
            self.assertEqual(error.exception.status_code, 422)

    def test_reject_invalid_inputs_and_future_data(self):
        for kwargs in ({"volume_t": -1}, {"volume_t": 3, "cluster": 1},
                       {"volume_t": 3, "target_volume": 90}, {"volume_t": 2, "clouds_all": 110}):
            with self.assertRaises(ValidationError):
                Observation(at="2025-01-01T10:00", **kwargs)
        with self.assertRaises(HTTPException):
            manual_forecast(Observation(at="2025-01-01T10:15", volume_t=333), self.request)

    def test_day_coverage_and_comparison(self):
        coverage = self.series.resample("D").count()
        for count in (0, 21, 22, 24):
            date = coverage[coverage == count].index[0].date()
            record = daily_traffic(date, self.request)
            self.assertEqual(record["observed_hours"], count)
            self.assertEqual(record["total_24h"] is not None, count >= 22)
            prev = date - timedelta(days=7)
            self.assertEqual(record["previous_week"]["date"], prev.isoformat())
            for h, value in enumerate(record["previous_week"]["volumes"]):
                stamp = datetime.combine(prev, datetime.min.time()) + timedelta(hours=h)
                self.assertEqual(value, self.series.get(pd.Timestamp(stamp)))
            for h in record["hours"]:
                if not h["observed"]:
                    self.assertEqual(h["volume"] is not None, count >= 22)

    def test_http_startup_pages_assets_and_forecast(self):
        with TestClient(app) as client:
            for path in ("/", "/du-bao", "/danh-gia"):
                with self.subTest(path=path):
                    page = client.get(path)
                    self.assertEqual(page.status_code, 200)
                    self.assertIn("I-94", page.text)
            for file in ("app.js", "styles.css", "road.svg", "highway-blue-hour.webp"):
                self.assertEqual(client.get(f"/static/{file}").status_code, 200)
            reply = client.get("/api/metadata")
            self.assertEqual(reply.status_code, 200)
            meta = reply.json()
            self.assertEqual(client.get(f'/api/days/{meta["default_day"]}').status_code, 200)
            self.assertEqual(client.get("/api/evaluation").status_code, 200)
            archive = client.get("/api/forecast", params={"at": meta["last_at"]})
            self.assertEqual(archive.status_code, 200)
            csv = client.get("/api/sample.csv")
            upload = client.post("/api/forecast/csv", content=csv.content, headers={"Content-Type": "text/csv"})
            self.assertEqual(upload.status_code, 200)
            self.assertEqual(upload.json()["level"], archive.json()["level"])
            self.assertEqual(upload.json()["target_at"], archive.json()["target_at"])


if __name__ == "__main__":
    unittest.main()
