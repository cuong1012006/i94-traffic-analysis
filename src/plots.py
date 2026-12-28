from collections.abc import Iterator

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter
from sklearn.metrics import ConfusionMatrixDisplay

from .anomaly import AnomalyReport
from .classification import CLASS_NAMES, ForecastReport
from .cleaning import HOUR
from .clustering import DayClusters, DayData
from .features import SPLITS, TRAIN_END, ForecastData


BLUE, ORANGE = "#146C94", "#A64F25"
STYLE = {"axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
         "grid.color": "#D7E1E8", "figure.dpi": 110}
Figures = Iterator[tuple[str, Figure]]


def eda_figures(hourly: pd.DataFrame) -> Figures:
    train = hourly.loc[hourly["date_time"].lt(TRAIN_END)].copy()
    times = train["date_time"].dt
    train["day"] = times.normalize()
    train["hour"] = times.hour
    train["weekend"] = times.day_of_week.ge(5)
    calendar = pd.date_range(train["day"].min(), TRAIN_END, inclusive="left")
    daily = train.groupby("day").size().reindex(calendar, fill_value=0)
    month = daily.resample("MS").agg(["sum", "size"])

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    axes[0].bar(month.index, month["sum"] / (month["size"] * 24), width=23, color=BLUE)
    axes[0].set(title="Độ phủ theo tháng · Train", ylabel="Tỷ lệ giờ quan sát", ylim=(0, 1.05))
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    counts = [daily.eq(0).sum(), daily.between(1, 21).sum(), daily.between(22, 23).sum(), daily.eq(24).sum()]
    axes[1].bar_label(axes[1].bar(["0", "1–21", "22–23", "24"], counts, color=BLUE), padding=3)
    axes[1].set(title="Số ngày theo độ phủ · Train", xlabel="Số giờ quan sát mỗi ngày",
                ylabel="Số ngày", ylim=(0, max(counts) * 1.15))
    yield "eda_do_phu", fig

    routine = train.loc[train["holiday"].eq("None")]
    profiles = routine.groupby(["weekend", "hour"])["traffic_volume"].quantile([0.25, 0.50, 0.75]).unstack()
    fig, ax = plt.subplots(figsize=(9.5, 4), layout="constrained")
    for weekend, name, color in [(False, "Thứ Hai–Thứ Sáu", BLUE), (True, "Thứ Bảy–Chủ nhật", ORANGE)]:
        series = profiles.loc[weekend]
        ax.fill_between(series.index, series[0.25], series[0.75], color=color, alpha=0.17)
        ax.plot(series.index, series[0.50], color=color, label=name)
    ax.set(title="Lưu lượng theo giờ · Train", xlabel="Giờ trong ngày", ylabel="Xe/giờ",
           xticks=range(24), xlim=(0, 23), ylim=(0, None))
    ax.legend(frameon=False)
    yield "eda_luu_luong_theo_gio", fig

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    axes[0].hist(train["traffic_volume"], bins=30, color=BLUE, edgecolor="white")
    axes[0].axvline(train["traffic_volume"].median(), color=ORANGE, linestyle="--", label="Trung vị")
    axes[0].legend(frameon=False)
    axes[0].set(title="Phân bố lưu lượng · Train", xlabel="Xe/giờ", ylabel="Số giờ")
    counts = train["weather_main"].value_counts().sort_values()
    axes[1].barh(counts.index, counts, color=BLUE)
    axes[1].set(title="Nhóm thời tiết · Train", xlabel="Số giờ")
    yield "eda_luu_luong_thoi_tiet", fig


def cluster_figures(clusters: DayClusters) -> Figures:
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), layout="constrained")
    for ax, key, best, title in [
        (axes[0], "inertia", clusters.elbow_k, "Elbow trên tập train"),
        (axes[1], "silhouette", clusters.silhouette_k, "Silhouette trên tập train"),
    ]:
        ax.plot(clusters.scores.index, clusters.scores[key], marker="o", color=BLUE)
        ax.axvline(best, color=ORANGE, linestyle="--")
        ax.set(title=title, xlabel="Số cụm K", ylabel=key.capitalize(), xticks=clusters.scores.index)
    yield "chon_so_cum", fig

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True, layout="constrained")
    for ax, centers, title in [
        (axes[0], clusters.model.cluster_centers_, f"K = {clusters.model.n_clusters} · Phương án chọn"),
        (axes[1], clusters.elbow_centers.to_numpy(), f"K = {clusters.elbow_k} · Theo elbow"),
    ]:
        for index, center in enumerate(centers):
            ax.plot(range(24), center, marker="o", markersize=2.5, label=f"Cụm {index}")
        ax.axhline(0, color="gray", linestyle=":")
        ax.set(title=title, xlabel="Giờ trong ngày", xticks=[*range(0, 24, 3), 23], xlim=(0, 23))
        ax.legend(frameon=False, ncols=2)
    axes[0].set_ylabel("Lưu lượng chuẩn hóa theo ngày (z)")
    yield "tam_cum", fig


def anomaly_figures(report: AnomalyReport) -> Figures:
    colors = {"Trong ngưỡng": "#A4B0B8", "Chỉ hình dạng": ORANGE, "Chỉ tổng lưu lượng": BLUE, "Cả hai": "#6E4B9B"}
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2), sharex=True, sharey=True, layout="constrained")
    for ax, split in zip(axes, SPLITS, strict=True):
        subset = report.days.loc[report.days["split"].eq(split)]
        for category, color in colors.items():
            points = subset.loc[subset["flag_type"].eq(category)]
            ax.scatter(points["shape_distance"], points["volume_deviation_abs"],
                       s=15, alpha=0.68, color=color, linewidths=0, label=category)
        ax.axvline(report.thresholds["shape_distance"], color="#687986", linestyle="--", label="P95 trên train")
        ax.axhline(report.thresholds["volume_deviation_abs"], color="#687986", linestyle="--")
        ax.set_title(split)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].set_ylabel("Độ lệch tổng lưu lượng tuyệt đối")
    axes[1].set_xlabel("Khoảng cách đến tâm gần nhất")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=5, frameon=False, fontsize=8)
    yield "bat_thuong", fig


def forecast_figures(report: ForecastReport) -> Figures:
    fig, axes = plt.subplots(2, 4, figsize=(12.5, 6.5), layout="constrained")
    for row, (split, methods) in enumerate(report.evaluation.items()):
        maximum = max(np.max(method["confusion_matrix"]) for method in methods)
        for col, method in enumerate(methods):
            ax = axes[row, col]
            ConfusionMatrixDisplay(np.asarray(method["confusion_matrix"]), display_labels=CLASS_NAMES).plot(
                ax=ax, cmap="Blues", colorbar=False, values_format="d", im_kw={"vmin": 0, "vmax": maximum}
            )
            ax.set(title=method["method"] if row == 0 else "", xlabel="Mức dự báo" if row else "",
                   ylabel=f"{split.capitalize()} · Mức thực tế" if col == 0 else "")
    yield "ma_tran_nham_lan", fig

    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True, layout="constrained")
    names = [row["method"] for row in report.evaluation["validation"]]
    positions = np.arange(len(names))
    for ax, (split, methods) in zip(axes, report.evaluation.items(), strict=True):
        for key, offset, label, color in [
            ("macro_f1", -0.17, "Macro-F1", BLUE), ("recall_high", 0.17, "Recall lớp Cao", ORANGE),
        ]:
            bars = ax.barh(positions + offset, [row[key] for row in methods], 0.30, label=label, color=color)
            ax.bar_label(bars, fmt="%.3f", padding=2, fontsize=8)
        ax.set(title=f"{split.capitalize()} · {methods[0]['samples']} mẫu", xlim=(0, 1.10))
        ax.grid(axis="x")
    axes[0].set_yticks(positions, labels=names)
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=2, frameon=False)
    yield "so_sanh_du_bao", fig


def web_examples(hourly: pd.DataFrame, days: DayData, data: ForecastData) -> Figures:
    volume = hourly.set_index("date_time")["traffic_volume"]
    last_day = days.profiles.index[-1]
    monday = last_day - pd.Timedelta(days=last_day.day_of_week)
    weekly = volume.reindex(pd.date_range(monday, periods=168, freq="h")).to_numpy().reshape(7, 24)
    fig, ax = plt.subplots(figsize=(10, 3.8), layout="constrained")
    heatmap = ax.imshow(np.ma.masked_invalid(weekly), aspect="auto",
                        cmap=plt.get_cmap("YlGn").with_extremes(bad="#CDD5DF"), vmin=0)
    week_days = pd.date_range(monday, periods=7)
    ax.set(title="Bản đồ nhiệt của tuần cuối trong dữ liệu", xlabel="Giờ trong ngày",
           xticks=range(24), yticks=range(7), yticklabels=[day.strftime("%d/%m/%Y") for day in week_days])
    fig.colorbar(heatmap, ax=ax, label="Xe/giờ")
    yield "ban_do_nhiet_tuan", fig

    at = data.inputs.index[-1]
    history = volume.reindex(pd.date_range(end=at, periods=24, freq=HOUR))
    fig, ax = plt.subplots(figsize=(10, 3.8), layout="constrained")
    ax.bar(np.arange(24), history, color=[BLUE] * 23 + [ORANGE])
    missing = np.flatnonzero(history.isna())
    if len(missing):
        ax.scatter(missing, np.zeros(len(missing)), marker="x", color="#687986", label="Thiếu bản ghi")
        ax.legend(frameon=False)
    ticks = [0, 4, 8, 12, 16, 20, 23]
    ax.set(title=f"24 giờ đến {at:%H:%M ngày %d/%m/%Y}", xlabel="Giờ theo CSV", ylabel="Xe/giờ",
           ylim=(0, None), xticks=ticks, xticklabels=history.index[ticks].strftime("%H:%M"))
    yield "lich_su_24_gio", fig
