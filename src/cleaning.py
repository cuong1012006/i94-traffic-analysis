from pathlib import Path

import pandas as pd

from .paths import RAW_CSV


NUMERIC_WEATHER = ["temp", "rain_1h", "snow_1h", "clouds_all"]
CATEGORICAL_WEATHER = ["weather_main", "weather_description"]
COLUMNS = ["holiday", *NUMERIC_WEATHER, *CATEGORICAL_WEATHER, "date_time", "traffic_volume"]
HOUR = pd.Timedelta(hours=1)


def load_and_clean(csv_path: Path = RAW_CSV) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(csv_path, keep_default_na=False, na_values=[""])
    if not raw.columns.is_unique or set(raw.columns) != set(COLUMNS):
        raise ValueError("CSV cần đủ các cột trong bộ dữ liệu Metro Interstate Traffic Volume.")
    timestamps = pd.to_datetime(raw["date_time"], format="%Y-%m-%d %H:%M:%S", errors="raise")
    if timestamps.empty or not timestamps.eq(timestamps.dt.floor("h")).all():
        raise ValueError("CSV cần có ít nhất một mốc đầu giờ và không có thời điểm không hợp lệ.")

    source = raw.assign(date_time=timestamps)
    invalid_temp = source["temp"].eq(0)
    invalid_rain = source["rain_1h"].eq(9831.3)
    source["temp"] = source["temp"].mask(invalid_temp)
    source["rain_1h"] = source["rain_1h"].mask(invalid_rain)

    by_hour = source.groupby("date_time", sort=True)
    volume_by_hour = by_hour["traffic_volume"]
    if not volume_by_hour.size().eq(volume_by_hour.count()).all() or not volume_by_hour.nunique().eq(1).all():
        raise ValueError("Có giờ thiếu lưu lượng hoặc có nhiều giá trị lưu lượng khác nhau.")

    weather_keys = ["date_time", *CATEGORICAL_WEATHER]
    reports = source[weather_keys].copy()
    reports["pair_count"] = reports.groupby(weather_keys, sort=False, dropna=False)["date_time"].transform("size")
    weather_by_hour = (
        reports.sort_values("pair_count", ascending=False, kind="stable")
        .drop_duplicates("date_time").set_index("date_time")[CATEGORICAL_WEATHER]
    )
    hourly = by_hour[NUMERIC_WEATHER].median()
    hourly["traffic_volume"] = volume_by_hour.first()
    hourly = hourly.join(weather_by_hour).reset_index()

    has_label = source["holiday"].notna() & source["holiday"].ne("None")
    holidays = source.loc[has_label, ["date_time", "holiday"]].copy()
    if not holidays["date_time"].dt.hour.eq(0).all():
        raise ValueError("Nhãn lễ ở ngoài mốc 00:00.")
    holidays["date"] = holidays["date_time"].dt.normalize()
    holiday_lookup = holidays.drop_duplicates(["date", "holiday"]).set_index("date")["holiday"]
    if not holiday_lookup.index.is_unique:
        raise ValueError("Một ngày có nhiều nhãn lễ khác nhau.")
    hourly["holiday"] = hourly["date_time"].dt.normalize().map(holiday_lookup).fillna("None")
    hourly = hourly.loc[:, COLUMNS]

    times = hourly["date_time"]
    gaps = times.diff().loc[lambda elapsed: elapsed.gt(HOUR)]
    checks = {
        "raw_rows": len(raw),
        "observed_hours": len(hourly),
        "merged_rows": len(raw) - len(hourly),
        "invalid_temperature_rows": int(invalid_temp.sum()),
        "missing_temperature_hours": int(hourly["temp"].isna().sum()),
        "invalid_rain_rows": int(invalid_rain.sum()),
        "missing_rain_hours": int(hourly["rain_1h"].isna().sum()),
        "holiday_days": len(holiday_lookup),
        "holiday_hours": int(hourly["holiday"].ne("None").sum()),
        "gaps": len(gaps),
        "missing_hours": int((gaps // HOUR - 1).sum()),
        "valid_next_hours": int((times + HOUR).isin(times).sum()),
        "first_at": times.iloc[0].isoformat(),
        "last_at": times.iloc[-1].isoformat(),
    }
    return hourly, checks
