import argparse
import json
from dataclasses import dataclass
from importlib.metadata import version
from itertools import chain
from pathlib import Path
from tempfile import NamedTemporaryFile

import joblib
import pandas as pd

from .anomaly import AnomalyReport, score_days
from .classification import CLASS_NAMES, ForecastReport, fit_and_evaluate
from .cleaning import load_and_clean
from .clustering import DayClusters, DayData, build_days, fit_day_clusters
from .features import ForecastData, assign_split, build_forecast_data
from .paths import FIGURES_DIR, MODEL_PATH, PROCESSED_DIR, RAW_CSV, RESULTS_PATH, ROOT


@dataclass
class Experiment:
    hourly: pd.DataFrame
    cleaning_checks: dict
    days: DayData
    clusters: DayClusters
    anomalies: AnomalyReport
    forecast_data: ForecastData
    forecast: ForecastReport


def analyze(csv_path: Path = RAW_CSV) -> Experiment:
    hourly, checks = load_and_clean(csv_path)
    days = build_days(hourly)
    clusters = fit_day_clusters(days)
    anomalies = score_days(hourly, days, clusters)
    forecast_data = build_forecast_data(hourly)
    if len(forecast_data.samples) != checks["valid_next_hours"]:
        raise ValueError("Số cặp dự báo không khớp với số mốc giờ liền kề.")
    forecast = fit_and_evaluate(forecast_data)
    return Experiment(hourly, checks, days, clusters, anomalies, forecast_data, forecast)


def make_web_bundle(result: Experiment) -> dict:
    report = result.forecast
    return {
        "version": 1,
        "model_name": report.selected_name,
        "forecast_model": report.classifiers.models[report.selected_name],
        "forecast_inputs": result.forecast_data.inputs,
        "class_names": CLASS_NAMES,
        "cutoffs": report.classifiers.cutoffs.tolist(),
        "day_profiles": result.days.profiles,
        "day_metadata": result.anomalies.days[["cluster", "flag_type", "day_type"]],
        "day_holidays": result.days.holidays,
        "evaluation": report.evaluation,
        "valid_pairs": {
            name.lower(): int(result.forecast_data.coverage.loc[name, "pairs"])
            for name in ("Validation", "Test")
        },
    }


def export_figures(result: Experiment, output_dir: Path) -> list[Path]:
    import matplotlib.pyplot as plt
    from .plots import STYLE, anomaly_figures, cluster_figures, eda_figures, forecast_figures, web_examples

    output_dir.mkdir(parents=True, exist_ok=True)
    figures = chain(
        eda_figures(result.hourly), cluster_figures(result.clusters), anomaly_figures(result.anomalies),
        forecast_figures(result.forecast), web_examples(result.hourly, result.days, result.forecast_data),
    )
    saved = []
    with plt.rc_context(STYLE):
        for name, figure in figures:
            path = output_dir / (name + ".png")
            figure.savefig(path, dpi=150)
            plt.close(figure)
            saved.append(path)
    return saved


def save_outputs(result: Experiment, output_root: Path = ROOT) -> dict:
    processed_dir = output_root / PROCESSED_DIR.relative_to(ROOT)
    figures_dir = output_root / FIGURES_DIR.relative_to(ROOT)
    model_path = output_root / MODEL_PATH.relative_to(ROOT)
    results_path = output_root / RESULTS_PATH.relative_to(ROOT)
    processed_dir.mkdir(parents=True, exist_ok=True)
    model_path.parent.mkdir(parents=True, exist_ok=True)

    result.hourly.to_csv(processed_dir / "i94_hourly.csv", index=False)
    result.anomalies.days.to_csv(processed_dir / "i94_days.csv", index_label="date")
    result.forecast_data.samples.to_csv(processed_dir / "i94_forecast_samples.csv")
    figures = export_figures(result, figures_dir)
    bundle = make_web_bundle(result)
    # Ghi ra tệp tạm cùng thư mục để API chỉ thấy gói hoàn chỉnh.
    with NamedTemporaryFile(dir=model_path.parent, suffix=".joblib.tmp", delete=False) as tmp:
        temporary_path = Path(tmp.name)
    joblib.dump(bundle, temporary_path, compress=3)
    temporary_path.replace(model_path)

    report = {
        "cleaning": result.cleaning_checks,
        "observed_hours_by_split": pd.Series(assign_split(result.hourly["date_time"])).value_counts().to_dict(),
        "day_coverage": result.days.coverage.to_dict("index"),
        "clustering": {
            "selected_k": result.clusters.model.n_clusters,
            "elbow_k": result.clusters.elbow_k,
            "silhouette_k": result.clusters.silhouette_k,
            "scores": result.clusters.scores.reset_index().to_dict("records"),
            "train_counts": result.clusters.summary.to_dict("index"),
        },
        "anomalies": {
            "train_p95": result.anomalies.thresholds.to_dict(),
            "train_cluster_medians": result.anomalies.references.to_dict(),
            "counts": result.anomalies.summary.to_dict("index"),
        },
        "forecast": {
            "selected_model": bundle["model_name"],
            "train_cutoffs": bundle["cutoffs"],
            "coverage": result.forecast_data.coverage.to_dict("index"),
            "evaluation": bundle["evaluation"],
        },
        "figures": [path.relative_to(results_path.parent).as_posix() for path in figures],
        "versions": {name: version(name) for name in ("numpy", "pandas", "scikit-learn", "joblib", "matplotlib")},
    }
    results_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy toàn bộ quy trình I-94 từ CSV gốc.")
    parser.add_argument("--csv", type=Path, default=RAW_CSV, help="Dùng CSV khác có cùng cấu trúc.")
    parser.add_argument("--output-root", type=Path, default=ROOT, help="Ghi kết quả vào một thư mục riêng.")
    args = parser.parse_args()
    result = analyze(args.csv)
    report = save_outputs(result, args.output_root)
    name = report["forecast"]["selected_model"]
    test = next(row for row in report["forecast"]["evaluation"]["test"] if row["method"] == name)
    print(f'{report["cleaning"]["observed_hours"]:,} giờ · {name}')
    print(f'Test: macro-F1 {test["macro_f1"]:.3f} · recall Cao {test["recall_high"]:.3f} · {test["samples"]:,} mẫu')
    print("Đã xuất data/processed, models/i94_bundle.joblib và reports.")


if __name__ == "__main__":
    main()
