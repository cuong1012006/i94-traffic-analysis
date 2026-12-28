"""Tạo đúng các đặc trưng trong notebook, dùng riêng nguồn do người dùng chọn."""

import csv
import io
from collections import Counter
from datetime import datetime, timedelta
from statistics import median
from typing import Annotated, Literal

import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.cleaning import NUMERIC_WEATHER
from src.features import VOLUME_LAGS, next_calendar


CSV_LIMIT = 5 * 1024 * 1024
VCount = Annotated[int, Field(ge=0, le=99999)]
RainOrSnow = Annotated[float, Field(ge=0, le=1000)]
Group = Literal["Clouds", "Clear", "Rain", "Drizzle", "Mist", "Fog", "Thunderstorm", "Haze", "Snow", "Squall", "Smoke"]


def validate_hour(at: datetime):
    if at.tzinfo is not None or at.minute or at.second or at.microsecond or not 1900 <= at.year <= 2200:
        raise HTTPException(422, "Dùng mốc đầu giờ tại Minnesota, năm 1900–2200, không kèm múi giờ.")


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    at: datetime
    volume_t: VCount
    volume_t_1: VCount | None = None
    volume_t_2: VCount | None = None
    volume_t_24: VCount | None = None
    volume_t_168: VCount | None = None
    temp_c: float | None = Field(None, ge=-100, le=70)
    rain_1h: RainOrSnow | None = None
    snow_1h: RainOrSnow | None = None
    clouds_all: float | None = Field(None, ge=0, le=100)
    weather_main: Group | None = None
    weather_description: str | None = Field(None, max_length=80)

    def features(self) -> pd.DataFrame:
        # Không dùng bất kỳ giờ nào từ kho lịch sử để điền số liệu mới.
        target = self.at + timedelta(hours=1)
        row = self.model_dump(exclude={"at", "temp_c"})
        row["temp"] = None if self.temp_c is None else round(self.temp_c + 273.15, 8)
        row.update(next_calendar(pd.Timestamp(target)))
        values = {key: (float("nan") if val is None else val) for key, val in row.items()}
        return pd.DataFrame([values], index=pd.DatetimeIndex([self.at], name="feature_at"))


def predict(bundle, inputs: pd.DataFrame, history: list, source: str):
    model = bundle["forecast_model"]
    inputs = inputs.loc[:, model.feature_names_in_]
    probabilities = model.predict_proba(inputs)[0]
    names = bundle["class_names"]
    at = inputs.index[0]
    fields = inputs.iloc[0].to_dict()
    fields = {k: None if pd.isna(v) else v for k, v in fields.items() if not k.startswith("next_")}
    temp = fields.pop("temp")
    fields["temp_c"] = None if temp is None else round(temp - 273.15, 8)
    return {
        "source": source,
        "at": at.isoformat(),
        "target_at": (at + timedelta(hours=1)).isoformat(),
        "level": names[int(model.classes_[probabilities.argmax()])],
        "model_name": bundle["model_name"],
        "volume_at": int(fields["volume_t"]),
        "weather_at": fields["weather_main"],
        "observations": fields,
        "history": history,
        "missing_features": inputs.columns[inputs.isna().iloc[0]].tolist(),
        "probabilities": [
            {"level": names[int(code)], "value": float(p)}
            for code, p in zip(model.classes_, probabilities, strict=True)
        ],
    }


def csv_time(value):
    if len(value) not in (16, 19) or value[10] not in " T":
        raise ValueError
    at = datetime.fromisoformat(value)
    validate_hour(at)
    return at


def parse_csv(bundle, data: bytearray):
    """Giữ lưu lượng theo mốc chính xác và thời tiết tại giờ mới nhất."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "Hãy lưu tệp CSV với bảng mã UTF-8.") from None
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    volumes, reports = {}, []
    latest = None
    try:
        columns = reader.fieldnames or []
        if len(set(columns)) != len(columns) or not {"date_time", "traffic_volume"} <= set(columns):
            raise HTTPException(422, "Cần hai cột date_time và traffic_volume. Dùng dấu phẩy và tên cột duy nhất.")
        for row in reader:
            if reader.line_num > 60001:
                raise HTTPException(413, "Tệp vượt quá 60.000 dòng. Hãy giữ lại các giờ gần nhất.")
            if None in row or None in row.values():
                raise ValueError
            at = csv_time(row["date_time"].strip())
            count = int(row["traffic_volume"])
            if count < 0 or count > 99999:
                raise ValueError
            if volumes.setdefault(at, count) != count:
                raise HTTPException(422, f"Có lưu lượng khác nhau ở cùng một giờ tại dòng {reader.line_num}.")
            if latest is None or at > latest:
                latest, reports = at, []
            if at == latest:
                reports.append(row)
    except (ValueError, csv.Error):
        raise HTTPException(422, f"Kiểm tra dòng {reader.line_num}. Giờ cần dạng YYYY-MM-DD HH:00 và lưu lượng là số nguyên từ 0 đến 99.999.") from None
    if latest is None:
        raise HTTPException(422, "Tệp chưa có dòng dữ liệu.")
    try:
        weather = {}
        for key in NUMERIC_WEATHER:
            values = [float(r[key]) for r in reports if r.get(key, "").strip()]
            if key == "temp":
                values = [v for v in values if v != 0]
            if key == "rain_1h":
                values = [v for v in values if v != 9831.3]
            weather[key] = median(values) if values else None
        kelvin = weather.pop("temp")
        pairs = Counter((r.get("weather_main", "").strip() or None,
                         r.get("weather_description", "").strip() or None) for r in reports)
        (group, description), _ = pairs.most_common(1)[0]
        observation = Observation(
            at=latest, temp_c=None if kelvin is None else kelvin - 273.15,
            weather_main=group, weather_description=description, **weather,
            **{key: volumes.get(latest - timedelta(hours=lag)) for key, lag in VOLUME_LAGS.items()},
        )
    except (ValueError, ValidationError):
        raise HTTPException(422, "Kiểm tra thời tiết giờ cuối. Dùng temp theo Kelvin, mây 0–100%, mưa và tuyết theo mm, weather_main như trong tệp mẫu.") from None
    hours = [latest - timedelta(hours=i) for i in range(23, -1, -1)]
    history = [{"at": t.isoformat(), "volume": volumes.get(t)} for t in hours]
    result = predict(bundle, observation.features(), history, "csv")
    result["observed_hours"] = len(volumes)
    return result
