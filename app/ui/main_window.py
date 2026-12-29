"""主窗口：侧边导航、页面切换、设备状态与后台任务编排。"""
from __future__ import annotations

import traceback
from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import resources
from ..adb_manager import AdbClient, DeviceError
from ..history import HistoryStore, LogStore
from ..models import AppInfo, DeviceInfo, ForegroundInfo, FreezeResult, HistoryRecord
from ..root_settings import RootSettings, RootSettingsStore, SettingsError
from ..workers import ForegroundWorker, FreezeWorker, ScanWorker, UninstallWorker
from . import icons
from .apps_page import AppsPage
from .common import ElidedLabel, Toast
from .confirm_dialog import ConfirmFreezeDialog, ConfirmUninstallDialog, MessageDialog
from .history_page import HistoryPage
from .logs_page import LogsPage
from .root_command_dialog import RootCommandDialog
from .styles import APP_QSS, PRIMARY, SUCCESS, WARNING


class Sidebar(QFrame):
    """白色左侧导航栏，包含品牌、导航按钮与设备状态卡。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(226)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 20, 16, 16)
        root.setSpacing(0)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(42, 42)
        logo.setPixmap(icons.get_logo_pixmap(42))
        logo.setStyleSheet("background: transparent;")
        brand.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        title = QLabel(resources.APP_NAME)
        title.setObjectName("brandTitle")
        caption = QLabel("ROOT APP MANAGER")
        caption.setObjectName("brandCaption")
        brand_text.addWidget(title)
        brand_text.addWidget(caption)
        brand.addLayout(brand_text, 1)
        root.addLayout(brand)
        root.addSpacing(26)

        section = QLabel("工作区")
        section.setObjectName("navSection")
        root.addWidget(section)
        root.addSpacing(6)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for idx, (key, label, icon_name) in enumerate((("apps", "应用管理", "apps"), ("history", "卸载记录", "history"), ("logs", "运行日志", "logs"))):
            btn = QPushButton(f" {label}")
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIconSize(QSize(18, 18))
            btn.setProperty("iconName", icon_name)
            btn.setProperty("navKey", key)
            btn.setIcon(icons.get_icon(icon_name, "#7C879D", 18))
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            root.addWidget(btn)
            root.addSpacing(4)
        self.nav_buttons[0].setChecked(True)
        root.addStretch(1)

        # 设备状态卡
        self.device_card = QFrame()
        self.device_card.setObjectName("SidebarDevice")
        self.device_card.setStyleSheet(
            "QFrame#SidebarDevice { background: #F8FAFD; border: 1px solid #EDF0F6; border-radius: 14px; } "
            "QFrame#SidebarDevice QLabel { border: none; background: transparent; }"
        )
        card = QVBoxLayout(self.device_card)
        card.setContentsMargins(12, 11, 12, 11)
        card.setSpacing(3)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.dot_label = QLabel("●")
        self.dot_label.setStyleSheet("color: #B9C2D2; font-size: 10px;")
        status_row.addWidget(self.dot_label)
        status_title = QLabel("设备状态")
        status_title.setStyleSheet("font-size: 11px; color: #8A95AA; font-weight: 600;")
        status_row.addWidget(status_title)
        status_row.addStretch(1)
        self.root_badge = QLabel("检测中")
        self.root_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_row.addWidget(self.root_badge)
        card.addLayout(status_row)

        self.device_name_label = ElidedLabel("正在连接设备…")
        self.device_name_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #1F2A44;")
        card.addWidget(self.device_name_label)
        self.device_detail_label = ElidedLabel("等待 adb 连接")
        self.device_detail_label.setStyleSheet("font-size: 11px; color: #7C879D;")
        card.addWidget(self.device_detail_label)
        self.serial_label = ElidedLabel("序列号：—")
        self.serial_label.setStyleSheet("font-size: 10.5px; color: #94A3B8;")
        card.addWidget(self.serial_label)
        self._root_command = ""

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #EAEEF5; border: none;")
        card.addSpacing(4)
        card.addWidget(divider)
        card.addSpacing(3)
        root_row = QHBoxLayout()
        root_row.setSpacing(5)
        self.root_icon = QLabel()
        self.root_icon.setFixedSize(14, 14)
        self.root_icon.setPixmap(icons.get_pixmap("shield", "#94A3B8", 13))
        self.root_icon.setStyleSheet("background: transparent;")
        root_row.addWidget(self.root_icon)
        self.root_label = ElidedLabel("等待检测 Root 权限")
        self.root_label.setStyleSheet("font-size: 11px; color: #64748B;")
        root_row.addWidget(self.root_label, 1)
        card.addLayout(root_row)
        root.addWidget(self.device_card)
        root.addSpacing(10)

        version = QLabel(f"v{resources.APP_VERSION} · 本地 Root 工具")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet("font-size: 10.5px; color: #A5AFC1;")
        root.addWidget(version)

    def set_root_command(self, command: str) -> None:
        """更新侧边栏显示使用的 Root 命令名称（空串表示尚未选择）。"""
        self._root_command = command.strip()

    def update_device(self, device: DeviceInfo | None, scanning: bool = False, error: str = "") -> None:
        root = self._root_command or "Root"
        self.root_label.setToolTip("")
        self.device_name_label.setToolTip("")
        self.device_detail_label.setToolTip("")
        if scanning:
            self.dot_label.setStyleSheet("color: #6366F1; font-size: 10px;")
            self._set_root_badge("检测中", "neutral")
            self.root_badge.setText("检测中")
            if device is None or not device.serial:
                self.device_name_label.set_full_text("正在连接设备…")
                self.device_detail_label.set_full_text("等待 adb 连接")
                self.serial_label.set_full_text("序列号：—")
            else:
                self._show_device_brief(device)
            self.root_label.set_full_text(f"正在通过 {root} 请求授权…")
            self.root_icon.setPixmap(icons.get_pixmap("shield", "#94A3B8", 13))
            return
        if device is None or not device.serial:
            self.dot_label.setStyleSheet("color: #B9C2D2; font-size: 10px;")
            self._set_root_badge("未连接", "neutral")
            self.device_name_label.set_full_text("未连接设备")
            self.device_detail_label.set_full_text("请用 USB 连接手机并开启 USB 调试")
            self.device_detail_label.setToolTip("请用 USB 连接手机并开启 USB 调试")
            self.serial_label.set_full_text("序列号：—")
            self.root_label.set_full_text(f"等待检测 {root} 权限")
            self.root_icon.setPixmap(icons.get_pixmap("shield", "#94A3B8", 13))
            return
        self._show_device_brief(device)
        if device.root_available:
            self.dot_label.setStyleSheet("color: #22C55E; font-size: 10px;")
            self._set_root_badge("Root 就绪", "success")
            version = device.root_version or ""
            self.root_label.set_full_text(f"{root} · {version or '已授权 uid=0'}")
            self.root_icon.setPixmap(icons.get_pixmap("shield", "#16A34A", 13))
            self.root_label.setToolTip(f"{root} 路径：{device.root_path}\n{device.root_uid}")
        else:
            self.dot_label.setStyleSheet("color: #F59E0B; font-size: 10px;")
            self._set_root_badge("Root 不可用", "warning")
            self.root_label.set_full_text(f"{root} 未授权或未找到")
            self.root_icon.setPixmap(icons.get_pixmap("shield_alert", "#D97706", 13))
            self.root_label.setToolTip(f"未能通过 {root} 获取 uid=0 权限。请确认手机已 Root 且已授权，或在应用管理页修改 Root 命令。")

    def _show_device_brief(self, device: DeviceInfo) -> None:
        self.device_name_label.set_full_text(device.display_name)
        self.device_name_label.setToolTip(device.display_name)
        detail = f"Android {device.android_version or '?'} · API {device.sdk or '?'}"
        self.device_detail_label.set_full_text(detail)
        self.device_detail_label.setToolTip(f"{detail}\n架构：{device.abi or '未知'}")
        self.serial_label.set_full_text(f"序列号：{device.serial}")
        self.serial_label.setToolTip(device.serial)

    def _set_root_badge(self, text: str, kind: str) -> None:
        palette = {
            "success": ("#ECFDF3", "#15803D"),
            "warning": ("#FFF7E8", "#B45309"),
            "danger": ("#FFF1F2", "#D93E44"),
            "neutral": ("#EEF1F6", "#64748B"),
        }
        bg, fg = palette.get(kind, palette["neutral"])
        self.root_badge.setText(text)
        self.root_badge.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: 9px; padding: 2px 7px; font-size: 10px; font-weight: 700; border: none;"
        )

    def set_active(self, index: int) -> None:
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)
            color = PRIMARY if i == index else "#7C879D"
            btn.setIcon(icons.get_icon(str(btn.property("iconName")), color, 18))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        resources.ensure_dirs()
        self.setWindowTitle(f"{resources.APP_NAME} · Root 应用管理工具")
        self.resize(1400, 900)
        self.setMinimumSize(1220, 800)
        self.setWindowIcon(icons.get_logo_icon())
        self.setStyleSheet(APP_QSS)

        self.log_store = LogStore(parent=self)
        self.history_store = HistoryStore(parent=self)
        self.root_store = RootSettingsStore()
        self.root_settings: RootSettings | None = self.root_store.load()
        if self.root_store.last_error:
            self.log_store.warning(f"读取 Root 命令设置失败，将重新选择：{self.root_store.last_error}")
        self._root_dialog_open = False
        self.client = AdbClient(root_command=self._root_command())
        self.scanning = False
        self.uninstalling = False
        self.freezing = False
        self._fg_refreshing = False
        self.scan_worker: ScanWorker | None = None
        self.fg_worker: ForegroundWorker | None = None
        self.uninstall_worker: UninstallWorker | None = None
        self._active_uninstall: tuple[AppInfo, str] | None = None
        self.freeze_worker: FreezeWorker | None = None
        self._active_freeze: tuple[AppInfo, str] | None = None
        self._manual_refresh = False
        self._started = False

        self.root_widget = QWidget()
        self.root_widget.setObjectName("RootWidget")
        self.setCentralWidget(self.root_widget)
        root_layout = QHBoxLayout(self.root_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = Sidebar()
        root_layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentStack")
        self.stack.setStyleSheet("QStackedWidget#ContentStack { background: #F4F6FB; border: none; }")
        self.apps_page = AppsPage()
        self.history_page = HistoryPage(self.history_store)
        self.logs_page = LogsPage(self.log_store)
        self.stack.addWidget(self.apps_page)
        self.stack.addWidget(self.history_page)
        self.stack.addWidget(self.logs_page)
        root_layout.addWidget(self.stack, 1)

        self.toast = Toast(self.root_widget)

        self.sidebar.nav_group.idClicked.connect(self._switch_page)
        self.apps_page.scan_requested.connect(self._on_manual_scan)
        self.apps_page.foreground_refresh_requested.connect(self.refresh_foreground)
        self.apps_page.uninstall_requested.connect(self.request_uninstall)
        self.apps_page.freeze_requested.connect(self.request_freeze)
        self.apps_page.root_command_requested.connect(self.change_root_settings)
        self.apps_page.notify.connect(self.show_toast)
        self.history_page.notify.connect(self.show_toast)
        self.logs_page.notify.connect(self.show_toast)
        self._refresh_root_command_ui()
        self.sidebar.update_device(None, scanning=False)
        self.apps_page.set_scanning(False)
        QTimer.singleShot(0, self._startup)

    # ================================================================== 启动 / 导航
    def _root_command(self) -> str:
        """当前生效的 Root 命令（未选择时使用内置默认 su 仅作界面占位）。"""
        return self.root_settings.command if self.root_settings is not None else RootSettings().command

    def _refresh_root_command_ui(self) -> None:
        command = self.root_settings.command if self.root_settings is not None else ""
        self.sidebar.set_root_command(command)
        self.apps_page.set_root_command(command)

    def _startup(self) -> None:
        if self._started:
            return
        self._started = True
        if self.root_settings is None:
            self.log_store.info(f"{resources.APP_NAME} v{resources.APP_VERSION} 启动，首次启动需要选择 Root 提权命令。")
            QTimer.singleShot(0, lambda: self.prompt_root_settings(first_run=True))
            return
        self.log_store.info(
            f"{resources.APP_NAME} v{resources.APP_VERSION} 启动，Root 提权命令：{self.root_settings.command}，"
            "开始自动加载应用列表与前台应用。"
        )
        self.start_scan(manual=False)

    # ================================================================== Root 命令设置
    def _apply_root_settings(self, settings: RootSettings, first_run: bool = False) -> bool:
        """保存设置并刷新界面文案；失败时保留旧状态。"""
        try:
            self.root_store.save(settings)
        except SettingsError as exc:
            self.log_store.error(f"保存 Root 提权命令设置失败：{exc}")
            MessageDialog(
                "保存设置失败",
                f"无法把 Root 提权命令保存到本机：\n{self.root_store.path}\n\n{exc}",
                kind="error",
                parent=self,
                ok_text="知道了",
            ).exec()
            return False
        self.root_settings = settings
        self._refresh_root_command_ui()
        self.log_store.success(f"已保存 Root 提权命令：{settings.describe()}")
        return True

    def prompt_root_settings(self, first_run: bool = True) -> None:
        """首次启动弹出 Root 命令选择；未选择时退出，不静默使用默认值。"""
        if self._root_dialog_open:
            return
        self._root_dialog_open = True
        try:
            dialog = RootCommandDialog(self, current=None, first_run=True)
            accepted = dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_settings is not None
            chosen = dialog.result_settings
        finally:
            self._root_dialog_open = False
        if not accepted or chosen is None:
            if first_run:
                self.log_store.warning("未选择 Root 命令，应用退出；下次启动会再次提示选择。")
                QTimer.singleShot(0, self.close)
            return
        if not self._apply_root_settings(chosen, first_run=True):
            QTimer.singleShot(0, self.close)
            return
        self.log_store.info("开始自动连接设备、加载应用列表与前台应用。")
        self.start_scan(manual=False)

    def change_root_settings(self) -> None:
        """主界面修改 Root 命令：保存成功后重新扫描设备。"""
        if self._root_dialog_open:
            return
        if self.root_settings is None:
            self.prompt_root_settings(first_run=True)
            return
        if self.scanning or self.uninstalling or self.freezing or self._fg_refreshing:
            self.show_toast("正在执行其他操作，请等待完成后再修改 Root 命令", "warning")
            return
        self._root_dialog_open = True
        try:
            dialog = RootCommandDialog(self, current=self.root_settings, first_run=False)
            accepted = dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_settings is not None
            chosen = dialog.result_settings
        finally:
            self._root_dialog_open = False
        if not accepted or chosen is None:
            self.log_store.info("已取消修改 Root 提权命令。")
            return
        if chosen == self.root_settings:
            self.log_store.info(f"Root 提权命令未变更：{chosen.describe()}")
            self.show_toast("Root 命令未变更", "info", 1800)
            return
        old = self.root_settings
        if not self._apply_root_settings(chosen, first_run=False):
            return
        self.log_store.info(f"Root 提权命令已切换：{old.command} → {chosen.command}，重新连接设备并扫描。")
        self.show_toast(f"Root 命令已切换为 {chosen.label}，正在重新扫描…", "info", 2200)
        self.start_scan(manual=False)

    def _switch_page(self, index: int) -> None:
        if index < 0 or index >= self.stack.count():
            return
        self.stack.setCurrentIndex(index)
        self.sidebar.set_active(index)
        if index == 1:
            self.history_page.refresh()
        if index == 2:
            self.logs_page._render()

    def _on_manual_scan(self) -> None:
        self.start_scan(manual=True)

    def show_toast(self, text: str, kind: str = "success", duration_ms: int = 2400) -> None:
        self.toast.show_message(text, kind, duration_ms)

    # ================================================================== 扫描流程
    def start_scan(self, manual: bool = False) -> None:
        if self.scanning:
            return
        if self.uninstalling:
            self.show_toast("正在卸载应用，请等待操作完成后再刷新", "warning")
            return
        if self.freezing:
            self.show_toast("正在冻结或解冻应用，请等待操作完成后再刷新", "warning")
            return
        if self._fg_refreshing:
            self.show_toast("正在刷新前台应用，请稍候", "warning")
            return
        self.scanning = True
        self._manual_refresh = manual
        first = not bool(self.apps_page.all_apps)
        if first:
            self.apps_page.set_scanning(True, f"正在通过 {self._root_command()} 请求 Root 权限并连接设备…", first_time=True)
        else:
            self.apps_page.set_scanning(True, f"正在通过 {self._root_command()} 重新连接设备…", first_time=False)
        self.sidebar.update_device(self.client.device if self.client.serial else None, scanning=True)
        if manual:
            self.log_store.info("用户手动刷新：重新读取设备、应用列表、图标与前台应用。")

        self.client = AdbClient(root_command=self._root_command())
        worker = ScanWorker(self.client, resources.HELPER_DEX)
        worker.signals.log.connect(self._write_log)
        worker.signals.stage.connect(self.apps_page.set_stage)
        worker.signals.device.connect(self._on_device)
        worker.signals.packages.connect(self.apps_page.set_basic_apps)
        worker.signals.foreground.connect(self.apps_page.set_foreground)
        worker.signals.metadata.connect(self.apps_page.set_metadata)
        worker.signals.finished.connect(self._on_scan_finished)
        self.scan_worker = worker
        worker.start()

    def _write_log(self, level: str, message: str) -> None:
        self.log_store.add(level, message)

    def _on_device(self, device: DeviceInfo) -> None:
        self.apps_page.set_device(device)
        if self.scanning:
            self.sidebar.update_device(device, scanning=True)
        else:
            self.sidebar.update_device(device, scanning=False)

    def _on_scan_finished(self, ok: bool, error: str) -> None:
        self.scanning = False
        self.apps_page.set_scanning(False)
        device = self.client.device if self.client.serial else None
        if ok:
            self.sidebar.update_device(device, scanning=False)
            if device is not None:
                self.setWindowTitle(f"{resources.APP_NAME} · {device.display_name}")
            n = len(self.apps_page.all_apps)
            fg = self.apps_page.foreground_pkg
            self.log_store.success(f"扫描流程完成：已加载 {n} 个应用，前台应用 {fg or '未识别'}。")
            self.show_toast(f"已加载 {n} 个应用并更新前台应用", "success")
            self.history_page.refresh()
            self.apps_page._update_action_buttons()
        else:
            self.sidebar.update_device(device, scanning=False, error=error)
            self.apps_page.set_scan_failed(error)
            self.apps_page._update_action_buttons()
            self._show_scan_error(error)
        self._manual_refresh = False

    def _show_scan_error(self, error: str) -> None:
        root = self._root_command()
        message = (
            f"{error}\n\n"
            "请检查以下项目后点击右上角“刷新”重试：\n"
            "1. 手机已通过 USB 连接，并在开发者选项中开启 USB 调试；\n"
            "2. 手机上已允许本机的 USB 调试授权；\n"
            f"3. 手机已通过 {root} 完成 Root 授权（如有弹窗请选择允许）；\n"
            "4. 如当前 Root 命令不适用于这台手机，可点击应用管理页顶部的 Root 命令按钮，"
            "切换为 su、suu 或其他可用命令后重新扫描。"
        )
        MessageDialog("扫描失败", message, kind="error", parent=self, ok_text="知道了").exec()

    # ================================================================== 前台应用刷新
    def refresh_foreground(self) -> None:
        if self.scanning or self.uninstalling or self.freezing:
            return
        if not self.client.serial:
            self.show_toast("设备尚未连接，无法刷新前台应用", "warning")
            return
        if self._fg_refreshing:
            return
        self._fg_refreshing = True
        self.apps_page.foreground_card.refresh_btn.setEnabled(False)
        self.apps_page.foreground_card.uninstall_btn.setEnabled(False)
        self.apps_page.foreground_card.freeze_btn.setEnabled(False)
        worker = ForegroundWorker(self.client)
        worker.signals.log.connect(self._write_log)
        worker.signals.finished.connect(self._on_foreground_finished)
        self.fg_worker = worker
        worker.start()

    def _on_foreground_finished(self, ok: bool, error: str, info: ForegroundInfo) -> None:
        self._fg_refreshing = False
        if ok:
            self.apps_page.set_foreground(info)
            self.apps_page._refresh_foreground_card()
            self.show_toast(f"前台应用已刷新：{self.apps_page.foreground_card.name_label.full_text()}", "success")
        else:
            self.apps_page.foreground = ForegroundInfo()
            self.apps_page.foreground_pkg = ""
            self.apps_page.foreground_card.set_app(None, error=error or "未识别到前台应用")
        self.apps_page._update_action_buttons()

    # ================================================================== 卸载流程
    def request_uninstall(self, app: AppInfo | None, source: str = "list") -> None:
        if app is None:
            return
        if self.scanning or self.uninstalling or self.freezing:
            self.show_toast("正在执行其他操作，请稍候", "warning")
            return
        latest = self.apps_page.all_apps.get(app.package) or app
        if not latest.metadata_loaded:
            self.show_toast("应用信息尚未读取完成，请稍候再试", "warning")
            return
        if not self.client.root_available:
            root = self._root_command()
            MessageDialog(
                "Root 权限不可用",
                f"未能通过 {root} 获取 Root 权限，无法卸载应用。\n\n请确认手机已 Root，且 {root} 已授权本机 USB 调试"
                "（需要时请在手机上允许弹窗）。也可以点击应用管理页顶部的 Root 命令按钮，切换为手机实际可用的 "
                "su、suu 或其他命令，然后重新扫描。",
                kind="warning",
                parent=self,
            ).exec()
            return
        root = self._root_command()
        dialog = ConfirmUninstallDialog(latest, parent=self, source=source, root_command=root)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.log_store.info(f"已取消卸载：{latest.display_name}（{latest.package}）")
            return
        self.uninstalling = True
        self._active_uninstall = (latest, source)
        self.apps_page.set_busy(True, f"正在卸载 {latest.display_name}…")
        self.show_toast(f"正在通过 {root} 卸载：{latest.display_name}", "info", 1800)
        worker = UninstallWorker(self.client, latest, self.history_store, foreground=(source == "foreground"))
        worker.signals.log.connect(self._write_log)
        worker.signals.finished.connect(self._on_uninstall_finished)
        self.uninstall_worker = worker
        worker.start()

    def _on_uninstall_finished(self, record: HistoryRecord) -> None:
        self.uninstalling = False
        self._active_uninstall = None
        self.apps_page.set_busy(False)
        if record.success and record.verified:
            self.apps_page.remove_app(record.package)
            self.history_page.refresh()
            self.show_toast(f"已卸载 {record.display_name}，已记入卸载记录", "success", 2800)
            self.apps_page._update_action_buttons()
            if record.foreground:
                # 前台应用被卸载后，自动重新识别新的前台应用
                QTimer.singleShot(400, self.refresh_foreground)
        else:
            self.show_toast(f"卸载失败：{record.display_name}", "error", 3000)
            message = (
                f"无法卸载「{record.display_name}」({record.package})。\n\n"
                f"{record.message or '未知错误'}\n\n"
                "应用列表保持不变，详细过程已写入“运行日志”。"
            )
            MessageDialog("卸载失败", message, kind="error", parent=self, ok_text="知道了").exec()

    # ================================================================== 冻结 / 解冻流程
    def request_freeze(self, app: AppInfo | None, source: str = "list") -> None:
        if app is None:
            return
        if self.scanning or self.uninstalling or self.freezing:
            self.show_toast("正在执行其他操作，请稍候", "warning")
            return
        latest = self.apps_page.all_apps.get(app.package) or app
        if not latest.metadata_loaded:
            self.show_toast("应用信息尚未读取完成，请稍候再试", "warning")
            return
        if not self.client.root_available:
            root = self._root_command()
            MessageDialog(
                "Root 权限不可用",
                f"未能通过 {root} 获取 Root 权限，无法冻结或解冻应用。\n\n请确认手机已 Root，且 {root} 已授权本机 USB 调试"
                "（需要时请在手机上允许弹窗）。也可以点击应用管理页顶部的 Root 命令按钮，切换为手机实际可用的 "
                "su、suu 或其他命令，然后重新扫描。",
                kind="warning",
                parent=self,
            ).exec()
            return
        target_frozen = not latest.is_frozen
        action = "冻结" if target_frozen else "解冻"
        if target_frozen and latest.freeze_blocked:
            MessageDialog(
                "系统核心组件已保护",
                f"「{latest.display_name}」({latest.package}) 属于系统核心组件。\n\n冻结后可能导致设备无法正常使用或无法操作，已禁止冻结该应用。",
                kind="warning",
                parent=self,
                ok_text="知道了",
            ).exec()
            return
        root = self._root_command()
        dialog = ConfirmFreezeDialog(latest, target_frozen, parent=self, source=source, root_command=root)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.log_store.info(f"已取消{action}：{latest.display_name}（{latest.package}）")
            return
        self.freezing = True
        self._active_freeze = (latest, source)
        self.apps_page.set_busy(True, f"正在{action} {latest.display_name}…")
        self.show_toast(f"正在通过 {root} {action}：{latest.display_name}", "info", 1800)
        worker = FreezeWorker(self.client, latest, target_frozen, foreground=(source == "foreground"))
        worker.signals.log.connect(self._write_log)
        worker.signals.finished.connect(self._on_freeze_finished)
        self.freeze_worker = worker
        worker.start()

    def _on_freeze_finished(self, result: FreezeResult) -> None:
        active = self._active_freeze
        source = active[1] if active is not None else ""
        self.freezing = False
        self._active_freeze = None
        self.apps_page.set_busy(False)
        action = "冻结" if result.frozen else "解冻"
        label = result.label or result.package
        was_foreground = source == "foreground" or self.apps_page.foreground_pkg == result.package
        if result.ok:
            self.apps_page.set_frozen(result.package, result.frozen)
            self.show_toast(f"已{action} {label}", "success", 2800)
            self.apps_page._update_action_buttons()
            if was_foreground:
                if result.frozen:
                    # 前台应用被冻结后，系统会回到桌面，需要重新识别新的前台应用
                    self.apps_page.foreground = ForegroundInfo()
                    self.apps_page.foreground_pkg = ""
                    self.apps_page.foreground_card.set_loading(True, "正在刷新前台应用…")
                    self.apps_page._update_action_buttons()
                    QTimer.singleShot(500, self.refresh_foreground)
                else:
                    QTimer.singleShot(300, self.refresh_foreground)
        else:
            self.show_toast(f"{action}失败：{label}", "error", 3000)
            if result.success and not result.verified:
                hint = "命令已执行，但未能读取到预期的状态。请点击右上角“刷新”核对设备上的实际状态。"
            else:
                hint = "应用状态保持不变，详细过程已写入“运行日志”。"
            message = f"无法{action}「{label}」({result.package})。\n\n{result.message or '未知错误'}\n\n{hint}"
            MessageDialog(f"{action}失败", message, kind="error", parent=self, ok_text="知道了").exec()

    # ================================================================== 窗口事件
    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast.reposition()

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        if self.uninstalling:
            event.ignore()
            self.show_toast("正在卸载应用，请等待操作完成后再关闭窗口", "warning")
            return
        if self.freezing:
            event.ignore()
            self.show_toast("正在冻结或解冻应用，请等待操作完成后再关闭窗口", "warning")
            return
        if self.scanning:
            event.ignore()
            self.show_toast("正在扫描设备，请稍候片刻再关闭窗口", "warning")
            return
        try:
            self.log_store.info(f"{resources.APP_NAME} 已退出。")
        except Exception:
            pass
        event.accept()
