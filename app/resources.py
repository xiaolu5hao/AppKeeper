"""项目路径与持久化位置。"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = PROJECT_ROOT
    BUNDLE_DIR = PROJECT_ROOT

DATA_DIR = APP_DIR / "data"
LOG_DIR = DATA_DIR / "logs"
HISTORY_FILE = DATA_DIR / "history.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
TEMP_DIR = APP_DIR / "temp_work"
HELPER_DEX = (BUNDLE_DIR / "android_helper" / "helper.dex") if getattr(sys, "frozen", False) else (PROJECT_ROOT / "android_helper" / "helper.dex")

REMOTE_DIR = "/data/local/tmp"
REMOTE_DEX = f"{REMOTE_DIR}/and_del_meta.dex"
REMOTE_JSON = f"{REMOTE_DIR}/and_del_meta.json"

APP_NAME = "应用管家"
APP_NAME_EN = "AppKeeper"
APP_VERSION = "1.2.0"


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def default_export_dir() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.home()
