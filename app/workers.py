"""后台线程：扫描设备、刷新前台应用、执行卸载与冻结/解冻。"""
from __future__ import annotations

import base64
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from .adb_manager import AdbClient, AdbError, RootError
from .history import HistoryStore
from .models import AppInfo, ForegroundInfo, FreezeResult, HistoryRecord, UninstallResult, now_iso


class ScanSignals(QObject):
    log = Signal(str, str)
    stage = Signal(str)
    device = Signal(object)
    packages = Signal(object)
    foreground = Signal(object)
    metadata = Signal(object)
    finished = Signal(bool, str)


class ScanWorker:
    def __init__(self, client: AdbClient, helper_dex: Path | str | None = None) -> None:
        self.client = client
        self.helper_dex = helper_dex
        self.signals = ScanSignals()

    def start(self) -> None:
        threading.Thread(target=self._run, name="anddel-scan", daemon=True).start()

    def _log(self, level: str, message: str) -> None:
        self.signals.log.emit(level, message)

    def _run(self) -> None:
        s = self.signals
        try:
            s.stage.emit("正在连接设备…")
            self._log("INFO", "开始扫描设备，准备读取应用列表与前台应用…")
            self.client.connect()
            self._log("INFO", f"已连接设备：{self.client.serial}")

            device = self.client.get_device_info()
            s.device.emit(device)
            self._log(
                "INFO",
                f"设备信息：{device.display_name} · Android {device.android_version or '未知'} (API {device.sdk or '?'}) · {device.abi or '未知架构'}",
            )

            s.stage.emit(f"正在通过 {self.client.root_command} 请求 Root 权限…")
            self.client.discover_root(self._log)
            device = self.client.get_device_info()
            s.device.emit(device)

            s.stage.emit("正在读取应用列表…")
            basic = self.client.list_packages_basic()
            s.packages.emit(basic)
            n_sys = sum(1 for a in basic if a.is_system)
            self._log("INFO", f"已读取应用列表：共 {len(basic)} 个（系统应用 {n_sys} 个，用户应用 {len(basic) - n_sys} 个）")
            if not basic:
                raise AdbError("设备没有返回任何应用，请检查手机连接状态后重试")

            s.stage.emit("正在识别当前前台应用…")
            fg = self.client.detect_foreground()
            if fg.package:
                s.foreground.emit(fg)
                self._log("INFO", f"当前前台应用：{fg.package}（Activity: {fg.activity or '未知'}，来源: {fg.source or 'dumpsys'}）")
            else:
                s.foreground.emit(ForegroundInfo())
                self._log("WARN", "未能识别当前前台应用，请点亮并解锁手机屏幕后点击刷新。")

            s.stage.emit("正在读取应用图标、名称和版本信息…")
            self._log("INFO", "正在通过设备端元数据辅助程序读取图标、名称、版本、安装时间等信息…")
            payload = self.client.fetch_metadata(self.helper_dex, use_root=self.client.root_available)
            raw_packages: list[dict[str, Any]] = list(payload.get("packages") or [])
            raw_packages.sort(key=lambda p: str(p.get("package") or "").lower())
            s.metadata.emit(raw_packages)
            icons = sum(1 for p in raw_packages if p.get("icon"))
            self._log(
                "SUCCESS",
                f"应用信息读取完成：{len(raw_packages)} 个应用，{icons} 个图标，系统语言环境 {payload.get('locale', '—')}",
            )
            s.finished.emit(True, "")
        except Exception as exc:  # noqa: BLE001 - 线程边界，完整信息写入日志
            detail = str(exc) or exc.__class__.__name__
            self._log("DEBUG", traceback.format_exc())
            self._log("ERROR", f"扫描失败：{detail}")
            s.finished.emit(False, detail)


class ForegroundSignals(QObject):
    log = Signal(str, str)
    finished = Signal(bool, str, object)


class ForegroundWorker:
    def __init__(self, client: AdbClient) -> None:
        self.client = client
        self.signals = ForegroundSignals()

    def start(self) -> None:
        threading.Thread(target=self._run, name="anddel-foreground", daemon=True).start()

    def _run(self) -> None:
        s = self.signals
        try:
            s.log.emit("INFO", "正在刷新当前前台应用…")
            info = self.client.detect_foreground()
            if info.package:
                s.log.emit("INFO", f"前台应用已刷新：{info.package}（{info.source or 'dumpsys'}）")
                s.finished.emit(True, "", info)
            else:
                s.log.emit("WARN", "未能识别当前前台应用，请解锁手机并保持目标应用在前台。")
                s.finished.emit(False, "未能识别当前前台应用，请确认手机已解锁且屏幕处于点亮状态。", ForegroundInfo())
        except Exception as exc:  # noqa: BLE001
            detail = str(exc) or exc.__class__.__name__
            s.log.emit("ERROR", f"刷新前台应用失败：{detail}")
            s.finished.emit(False, detail, ForegroundInfo())


class UninstallSignals(QObject):
    log = Signal(str, str)
    finished = Signal(object)


class UninstallWorker:
    def __init__(self, client: AdbClient, app: AppInfo, history_store: HistoryStore, foreground: bool = False) -> None:
        self.client = client
        self.app = app
        self.history_store = history_store
        self.foreground = foreground
        self.signals = UninstallSignals()

    def start(self) -> None:
        threading.Thread(target=self._run, name="anddel-uninstall", daemon=True).start()

    def _log(self, level: str, message: str) -> None:
        self.signals.log.emit(level, message)

    def _run(self) -> None:
        s = self.signals
        app = self.app
        method = "当前用户(0)" if app.is_system else "完整卸载"
        self._log("INFO", f"开始卸载：{app.display_name}（{app.package}） · {app.type_label} · 方式：{method} · 版本 {app.version_name or '未知'}")
        if self.foreground:
            self._log("INFO", "该应用来自“当前前台应用”卡片。")
        self._log("INFO", f"执行 Root 命令（{self.client.root_display}）：{app.command}")
        try:
            result: UninstallResult = self.client.uninstall(app.package, app.is_system)
        except RootError as exc:
            msg = str(exc)
            result = UninstallResult(success=False, command=app.command, output=msg, verified=False, message=msg)
        except Exception as exc:  # noqa: BLE001
            msg = str(exc) or exc.__class__.__name__
            result = UninstallResult(success=False, command=app.command, output=msg, verified=False, message=msg)
        ok = result.ok
        if result.output and result.output.strip() != (result.message or "").strip():
            self._log("INFO", f"pm 输出：{result.output.strip()[:800]}")
        icon_b64 = ""
        if app.icon_png:
            try:
                icon_b64 = base64.b64encode(app.icon_png).decode("ascii")
            except Exception:
                icon_b64 = ""
        record = HistoryRecord(
            timestamp=time.time(),
            time_text=now_iso(),
            package=app.package,
            label=app.display_name,
            version_name=app.version_name,
            is_system=app.is_system,
            method=method,
            command=result.command or app.command,
            success=bool(ok),
            verified=bool(result.verified),
            message=result.message if ok else (result.message or result.output or "卸载失败"),
            serial=self.client.serial,
            device_model=self.client.device.display_name,
            icon_b64=icon_b64,
            foreground=self.foreground,
            root_tool=self.client.root_command,
        )
        self.history_store.add(record)
        if ok:
            self._log("SUCCESS", f"卸载成功：{app.display_name}（{app.package}）已从当前用户移除，并已通过 pm list packages 校验。结果已写入卸载记录。")
        else:
            clean_msg = (result.message or result.output or "未知错误").replace("\n", " | ")[:600]
            self._log("ERROR", f"卸载失败：{app.display_name}（{app.package}）→ {clean_msg}。应用列表保持不变。")
        s.finished.emit(record)


class FreezeWorker:
    """在后台线程通过当前 Root 命令冻结或解冻一个应用，并输出操作日志。"""

    def __init__(self, client: AdbClient, app: AppInfo, frozen: bool, foreground: bool = False) -> None:
        self.client = client
        self.app = app
        self.frozen = frozen
        self.foreground = foreground
        self.signals = UninstallSignals()

    def start(self) -> None:
        threading.Thread(target=self._run, name="anddel-freeze", daemon=True).start()

    def _log(self, level: str, message: str) -> None:
        self.signals.log.emit(level, message)

    def _run(self) -> None:
        s = self.signals
        app = self.app
        action = "冻结" if self.frozen else "解冻"
        command = app.freeze_command(self.frozen)
        self._log(
            "INFO",
            f"开始{action}：{app.display_name}（{app.package}） · {app.type_label} · 版本 {app.version_name or '未知'} · 当前状态：{'已冻结' if app.is_frozen else '正常'}",
        )
        if self.foreground:
            self._log("INFO", "该应用来自“当前前台应用”卡片。")
        self._log("INFO", f"执行 Root 命令（{self.client.root_display}）：{command}")
        try:
            result: FreezeResult = self.client.freeze(app.package, self.frozen)
        except Exception as exc:  # noqa: BLE001 - 线程边界
            msg = str(exc) or exc.__class__.__name__
            result = FreezeResult(
                package=app.package,
                frozen=self.frozen,
                success=False,
                command=command,
                output=msg,
                verified=False,
                message=msg,
            )
        result.label = app.display_name
        if result.output and result.output.strip() != (result.message or "").strip():
            self._log("INFO", f"pm 输出：{result.output.strip()[:800]}")
        if result.ok:
            if self.frozen:
                self._log(
                    "SUCCESS",
                    f"冻结成功：{app.display_name}（{app.package}）已通过 {self.client.root_command} 执行 pm disable-user --user 0，并已校验处于禁用状态；应用数据保留，可随时解冻。",
                )
            else:
                self._log(
                    "SUCCESS",
                    f"解冻成功：{app.display_name}（{app.package}）已通过 {self.client.root_command} 执行 pm enable --user 0，并已校验恢复启用状态。",
                )
        else:
            clean_msg = (result.message or result.output or "未知错误").replace("\n", " | ")[:600]
            self._log("ERROR", f"{action}失败：{app.display_name}（{app.package}）→ {clean_msg}。应用状态保持不变。")
        s.finished.emit(result)
