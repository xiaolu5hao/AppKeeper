"""应用入口：启动 PySide6 桌面界面。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 允许通过 `python -m app.main` 或 `python main.pyw` 启动
_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import resources  # noqa: E402
from app.ui import icons  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    resources.ensure_dirs()
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("anddelroot.appkeeper.1")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(resources.APP_NAME)
    app.setApplicationDisplayName(resources.APP_NAME)
    app.setOrganizationName("anddelroot")
    app.setDesktopFileName("anddelroot.appkeeper")
    app.setStyle("Fusion")
    app.setWindowIcon(icons.get_logo_icon())
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
