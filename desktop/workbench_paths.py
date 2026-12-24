"""Shared locations for the installed workbench and its writable user data."""

import os
from pathlib import Path


DESKTOP = Path(__file__).resolve().parent
ROOT = DESKTOP.parent
MODELS = ROOT / "models" / "iceberg-2.0"
SAMPLE = DESKTOP / "examples" / "caffeine"
ISOMERS = DESKTOP / "examples" / "isomers"
REFERENCE = SAMPLE / "massbank-BML00705.txt"

local_app_data = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
DATA = Path(os.environ.get("ICEBERG_DATA_DIR") or local_app_data / "ICEBERG-Workbench").expanduser().resolve()
RUNS = DATA / "runs"
PREDICTIONS = DATA / "predictions"
os.environ.setdefault("DGLDEFAULTDIR", str(DATA / "cache" / "dgl"))
os.environ.setdefault("MPLCONFIGDIR", str(DATA / "cache" / "matplotlib"))
