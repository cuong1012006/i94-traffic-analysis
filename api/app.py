from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from src.cleaning import HOUR
from src.features import TRAIN_END
from src.paths import MODEL_PATH, WEB_DIR

from .observations import CSV_LIMIT, Observation, parse_csv, predict, validate_hour


STATIC_DIR = WEB_DIR
BUNDLE_PATH = MODEL_PATH


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not BUNDLE_PATH.is_file():
        raise RuntimeError("Thiếu mô hình. Hãy chạy python -m src.pipeline từ thư mục dự án.")
    bundle = joblib.load(BUNDLE_PATH)
    if bundle.get("version") != 1:
        raise RuntimeError("Phiên bản gói web không tương thích với ứng dụng.")
    app.state.bundle = bundle
    features = bundle["forecast_inputs"]
    targets = features.index + HOUR
    train = (targets < TRAIN_END) & targets.isin(features.index)
    app.state.max_observed = int(features.loc[train, "volume_t"].max())
    yield


app = FastAPI(title="Phân tích lưu lượng I-94", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
@app.get("/du-bao", include_in_schema=False)
@app.get("/danh-gia", include_in_schema=False)
def page():
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/metadata")
def metadata(request: Request):
    bundle = request.app.state.bundle
    times = bundle["forecast_inputs"].index
    return {
        "first_at": times[0].isoformat(),
        "last_at": times[-1].isoformat(),
        "default_day": bundle["day_profiles"].index[-1].date().isoformat(),
        "model_name": bundle["model_name"],
        "class_names": bundle["class_names"],
        "cutoffs": bundle["cutoffs"],
        "max_observed": request.app.state.max_observed,
    }


def observed_counts(volumes: pd.Series) -> list[int | None]:
    return [int(volume) if pd.notna(volume) else None for volume in volumes]


@app.get("/api/days/{requested_day}")
def daily_traffic(requested_day: date, request: Request):
    bundle = request.app.state.bundle
    volume = bundle["forecast_inputs"]["volume_t"]
    day = pd.Timestamp(requested_day)
    if day < volume.index[0].normalize() or day > volume.index[-1].normalize():
        raise HTTPException(404, "Ngày này nằm ngoài khoảng thời gian của CSV.")

    week_start = day - pd.Timedelta(days=day.day_of_week)
    week_hours = pd.date_range(week_start, periods=168, freq="h")
    week_observed = volume.reindex(week_hours)
    day_start = day.day_of_week * 24
    observed = week_observed.iloc[day_start:day_start + 24]
    available = observed.notna().to_numpy()
    count = int(available.sum())
    has_profile = day in bundle["day_profiles"].index
    profile = bundle["day_profiles"].loc[day] if has_profile else None
    day_info = bundle["day_metadata"].loc[day] if has_profile else None
    holiday = bundle["day_holidays"].get(day, "None")
    previous_day = day - pd.Timedelta(days=7)
    previous_hours = volume.reindex(pd.date_range(previous_day, periods=24, freq="h"))
    previous_profile = bundle["day_profiles"]
    previous_total = (float(previous_profile.loc[previous_day].sum())
                      if previous_day in previous_profile.index else None)
    return {
        "date": requested_day.isoformat(),
        "observed_hours": count,
        "observed_total": int(observed.sum()) if count else None,
        "total_24h": float(profile.sum()) if has_profile else None,
        "cluster": int(day_info["cluster"]) if has_profile else None,
        "day_type": day_info["day_type"] if has_profile else None,
        "anomaly": day_info["flag_type"] if has_profile else None,
        "holiday": holiday if holiday != "None" else None,
        "previous_week": {
            "date": previous_day.date().isoformat(),
            "volumes": observed_counts(previous_hours),
            "total_24h": previous_total,
        },
        "week": [
            {
                "date": week_hours[start].date().isoformat(),
                "volumes": observed_counts(week_observed.iloc[start:start + 24]),
            }
            for start in range(0, len(week_hours), 24)
        ],
        "hours": [
            {
                "hour": hour,
                "volume": float(observed.iloc[hour]) if is_observed else (
                    float(profile.iloc[hour]) if has_profile else None
                ),
                "observed": bool(is_observed),
            }
            for hour, is_observed in enumerate(available)
        ],
    }


@app.get("/api/forecast")
def forecast(at: datetime, request: Request):
    validate_hour(at)
    bundle = request.app.state.bundle
    features = bundle["forecast_inputs"]
    stamp = pd.Timestamp(at)
    if stamp not in features.index:
        raise HTTPException(404, "CSV thiếu bản ghi tại giờ đã chọn.")

    history_hours = pd.date_range(end=stamp, periods=24, freq="h")
    history_volumes = observed_counts(features["volume_t"].reindex(history_hours))
    history = [
        {"at": hour.isoformat(), "volume": volume}
        for hour, volume in zip(history_hours, history_volumes, strict=True)
    ]
    return predict(bundle, features.loc[[stamp]], history, "archive")


@app.post("/api/forecast/manual")
def manual_forecast(observation: Observation, request: Request):
    validate_hour(observation.at)
    return predict(request.app.state.bundle, observation.features(), [], "manual")


@app.post("/api/forecast/csv")
async def file_forecast(request: Request):
    if request.headers.get("content-type", "").split(";")[0].lower() != "text/csv":
        raise HTTPException(415, "Gửi tệp CSV với Content-Type text/csv.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > CSV_LIMIT:
            raise HTTPException(413, "Tệp vượt quá 5 MB. Hãy giữ lại các giờ gần nhất.")
        data.extend(chunk)
    return await run_in_threadpool(parse_csv, request.app.state.bundle, data)


@app.get("/api/sample.csv")
def sample(request: Request):
    features = request.app.state.bundle["forecast_inputs"]
    recent = features.loc[features.index[-1] - timedelta(days=7):,
                          ["volume_t", "temp", "rain_1h", "snow_1h", "clouds_all",
                           "weather_main", "weather_description"]]
    csv_data = recent.rename(columns={"volume_t": "traffic_volume"}).to_csv(
        index_label="date_time", date_format="%Y-%m-%d %H:%M:%S"
    )
    return Response(csv_data, media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="I94-mau-2018.csv"'
    })


@app.get("/api/evaluation")
def evaluation(request: Request):
    bundle = request.app.state.bundle
    return {
        "model_name": bundle["model_name"],
        "class_names": bundle["class_names"],
        "cutoffs": bundle["cutoffs"],
        "valid_pairs": bundle["valid_pairs"],
        "splits": bundle["evaluation"],
    }
