"""Root 命令首次选择 / 修改弹窗与主窗口流程测试（离屏、隔离数据、无需手机）。

可单独运行：python tests/test_open_root_ui.py
也可由 unittest discover 执行（Qt 使用 offscreen 平台）。
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import QEventLoop, QObject, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QWidget  # noqa: E402

from app import resources  # noqa: E402

TEST_DATA = Path(tempfile.mkdtemp(prefix="appkeeper-openroot-"))
atexit.register(shutil.rmtree, TEST_DATA, ignore_errors=True)
resources.DATA_DIR = TEST_DATA
resources.LOG_DIR = TEST_DATA / "logs"
resources.HISTORY_FILE = TEST_DATA / "history.json"
resources.SETTINGS_FILE = TEST_DATA / "settings.json"
resources.TEMP_DIR = TEST_DATA / "temp"

from app.models import DeviceInfo  # noqa: E402
from app.root_settings import (  # noqa: E402
    MODE_CUSTOM,
    MODE_SU,
    MODE_SUU,
    RootCommandError,
    RootSettings,
    RootSettingsStore,
    SettingsError,
)
from app.ui import main_window as mwmod  # noqa: E402
from app.ui.root_command_dialog import RootCommandDialog  # noqa: E402
from app.ui.styles import APP_QSS  # noqa: E402

OUT = TEST_DATA / "shots"
OUT.mkdir(parents=True, exist_ok=True)
checks: list[tuple[str, bool, str]] = []


def check(cond: bool, name: str, detail: str = "") -> None:
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" | " + detail) if detail else ""), flush=True)


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(cond, timeout: float = 5.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        pump(30)
        if cond():
            return True
    return bool(cond())


def main() -> int:
    print("APP MODULE:", __import__("app").__file__, flush=True)
    app = QApplication(sys.argv)
    host = QWidget()
    host.setStyleSheet(APP_QSS)
    host.resize(1000, 760)
    host.show()
    pump(80)

    # ---------------- 1. 首次启动弹窗
    dlg = RootCommandDialog(host, current=None, first_run=True)
    dlg.show()
    pump(200)
    print("FIRST dialog size", dlg.size().width(), dlg.size().height(), flush=True)
    check(dlg.radio_su.isChecked(), "first_run defaults to su")
    check(not dlg.radio_suu.isChecked() and not dlg.radio_custom.isChecked(), "first_run only one radio selected")
    check(not dlg.custom_box.isVisible(), "custom input hidden for su")
    check(dlg.confirm_btn.text().strip() == "保存并开始扫描", "first_run confirm label", dlg.confirm_btn.text())
    check(dlg.cancel_btn.text().strip() == "退出", "first_run cancel label", dlg.cancel_btn.text())
    check("su -c '<Root 脚本>'" in dlg.preview_label.text(), "first_run preview", dlg.preview_label.text())
    check(dlg.result_settings is None, "no result before confirm")
    dlg.grab().save(str(OUT / "open_root_first_dialog.png"))

    QTest.mouseClick(dlg.cards[MODE_CUSTOM], Qt.MouseButton.LeftButton)
    pump(260)
    print("CUSTOM dialog size", dlg.size().width(), dlg.size().height(), "visible", dlg.custom_box.isVisible(), flush=True)
    check(dlg.radio_custom.isChecked(), "whole-card click selects custom")
    check(dlg.custom_box.isVisible(), "custom box visible")
    check(dlg.cards[MODE_CUSTOM].styleSheet().find("#6366F1") >= 0, "selected card highlighted")
    dlg.custom_edit.setText("su; rm -rf /")
    pump(80)
    QTest.mouseClick(dlg.confirm_btn, Qt.MouseButton.LeftButton)
    pump(200)
    check(dlg.isVisible() and dlg.result_settings is None, "invalid shell input rejected, dialog stays open")
    check(dlg.error_label.isVisible() and "Shell 符号" in dlg.error_label.text(), "invalid shell error shown", dlg.error_label.text())
    dlg.custom_edit.setText("su -c id")
    pump(80)
    QTest.mouseClick(dlg.confirm_btn, Qt.MouseButton.LeftButton)
    pump(160)
    check(dlg.isVisible() and "无需填写 -c" in dlg.error_label.text(), "su -c rejected", dlg.error_label.text())
    dlg.custom_edit.setText("  magisk   su  ")
    pump(260)
    check(dlg.error_label.isHidden(), "typing clears previous error")
    check("magisk su -c '<Root 脚本>'" in dlg.preview_label.text(), "normalized preview", dlg.preview_label.text())
    dlg.grab().save(str(OUT / "open_root_custom_dialog.png"))
    QTest.mouseClick(dlg.confirm_btn, Qt.MouseButton.LeftButton)
    pump(160)
    check(dlg.result() == QDialog.DialogCode.Accepted, "valid custom accepted")
    check(dlg.result_settings == RootSettings(mode=MODE_CUSTOM, command="magisk su"), "custom result normalized", repr(dlg.result_settings))
    dlg.deleteLater()
    pump(60)

    # ---------------- 2. 修改弹窗（预设 suu）
    mod = RootCommandDialog(host, current=RootSettings(mode=MODE_SUU, command="suu"), first_run=False)
    mod.show()
    pump(200)
    check(mod.radio_suu.isChecked() and not mod.custom_box.isVisible(), "modify preselects suu, custom hidden")
    check(mod.confirm_btn.text().strip() == "保存并重新扫描", "modify confirm label", mod.confirm_btn.text())
    check(mod.cancel_btn.text().strip() == "取消", "modify cancel label", mod.cancel_btn.text())
    check("suu -c '<Root 脚本>'" in mod.preview_label.text(), "suu preview", mod.preview_label.text())
    mod.grab().save(str(OUT / "open_root_modify_dialog.png"))
    mod.deleteLater()
    pump(60)

    # 预设 su
    su_dlg = RootCommandDialog(host, first_run=False)
    su_dlg.show()
    pump(160)
    check(su_dlg.radio_su.isChecked() and not su_dlg.custom_box.isVisible(), "modify without current defaults su")
    su_dlg.radio_suu.setChecked(True)
    pump(120)
    check("suu -c '<Root 脚本>'" in su_dlg.preview_label.text(), "radio toggle updates preview")
    su_dlg.deleteLater();
    pump(60)

    # 自定义回填
    cdlg = RootCommandDialog(host, current=RootSettings(mode=MODE_CUSTOM, command="/data/adb/magisk/su --auto-daemon"), first_run=False)
    cdlg.show()
    pump(200)
    check(cdlg.radio_custom.isChecked() and cdlg.custom_box.isVisible(), "custom current prefilled mode")
    check(cdlg.custom_edit.text() == "/data/adb/magisk/su --auto-daemon", "custom current prefilled text", cdlg.custom_edit.text())
    cdlg.radio_su.setChecked(True)
    pump(200)
    check(not cdlg.custom_box.isVisible(), "switching back hides custom box")
    cdlg.deleteLater();
    pump(60)
    host.close()
    pump(60)

    # ---------------- 3. MainWindow 首次启动 + 修改保存后重扫（假弹窗 + 假启动扫描）
    class FakeRootDialog:
        plan = None
        calls: list[dict] = []

        def __init__(self, parent=None, current=None, first_run=False):
            FakeRootDialog.calls.append({"current": current, "first_run": first_run})
            self.result_settings = None

        def exec(self):
            plan = FakeRootDialog.plan
            if callable(plan):
                plan = plan(self)
            if plan is None:
                return QDialog.DialogCode.Rejected
            self.result_settings = plan
            return QDialog.DialogCode.Accepted

    class FakeMessageDialog:
        calls: list[tuple] = []

        def __init__(self, title, message, kind="info", parent=None, ok_text="知道了", cancel_text=None):
            FakeMessageDialog.calls.append((title, message))

        def exec(self):
            return QDialog.DialogCode.Accepted

    scan_calls: list[tuple] = []

    def fake_start_scan(self, manual=False):
        scan_calls.append((manual, self._root_command()))

    orig_dialog = mwmod.RootCommandDialog
    orig_message = mwmod.MessageDialog
    orig_start_scan = mwmod.MainWindow.start_scan
    mwmod.RootCommandDialog = FakeRootDialog
    mwmod.MessageDialog = FakeMessageDialog
    mwmod.MainWindow.start_scan = fake_start_scan
    try:
        # 首次启动：选 suu
        FakeRootDialog.plan = RootSettings(mode=MODE_SUU, command="suu")
        win = mwmod.MainWindow()
        win.show()
        pump(300)
        print("FIRST FLOW calls", FakeRootDialog.calls, "scan_calls", scan_calls, flush=True)
        check(len(FakeRootDialog.calls) == 1 and FakeRootDialog.calls[0] == {"current": None, "first_run": True}, "first_start opens chooser with first_run=True")
        check(win.root_settings == RootSettings(mode=MODE_SUU, command="suu"), "first selection applied", repr(win.root_settings))
        saved = json.loads(resources.SETTINGS_FILE.read_text(encoding="utf-8"))
        check(saved == {"schema": 1, "root": {"mode": "suu", "command": "suu"}}, "settings persisted atomically", repr(saved))
        check(scan_calls == [(False, "suu")], "first selection triggers automatic scan", repr(scan_calls))
        check("suu Root" in win.apps_page.root_cmd_btn.text(), "header root button updated", win.apps_page.root_cmd_btn.text())
        check("通过 suu 获取 Root 权限" in win.apps_page.subtitle_label.text(), "subtitle updated", win.apps_page.subtitle_label.text())
        check(win.sidebar._root_command == "suu", "sidebar root command updated")
        check(any("已保存 Root 提权命令" in e.message for e in win.log_store.snapshot()), "selection logged")
        win.grab().save(str(OUT / "open_root_main_suu.png"))
        win.close()
        pump(120)

        # 重新构造一个无设置文件场景，验证拒绝选择则退出且不扫描
        resources.SETTINGS_FILE.unlink()
        FakeRootDialog.calls.clear()
        scan_calls.clear()
        FakeRootDialog.plan = None
        win_cancel = mwmod.MainWindow()
        win_cancel.show()
        pump(400)
        check(len(FakeRootDialog.calls) == 1, "first_run rejected dialog opened once")
        check(scan_calls == [] and not resources.SETTINGS_FILE.exists(), "reject does not save or scan")
        check(any("未选择 Root 命令，应用退出" in e.message for e in win_cancel.log_store.snapshot()), "reject logged and scheduled close")
        try:
            win_cancel.close()
            pump(80)
        except Exception:
            pass

        # 读取已有设置 → 首次弹窗不再出现；主界面修改
        RootSettingsStore().save(RootSettings(mode=MODE_SUU, command="suu"))
        FakeRootDialog.calls.clear()
        scan_calls.clear()
        FakeRootDialog.plan = None
        win2 = mwmod.MainWindow()
        win2.show()
        pump(300)
        check(FakeRootDialog.calls == [] and scan_calls == [(False, "suu")], "existing settings skip chooser and scan with suu", repr(scan_calls))

        # 取消修改
        win2.change_root_settings()
        pump(100)
        check(FakeRootDialog.calls[-1] == {"current": RootSettings(mode=MODE_SUU, command="suu"), "first_run": False}, "modify opens with current settings")
        check(win2.root_settings == RootSettings(mode=MODE_SUU, command="suu") and len(scan_calls) == 1, "cancel modify keeps settings, no rescan")

        # 选择相同值
        FakeRootDialog.plan = lambda d: win2.root_settings
        win2.change_root_settings()
        pump(80)
        check(len(scan_calls) == 1, "unchanged selection does not rescan")
        check(any("Root 提权命令未变更" in e.message for e in win2.log_store.snapshot()), "unchanged logged")

        # 切换自定义 magisk su → 保存并重扫
        FakeRootDialog.plan = RootSettings(mode=MODE_CUSTOM, command="magisk su")
        win2.change_root_settings()
        pump(150)
        check(win2.root_settings == RootSettings(mode=MODE_CUSTOM, command="magisk su"), "modify applied", repr(win2.root_settings))
        saved = json.loads(resources.SETTINGS_FILE.read_text(encoding="utf-8"))
        check(saved["root"] == {"mode": "custom", "command": "magisk su"}, "custom saved to JSON", repr(saved))
        check("magisk su Root" in win2.apps_page.root_cmd_btn.text(), "button shows custom command", win2.apps_page.root_cmd_btn.text())
        check(win2.sidebar._root_command == "magisk su", "sidebar reflects custom command")
        check(scan_calls[-1] == (False, "magisk su") and len(scan_calls) == 2, "modify triggers rescan with new command", repr(scan_calls))
        check(any("Root 提权命令已切换" in e.message for e in win2.log_store.snapshot()), "switch logged")

        # 保存失败：保留旧设置，不重扫，弹错误
        real_save = win2.root_store.save

        def broken_save(settings):
            raise SettingsError("测试：磁盘只读")

        win2.root_store.save = broken_save
        FakeRootDialog.plan = RootSettings(mode=MODE_SU, command="su")
        win2.change_root_settings()
        pump(120)
        check(win2.root_settings == RootSettings(mode=MODE_CUSTOM, command="magisk su"), "save failure keeps old settings")
        check(len(scan_calls) == 2, "save failure does not rescan")
        check(FakeMessageDialog.calls and FakeMessageDialog.calls[-1][0] == "保存设置失败", "save failure shows error dialog", repr(FakeMessageDialog.calls[-1][0] if FakeMessageDialog.calls else None))
        win2.root_store.save = real_save
        win2.close()
        pump(120)
    finally:
        mwmod.RootCommandDialog = orig_dialog
        mwmod.MessageDialog = orig_message
        mwmod.MainWindow.start_scan = orig_start_scan

    # ---------------- 4. 真正的 start_scan 使用已保存的自定义命令（假 adb / 假扫描 worker）
    class FakeSignal:
        def __init__(self):
            self._slots = []

        def connect(self, slot):
            self._slots.append(slot)

        def emit(self, *args):
            for slot in list(self._slots):
                slot(*args)

    fake_adb_clients: list = []
    fake_workers: list = []

    class FakeAdbClient:
        def __init__(self, adb_path=None, serial=None, root_command="suu"):
            self.root_command = root_command
            self.serial = None
            self.root_available = False
            self.device = DeviceInfo()
            fake_adb_clients.append(self)

    class FakeScanWorker(QObject):
        def __init__(self, client, helper_dex):
            super().__init__()
            self.client = client
            self.signals = SimpleNamespace(
                log=FakeSignal(), stage=FakeSignal(), device=FakeSignal(), packages=FakeSignal(),
                foreground=FakeSignal(), metadata=FakeSignal(), finished=FakeSignal(),
            )
            fake_workers.append(self)

        def start(self):
            QTimer.singleShot(80, self.finish)

        def finish(self):
            dev = DeviceInfo(
                serial="TEST1234", manufacturer="Test", model="Phone", android_version="9", sdk=28, abi="arm64-v8a",
                root_available=True, root_path=self.client.root_command.split()[0], root_command=self.client.root_command,
                root_version="27.0:MAGISKSU", root_uid="uid=0(root)",
            )
            self.client.device = dev
            self.client.serial = dev.serial
            self.client.root_available = True
            self.signals.log.emit("INFO", "测试扫描：使用 " + self.client.root_command)
            self.signals.stage.emit("测试扫描阶段")
            self.signals.device.emit(dev)
            self.signals.packages.emit([])
            self.signals.foreground.emit(None)
            self.signals.metadata.emit([])
            self.signals.finished.emit(True, "")

    orig_adb = mwmod.AdbClient
    orig_worker = mwmod.ScanWorker
    mwmod.AdbClient = FakeAdbClient
    mwmod.ScanWorker = FakeScanWorker
    FakeMessageDialog.calls.clear()
    try:
        win3 = mwmod.MainWindow()
        win3.show()
        ok = wait_until(lambda: len(fake_workers) == 1 and not win3.scanning, 5)
        pump(100)
        print("START_SCAN fake clients", [(c.root_command) for c in fake_adb_clients], "workers", len(fake_workers), flush=True)
        check(ok and len(fake_workers) == 1, "startup scan runs with fake backend")
        check(all(c.root_command == "magisk su" for c in fake_adb_clients), "AdbClient created with saved custom command", repr([c.root_command for c in fake_adb_clients]))
        check(win3.client is fake_workers[0].client, "worker receives configured client")
        check("magisk su · 27.0:MAGISKSU" in win3.sidebar.root_label.full_text(), "sidebar shows configured root + version", win3.sidebar.root_label.full_text())
        check("通过 magisk su 获取 Root 权限" in win3.apps_page.subtitle_label.text(), "page reflects configured command")
        check(not FakeMessageDialog.calls, "no error dialogs during fake scan", repr(FakeMessageDialog.calls))
        win3.grab().save(str(OUT / "open_root_main_custom_fake.png"))
        win3.close()
        pump(100)
    finally:
        mwmod.AdbClient = orig_adb
        mwmod.ScanWorker = orig_worker
        app.quit()

    failed = [c for c in checks if not c[1]]
    print(f"SMOKE DONE: {len(checks) - len(failed)}/{len(checks)} passed", flush=True)
    for name, _, detail in failed:
        print("  FAILED:", name, detail, flush=True)
    return 1 if failed else 0


class OpenRootUiTest(unittest.TestCase):
    def test_dialog_and_main_window_flow(self) -> None:
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    raise SystemExit(main())
