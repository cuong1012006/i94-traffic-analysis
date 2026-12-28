from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "raw" / "Metro_Interstate_Traffic_Volume.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
MODEL_PATH = ROOT / "models" / "i94_bundle.joblib"
FIGURES_DIR = ROOT / "reports" / "figures"
RESULTS_PATH = ROOT / "reports" / "results.json"
WEB_DIR = ROOT / "web"
