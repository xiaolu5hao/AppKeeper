"""运行日志与卸载记录的持久化。"""
from __future__ import annotations

import csv
import os
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from . import resources
from .models import HistoryRecord, now_iso

LOG_LINE_RE = re.compile(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] \[([A-Z]+)\] (.*)$")


@dataclass
class LogEntry:
    time_text: str
    level: str
    message: str

    def format_line(self) -> str:
        return f"[{self.time_text}] [{self.level}] {self.message}"


class LogStore(QObject):
    """线程安全的日志仓库：内存展示 + 按天写入 data/logs。"""

    entry_added = Signal(object)

    def __init__(self, log_dir: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.log_dir = Path(log_dir) if log_dir else resources.LOG_DIR
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.entries: list[LogEntry] = []
        self._load_recent()

    def _load_recent(self) -> None:
        files = sorted(self.log_dir.glob("app-*.log"))[-7:]
        for path in files:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                match = LOG_LINE_RE.match(line)
                if match:
                    self.entries.append(LogEntry(match.group(1), match.group(2), match.group(3)))
                elif self.entries and line.strip():
                    last = self.entries[-1]
                    last.message += "\n" + line
        # 只保留最近 4000 条，避免启动渲染过慢
        if len(self.entries) > 4000:
            self.entries = self.entries[-4000:]

    def _log_path(self) -> Path:
        return self.log_dir / f"app-{time.strftime('%Y%m%d')}.log"

    def add(self, level: str, message: str) -> LogEntry:
        level = (level or "INFO").upper()
        message = str(message).replace("\r\n", "\n").replace("\r", "\n")
        entry = LogEntry(now_iso(), level, message)
        with self._lock:
            self.entries.append(entry)
            if len(self.entries) > 6000:
                self.entries = self.entries[-5000:]
            try:
                with open(self._log_path(), "a", encoding="utf-8", newline="\n") as fh:
                    for line in entry.format_line().splitlines() or [""]:
                        fh.write(line + "\n")
            except OSError:
                pass
        self.entry_added.emit(entry)
        return entry

    def info(self, message: str) -> LogEntry:
        return self.add("INFO", message)

    def warning(self, message: str) -> LogEntry:
        return self.add("WARN", message)

    def error(self, message: str) -> LogEntry:
        return self.add("ERROR", message)

    def success(self, message: str) -> LogEntry:
        return self.add("SUCCESS", message)

    def debug(self, message: str) -> LogEntry:
        return self.add("DEBUG", message)

    def snapshot(self) -> list[LogEntry]:
        with self._lock:
            return list(self.entries)

    def plain_text(self) -> str:
        with self._lock:
            return "\n".join(e.format_line() for e in self.entries) + ("\n" if self.entries else "")

    def export(self, path: str | os.PathLike[str]) -> Path:
        target = Path(path)
        with self._lock:
            text = "\n".join(e.format_line() for e in self.entries) + ("\n" if self.entries else "")
        target.write_text(text, encoding="utf-8")
        return target

    def clear_display_buffer(self) -> None:
        """仅供测试使用：清空内存缓冲，不删除磁盘日志。"""
        with self._lock:
            self.entries.clear()


class HistoryStore(QObject):
    """已卸载应用记录（含失败尝试），保存为 data/history.json。"""

    record_added = Signal(object)

    def __init__(self, path: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.path = Path(path) if path else resources.HISTORY_FILE
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.records: list[HistoryRecord] = []
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            import json

            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                raw = raw.get("records", [])
            if not isinstance(raw, list):
                raise ValueError("history.json 根节点不是列表")
            self.records = [HistoryRecord.from_dict(item) for item in raw if isinstance(item, dict)]
        except Exception:
            try:
                backup = self.path.with_suffix(f".corrupt-{int(time.time())}.json")
                os.replace(self.path, backup)
            except OSError:
                pass
            self.records = []

    def _save_locked(self) -> None:
        import json

        payload = {"version": 1, "updated_at": now_iso(), "records": [r.to_dict() for r in self.records]}
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self, record: HistoryRecord) -> None:
        with self._lock:
            self.records.insert(0, record)
            try:
                self._save_locked()
            except OSError:
                pass
        self.record_added.emit(record)

    def all(self) -> list[HistoryRecord]:
        with self._lock:
            return list(self.records)

    def export_csv(self, path: str | os.PathLike[str]) -> Path:
        target = Path(path)
        records = self.all()
        with open(target, "w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["时间", "应用名称", "包名", "版本", "类型", "卸载方式", "结果", "命令", "详情", "设备", "前台应用"])
            for r in records:
                writer.writerow([
                    r.time_text,
                    r.label,
                    r.package,
                    r.version_name,
                    r.type_label,
                    r.record_method,
                    r.status_label,
                    r.command,
                    r.message.replace("\n", " | "),
                    r.device_model or r.serial,
                    "是" if r.foreground else "否",
                ])
        return target
