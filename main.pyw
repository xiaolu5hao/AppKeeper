"""双击或通过 pythonw 启动的图形界面入口（无控制台窗口）。"""
from __future__ import annotations

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
