"""数据模型：设备、应用、卸载记录与结果。"""
from __future__ import annotations

import base64
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)*$")

# 卸载这些应用可能导致设备无法正常使用或丢失 Root，界面会额外提示。
CRITICAL_PACKAGES = {
    "android",
    "com.android.systemui",
    "com.android.settings",
    "com.android.phone",
    "com.android.server.telecom",
    "com.android.providers.settings",
    "com.android.providers.telephony",
    "com.android.providers.contacts",
    "com.android.providers.media",
    "com.android.packageinstaller",
    "com.google.android.packageinstaller",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.topjohnwu.magisk",
    "com.bbk.launcher2",
    "com.android.launcher3",
}

# 冻结（pm disable-user）后可能导致无法操作设备的核心组件，禁止冻结；已冻结的仍允许解冻。
FREEZE_PROTECTED_PACKAGES = CRITICAL_PACKAGES - {
    "com.google.android.gms",
    "com.google.android.gsf",
}

SYSTEM_PATH_PREFIXES = ("/system", "/product", "/vendor", "/odm", "/system_ext", "/prism", "/optics", "/mi_ext")


def now_iso() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def human_time(ts: float | int | None) -> str:
    if not ts:
        return "—"
    try:
        value = float(ts)
        if value > 1e12:  # 毫秒时间戳
            value /= 1000.0
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(value))
    except (ValueError, OSError, OverflowError):
        return "—"


def format_size(num: int | float | None) -> str:
    try:
        value = float(num or 0)
    except (TypeError, ValueError):
        return "—"
    if value <= 0:
        return "—"
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    while value >= 1024 and idx < len(units) - 1:
        value /= 1024.0
        idx += 1
    return f"{value:.1f} {units[idx]}" if idx else f"{int(value)} B"


@dataclass
class DeviceInfo:
    serial: str = ""
    manufacturer: str = ""
    model: str = ""
    android_version: str = ""
    sdk: int = 0
    abi: str = ""
    root_available: bool = False
    root_path: str = ""
    root_command: str = ""
    root_version: str = ""
    root_uid: str = ""
    error: str = ""

    @property
    def display_name(self) -> str:
        name = " ".join(x for x in (self.manufacturer, self.model) if x).strip()
        if self.model.lower().startswith(self.manufacturer.lower()) and self.manufacturer:
            name = self.model
        return name or self.serial or "未知设备"

    @property
    def root_label(self) -> str:
        return "Root 已就绪" if self.root_available else "Root 不可用"


@dataclass
class AppInfo:
    package: str = ""
    label: str = ""
    version_name: str = ""
    version_code: int = 0
    uid: int = -1
    is_system: bool = False
    enabled: bool = True
    enabled_setting: int = 0
    target_sdk: int = 0
    min_sdk: int = 0
    install_time: int = 0
    update_time: int = 0
    apk_path: str = ""
    data_dir: str = ""
    process: str = ""
    apk_size: int = 0
    permission_count: int = 0
    icon_png: bytes | None = None
    metadata_loaded: bool = False

    @property
    def display_name(self) -> str:
        return self.label or self.package

    @property
    def type_label(self) -> str:
        return "系统应用" if self.is_system else "用户应用"

    @property
    def method_key(self) -> str:
        return "system" if self.is_system else "user"

    @property
    def method_label(self) -> str:
        return "系统应用 · 当前用户(0) 卸载" if self.is_system else "用户应用 · 完整卸载"

    @property
    def command(self) -> str:
        if self.is_system:
            return f"pm uninstall --user 0 {self.package}"
        return f"pm uninstall {self.package}"

    @property
    def is_frozen(self) -> bool:
        """当前用户(0)下是否处于冻结/禁用状态。

        Android PackageManager 的 enabled_setting：2=disabled，3=disabled-user，
        4=disabled-until-used；另外 ApplicationInfo.enabled 为 False 也视为已禁用。
        """
        return (not self.enabled) or self.enabled_setting in (2, 3, 4)

    @property
    def freeze_blocked(self) -> bool:
        """是否属于禁止冻结的系统核心组件。"""
        return self.package in FREEZE_PROTECTED_PACKAGES

    def freeze_command(self, freeze: bool) -> str:
        action = "disable-user" if freeze else "enable"
        return f"pm {action} --user 0 {self.package}"

    @property
    def install_time_label(self) -> str:
        return human_time(self.install_time)

    @property
    def apk_size_label(self) -> str:
        return format_size(self.apk_size)

    def foreground_clone(self) -> "AppInfo":
        """前台应用可能是不在列表中的包（极少见），构造最小可展示对象。"""
        return self

    @classmethod
    def from_basic(cls, package: str, apk_path: str = "", uid: int = -1, is_system: bool | None = None) -> "AppInfo":
        if is_system is None:
            is_system = apk_path.startswith(SYSTEM_PATH_PREFIXES)
        return cls(package=package, apk_path=apk_path, uid=uid, is_system=bool(is_system))

    @classmethod
    def from_metadata(cls, raw: dict[str, Any], basic: "AppInfo | None" = None) -> "AppInfo":
        icon_png = None
        icon_b64 = raw.get("icon")
        if icon_b64:
            try:
                icon_png = base64.b64decode(icon_b64, validate=False)
            except Exception:
                icon_png = None
        app = cls(
            package=str(raw.get("package") or (basic.package if basic else "")),
            label=str(raw.get("label") or ""),
            version_name=str(raw.get("version_name") or ""),
            version_code=int(raw.get("version_code") or 0),
            uid=int(raw.get("uid") if raw.get("uid") is not None else (basic.uid if basic else -1)),
            is_system=bool(raw.get("is_system")) if raw.get("is_system") is not None else bool(basic and basic.is_system),
            enabled=bool(raw.get("enabled", basic.enabled if basic else True)),
            enabled_setting=int(raw.get("enabled_setting", basic.enabled_setting if basic else 0) or 0),
            target_sdk=int(raw.get("target_sdk") or 0),
            min_sdk=int(raw.get("min_sdk") or 0),
            install_time=int(raw.get("install_time") or 0),
            update_time=int(raw.get("update_time") or 0),
            apk_path=str(raw.get("apk_path") or (basic.apk_path if basic else "")),
            data_dir=str(raw.get("data_dir") or ""),
            process=str(raw.get("process") or ""),
            apk_size=int(raw.get("apk_size") or 0),
            permission_count=int(raw.get("permission_count") or 0),
            icon_png=icon_png,
            metadata_loaded=True,
        )
        if not app.label:
            app.label = app.package
        return app


@dataclass
class ForegroundInfo:
    package: str = ""
    activity: str = ""
    source: str = ""


@dataclass
class UninstallResult:
    success: bool = False
    command: str = ""
    output: str = ""
    verified: bool = False
    message: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.success and self.verified)


@dataclass
class FreezeResult:
    package: str = ""
    label: str = ""
    # 本次操作的目标状态：True=冻结，False=解冻（仅 ok 时表示已生效）
    frozen: bool = False
    success: bool = False
    command: str = ""
    output: str = ""
    verified: bool = False
    message: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.success and self.verified)


@dataclass
class HistoryRecord:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)
    time_text: str = field(default_factory=now_iso)
    package: str = ""
    label: str = ""
    version_name: str = ""
    is_system: bool = False
    method: str = ""
    command: str = ""
    success: bool = False
    verified: bool = False
    message: str = ""
    serial: str = ""
    device_model: str = ""
    icon_b64: str = ""
    foreground: bool = False
    root_tool: str = ""

    @property
    def display_name(self) -> str:
        return self.label or self.package

    @property
    def type_label(self) -> str:
        return "系统应用" if self.is_system else "用户应用"

    @property
    def status_label(self) -> str:
        return "已卸载" if (self.success and self.verified) else "失败"

    @property
    def record_method(self) -> str:
        return self.method or ("当前用户(0)" if self.is_system else "完整卸载")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "time": self.time_text,
            "package": self.package,
            "label": self.label,
            "version_name": self.version_name,
            "is_system": self.is_system,
            "method": self.method,
            "command": self.command,
            "success": self.success,
            "verified": self.verified,
            "message": self.message,
            "serial": self.serial,
            "device_model": self.device_model,
            "icon_b64": self.icon_b64,
            "foreground": self.foreground,
            "root_tool": self.root_tool,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "HistoryRecord":
        return cls(
            id=str(raw.get("id") or uuid.uuid4().hex[:12]),
            timestamp=float(raw.get("timestamp") or 0),
            time_text=str(raw.get("time") or ""),
            package=str(raw.get("package") or ""),
            label=str(raw.get("label") or ""),
            version_name=str(raw.get("version_name") or ""),
            is_system=bool(raw.get("is_system")),
            method=str(raw.get("method") or ""),
            command=str(raw.get("command") or ""),
            success=bool(raw.get("success")),
            verified=bool(raw.get("verified")),
            message=str(raw.get("message") or ""),
            serial=str(raw.get("serial") or ""),
            device_model=str(raw.get("device_model") or ""),
            icon_b64=str(raw.get("icon_b64") or ""),
            foreground=bool(raw.get("foreground")),
            root_tool=str(raw.get("root_tool") or ""),
        )
