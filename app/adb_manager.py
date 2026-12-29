"""adb 通信与 Root 提权执行层。

用户可以选择 su、suu 或其他兼容 ``<命令> -c <脚本>`` 的 Root 工具。
需要 Root 的脚本以 base64 传输，再由所选工具在设备端解码执行；
不依赖某个固定的 su 实现，也不经过 Windows 命令行拼接。
"""
from __future__ import annotations

import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import resources
from .models import (
    FREEZE_PROTECTED_PACKAGES,
    PACKAGE_RE,
    AppInfo,
    DeviceInfo,
    ForegroundInfo,
    FreezeResult,
    UninstallResult,
)
from .root_settings import normalize_root_command

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEVNULL = getattr(subprocess, "DEVNULL", subprocess.PIPE)

LogFn = Callable[[str, str], Any]


class AdbError(RuntimeError):
    pass


class DeviceError(AdbError):
    pass


class RootError(AdbError):
    pass


@dataclass
class RootResult:
    stdout: str = ""
    stderr: str = ""
    exit_code: int = -1

    @property
    def output(self) -> str:
        parts = [p for p in (self.stdout.strip(), self.stderr.strip()) if p]
        return "\n".join(parts)


def _creationflags() -> int:
    return CREATE_NO_WINDOW if os.name == "nt" else 0


def find_adb() -> str:
    env_path = os.environ.get("ADB_PATH", "").strip().strip('"')
    candidates: list[str] = []
    if env_path:
        candidates.append(env_path)
    which = shutil.which("adb")
    if which:
        candidates.append(which)
    local = resources.APP_DIR / ("adb.exe" if os.name == "nt" else "adb")
    candidates.append(str(local))
    candidates.append(str(resources.APP_DIR / "tools" / ("adb.exe" if os.name == "nt" else "adb")))
    # 随应用一起分发的精简 platform-tools（adb.exe + AdbWinApi.dll + AdbWinUsbApi.dll）
    adb_name = "adb.exe" if os.name == "nt" else "adb"
    candidates.append(str(resources.APP_DIR / "tools" / "platform-tools" / adb_name))
    if getattr(sys, "frozen", False):
        # PyInstaller 单文件运行时，随程序打包的 adb 位于解包目录 _MEIPASS/tools/platform-tools
        candidates.append(str(resources.BUNDLE_DIR / "tools" / "platform-tools" / adb_name))
    for env_key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        sdk = os.environ.get(env_key)
        if sdk:
            candidates.append(str(Path(sdk) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")))
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.append(str(Path(local_app) / "Android" / "Sdk" / "platform-tools" / "adb.exe"))
    seen: set[str] = set()
    for candidate in candidates:
        if candidate and candidate not in seen and Path(candidate).is_file():
            return candidate
        seen.add(candidate)
    raise AdbError("未找到 adb。请安装 Android Platform Tools 并将 adb 加入 PATH，或把 adb.exe 放到项目目录后重试。")


def parse_foreground(text: str) -> ForegroundInfo:
    """从 dumpsys activity / dumpsys window 文本中提取当前前台包名。"""
    if not text:
        return ForegroundInfo()
    lines = text.splitlines()
    patterns = [
        ("topResumedActivity", re.compile(r"topResumedActivity")),
        ("mResumedActivity", re.compile(r"mResumedActivity")),
        ("ResumedActivity", re.compile(r"\bResumedActivity\b")),
        ("mFocusedApp", re.compile(r"mFocusedApp")),
        ("mCurrentFocus", re.compile(r"mCurrentFocus")),
    ]

    def extract(line: str) -> tuple[str, str]:
        match = re.search(r"\bu\d+\s+([A-Za-z][A-Za-z0-9_.]*)/([^\s}]+)", line)
        if not match:
            match = re.search(r"\b([A-Za-z][A-Za-z0-9_.]*)/([^\s}]+)", line)
        if not match:
            return "", ""
        pkg, activity = match.group(1), match.group(2).rstrip("}")
        if not PACKAGE_RE.match(pkg):
            return "", ""
        return pkg, activity

    for label, regex in patterns:
        for line in lines:
            if not regex.search(line):
                continue
            pkg, activity = extract(line)
            if pkg:
                return ForegroundInfo(package=pkg, activity=activity, source=label)
    return ForegroundInfo()


class AdbClient:
    def __init__(self, adb_path: str | None = None, serial: str | None = None, root_command: str = "su") -> None:
        self.adb_path: str = adb_path or ""
        self.serial: str = serial or ""
        self.root_command: str = normalize_root_command(root_command or "su")
        self.root_path: str = ""
        self.root_tokens: list[str] = []
        self.root_version: str = ""
        self.root_uid: str = ""
        self.root_available: bool = False
        self.device: DeviceInfo = DeviceInfo()

    @property
    def root_display(self) -> str:
        """用于日志与提示的 Root 工具描述：解析后的路径优先，否则为当前配置。"""
        return self.root_path or self.root_command

    # ------------------------------------------------------------------ 基础执行
    def _base(self, args: list[str]) -> list[str]:
        if not self.adb_path:
            self.adb_path = find_adb()
        base = [self.adb_path]
        if self.serial:
            base += ["-s", self.serial]
        return base + args

    def _run(self, args: list[str], timeout: float = 30, binary: bool = False) -> tuple[Any, str, int]:
        cmd = self._base(args)
        try:
            cp = subprocess.run(
                cmd,
                capture_output=True,
                stdin=DEVNULL,
                timeout=timeout,
                creationflags=_creationflags(),
            )
        except FileNotFoundError as exc:
            raise AdbError(f"无法启动 adb：{exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise AdbError(f"adb 命令超时（{int(timeout)} 秒）：{' '.join(args[:2])}") from exc
        except OSError as exc:
            raise AdbError(f"adb 执行失败：{exc}") from exc
        err = cp.stderr.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n").strip()
        if binary:
            return cp.stdout, err, cp.returncode
        out = cp.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        return out, err, cp.returncode

    # ------------------------------------------------------------------ 设备连接
    def list_devices(self) -> list[dict[str, str]]:
        out, err, rc = self._run(["devices", "-l"], timeout=20)
        if rc != 0:
            raise DeviceError(f"adb devices 执行失败：{err or out.strip()}")
        devices: list[dict[str, str]] = []
        for line in out.splitlines()[1:]:
            line = line.strip()
            if not line or line.startswith("*"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            attrs: dict[str, str] = {}
            for token in parts[2:]:
                if ":" in token:
                    key, value = token.split(":", 1)
                    attrs[key] = value
            devices.append({"serial": parts[0], "state": parts[1], **attrs})
        return devices

    def connect(self) -> str:
        """选择一台在线设备并设置 serial。"""
        self.adb_path = self.adb_path or find_adb()
        devices = self.list_devices()
        online = [d for d in devices if d.get("state") == "device"]
        if not online:
            if not devices:
                raise DeviceError("未检测到已连接的 Android 设备。请用 USB 连接手机，并在开发者选项中开启 USB 调试。")
            unauthorized = [d["serial"] for d in devices if d.get("state") == "unauthorized"]
            if unauthorized:
                raise DeviceError("设备尚未授权 USB 调试。请解锁手机，在“允许 USB 调试吗？”弹窗中点击允许后重试。")
            offline = [d["serial"] for d in devices if d.get("state") == "offline"]
            if offline:
                raise DeviceError("设备处于 offline 状态，请重新插拔 USB 数据线后重试。")
            states = ", ".join(f"{d['serial']}({d.get('state')})" for d in devices)
            raise DeviceError(f"没有处于可用状态的设备：{states}")
        if self.serial and any(d["serial"] == self.serial for d in online):
            return self.serial
        self.serial = online[0]["serial"]
        return self.serial

    def get_device_info(self) -> DeviceInfo:
        if not self.serial:
            raise DeviceError("尚未连接设备")
        props = ["ro.product.manufacturer", "ro.product.model", "ro.build.version.release", "ro.build.version.sdk",
                 "ro.product.cpu.abi", "ro.product.device"]
        command = "; ".join(f"getprop {p}" for p in props)
        out = self._shell_out(command, timeout=20)
        values = out.splitlines()
        values += [""] * (len(props) - len(values))
        try:
            sdk = int(values[3].strip() or 0)
        except ValueError:
            sdk = 0
        self.device = DeviceInfo(
            serial=self.serial,
            manufacturer=values[0].strip(),
            model=values[1].strip(),
            android_version=values[2].strip(),
            sdk=sdk,
            abi=values[4].strip(),
            root_available=self.root_available,
            root_path=self.root_path,
            root_command=self.root_command,
            root_version=self.root_version,
            root_uid=self.root_uid,
        )
        return self.device

    # ------------------------------------------------------------------ Root 提权命令
    _FIXED_ROOT_PATHS: dict[str, tuple[str, ...]] = {
        "su": (
            "/system/bin/su", "/system/xbin/su", "/sbin/su", "/su/bin/su",
            "/data/adb/ksu/bin/su", "/data/adb/ap/bin/su", "/data/adb/magisk/su",
        ),
        "suu": (
            "/sbin/suu", "/system/bin/suu", "/system/xbin/suu",
            "/data/adb/ksu/bin/suu", "/data/adb/ap/bin/suu", "/data/adb/magisk/suu",
        ),
    }

    def _root_candidates(self) -> list[list[str]]:
        """按当前 root_command 生成候选调用参数列表（不执行 Root）。"""
        tokens = shlex.split(self.root_command)
        first, rest = tokens[0], tokens[1:]
        candidates: list[list[str]] = []

        def add(candidate: list[str]) -> None:
            if candidate and candidate not in candidates:
                candidates.append(candidate)

        if "/" in first:
            add(tokens)
            return candidates

        if len(tokens) == 1 and first in self._FIXED_ROOT_PATHS:
            fixed = self._FIXED_ROOT_PATHS[first]
            path_list = " ".join(shlex.quote(p) for p in fixed)
            script = (
                f"command -v {shlex.quote(first)} 2>/dev/null; "
                f'for p in {path_list}; do [ -x "$p" ] && echo "$p"; done'
            )
            resolved: list[str] = []
            try:
                out, _, _ = self._run(["shell", script], timeout=15)
                for line in out.splitlines():
                    path = line.strip()
                    if path.startswith("/") and path not in resolved:
                        resolved.append(path)
            except AdbError:
                resolved = []
            for path in resolved:
                add([path])
            if not resolved:
                # 发现脚本异常时退回逐个探测已知路径
                for path in fixed:
                    add([path])
            return candidates

        # 自定义命令：解析首个可执行文件，同时保留后续参数（例如 magisk su）
        resolved_paths: list[str] = []
        try:
            out, _, _ = self._run(["shell", f"command -v {shlex.quote(first)} 2>/dev/null"], timeout=15)
            for line in out.splitlines():
                path = line.strip()
                if path.startswith("/") and " " not in path and path not in resolved_paths:
                    resolved_paths.append(path)
        except AdbError:
            resolved_paths = []
        for path in resolved_paths:
            add([path, *rest])
        # 未解析到路径时仍可尝试原样调用（适用于设备 shell 内置命令或别名）
        add(list(tokens))
        return candidates

    def _test_root(self, tokens: list[str]) -> tuple[bool, str, str]:
        remote = shlex.join([*tokens, "-c", "id"])
        try:
            out, err, rc = self._run(["shell", remote], timeout=40)
        except AdbError as exc:
            return False, "", str(exc)
        if rc == 0 and re.search(r"uid=0\b", out):
            return True, out.strip(), ""
        return False, "", (err or out).strip()[-300:]

    def _probe_root_version(self, tokens: list[str]) -> str:
        try:
            remote = shlex.join([*tokens, "-v"])
            out, _, _ = self._run(["shell", remote], timeout=10)
            lines = [line.strip() for line in out.splitlines() if line.strip()]
            return lines[0][:120] if lines else ""
        except AdbError:
            return ""

    def discover_root(self, log: LogFn | None = None) -> bool:
        """查找当前选择的 Root 命令并请求授权；成功返回 True，并记录路径/版本。"""
        if not self.serial:
            self.connect()
        self.root_available = False
        self.root_tokens = []
        self.root_path = ""
        self.root_version = ""
        self.root_uid = ""
        candidates = self._root_candidates()
        errors: list[str] = []
        for tokens in candidates:
            ok, uid_line, error = self._test_root(tokens)
            if ok:
                self.root_tokens = list(tokens)
                self.root_path = shlex.join(tokens)
                self.root_available = True
                self.root_uid = uid_line
                version = self._probe_root_version(tokens)
                self.root_version = version
                if log:
                    log("INFO", f"已通过 {self.root_path} 获取 Root 权限（uid=0，{version or '未知版本'}）")
                self.device.root_available = True
                self.device.root_path = self.root_path
                self.device.root_command = self.root_command
                self.device.root_version = version
                self.device.root_uid = uid_line
                self.device.error = ""
                return True
            if error and len(errors) < 3:
                errors.append(f"{shlex.join(tokens)}: {error}")
        detail = "；".join(errors)[:400]
        self.device.root_available = False
        self.device.root_path = ""
        self.device.root_command = self.root_command
        self.device.root_version = ""
        self.device.root_uid = ""
        self.device.error = f"{self.root_command} Root 不可用"
        if log:
            hint = "请确认手机已 Root、所选 Root 命令可用，并已授权本机 USB 调试；可在主界面修改 Root 命令后重试。"
            log("WARN", f"未能通过 {self.root_command} 获取 Root 权限，将无法卸载或冻结应用。{('详情：' + detail) if detail else hint}")
        return False

    def run_as_root(self, command: str, timeout: float = 90, tokens: list[str] | None = None) -> RootResult:
        """使用当前 Root 工具执行设备端脚本，并解析脚本退出码。"""
        active = list(tokens) if tokens else list(self.root_tokens)
        if not active:
            raise RootError(f"未找到可用的 Root 命令（{self.root_command}），无法执行 Root 命令")
        script = f"{command}\n__anddel_rc=$?\necho __ANDDEL_EXIT:$__anddel_rc\n"
        encoded = base64.b64encode(script.encode("utf-8")).decode("ascii")
        snippet = f"echo {encoded} | base64 -d | sh"
        remote = shlex.join([*active, "-c", snippet])
        out, err, rc = self._run(["shell", remote], timeout=timeout)
        match = re.search(r"__ANDDEL_EXIT:(\d+)", out)
        if not match:
            detail = (err or out).strip()[-500:]
            raise RootError(f"{self.root_command} 未返回退出码（adb rc={rc}）：{detail or '无输出'}")
        code = int(match.group(1))
        cleaned = out.replace(match.group(0), "").rstrip()
        return RootResult(stdout=cleaned, stderr=err, exit_code=code)

    # ------------------------------------------------------------------ shell / 包列表
    def _shell_out(self, command: str, timeout: float = 30) -> str:
        out, err, rc = self._run(["shell", command], timeout=timeout)
        if rc != 0:
            raise AdbError(f"adb shell 失败（rc={rc}）：{(err or out).strip()[-400:]}")
        return out

    @staticmethod
    def _parse_package_path_line(line: str) -> tuple[str, str, int] | None:
        line = line.strip()
        if not line.startswith("package:"):
            return None
        body = line[len("package:"):].strip()
        uid = -1
        uid_match = re.search(r"\s+uid:(\d+)", body)
        if uid_match:
            uid = int(uid_match.group(1))
            body = body[:uid_match.start()].strip()
        if "=" not in body:
            pkg = body
            apk_path = ""
        else:
            apk_path, pkg = body.rsplit("=", 1)
        pkg = pkg.strip()
        if not PACKAGE_RE.match(pkg):
            return None
        return apk_path.strip(), pkg, uid

    def list_packages_basic(self) -> list[AppInfo]:
        out = self._shell_out("pm list packages -f -U --user 0", timeout=60)
        packages: dict[str, AppInfo] = {}
        for line in out.splitlines():
            parsed = self._parse_package_path_line(line)
            if not parsed:
                continue
            apk_path, pkg, uid = parsed
            packages[pkg] = AppInfo(package=pkg, apk_path=apk_path, uid=uid, is_system=apk_path.startswith((
                "/system", "/product", "/vendor", "/odm", "/system_ext", "/prism", "/optics")))

        system_pkgs: set[str] = set()
        try:
            sys_out = self._shell_out("pm list packages -s --user 0", timeout=40)
            for line in sys_out.splitlines():
                line = line.strip()
                if line.startswith("package:"):
                    system_pkgs.add(line[len("package:"):].strip())
        except AdbError:
            system_pkgs = set()
        for pkg, app in packages.items():
            if system_pkgs and pkg in system_pkgs:
                app.is_system = True
        # 当前用户(0)下被禁用/冻结的应用（含 pm disable-user 的结果）
        try:
            disabled_out = self._shell_out("pm list packages -d --user 0", timeout=40)
            disabled_pkgs = {
                line.strip()[len("package:"):].strip()
                for line in disabled_out.splitlines()
                if line.strip().startswith("package:")
            }
            for pkg, app in packages.items():
                if pkg in disabled_pkgs:
                    app.enabled = False
                    app.enabled_setting = 3
        except AdbError:
            pass
        # 个别精简系统可能没有 -s 输出，再兜底用不带 --user 的列表
        if not system_pkgs:
            try:
                sys_out = self._shell_out("pm list packages -s", timeout=40)
                system_pkgs = {line.strip()[len("package:"):].strip() for line in sys_out.splitlines() if line.strip().startswith("package:")}
                for pkg, app in packages.items():
                    if pkg in system_pkgs:
                        app.is_system = True
            except AdbError:
                pass
        return sorted(packages.values(), key=lambda a: a.package.lower())

    def _plain_script(self, script: str, timeout: float = 120) -> tuple[str, int]:
        full = script + "\necho __ANDDEL_EXIT:$?\n"
        out, err, rc = self._run(["shell", full], timeout=timeout)
        match = re.search(r"__ANDDEL_EXIT:(\d+)", out)
        if not match:
            raise AdbError(f"设备端脚本未返回退出码：{(err or out).strip()[-400:]}")
        return out.replace(match.group(0), "").rstrip(), int(match.group(1))

    # ------------------------------------------------------------------ 前台应用
    def detect_foreground(self) -> ForegroundInfo:
        if not self.serial:
            raise DeviceError("尚未连接设备")
        text = ""
        try:
            if self.root_tokens and self.root_available:
                res = self.run_as_root("dumpsys activity activities", timeout=45)
                text = res.output
            else:
                text = self._shell_out("dumpsys activity activities", timeout=45)
        except AdbError:
            text = ""
        info = parse_foreground(text)
        if info.package:
            return info
        # 第二来源：窗口焦点
        try:
            if self.root_tokens and self.root_available:
                focus = self.run_as_root("dumpsys window windows", timeout=45).output
            else:
                focus = self._shell_out("dumpsys window windows", timeout=45)
        except AdbError:
            focus = ""
        info = parse_foreground(focus)
        if info.package:
            info.source = info.source or "dumpsys window windows"
        return info

    # ------------------------------------------------------------------ 设备端元数据辅助程序
    def fetch_metadata(self, helper_dex: Path | str | None = None, use_root: bool = True) -> dict[str, Any]:
        helper = Path(helper_dex) if helper_dex else resources.HELPER_DEX
        if not helper.is_file():
            raise AdbError(f"缺少设备端辅助程序：{helper}")
        out, err, rc = self._run(["push", str(helper), resources.REMOTE_DEX], timeout=30)
        if rc != 0:
            raise AdbError(f"推送元数据辅助程序失败：{(err or out).strip()[-400:]}")
        try:
            self._run(["shell", f"chmod 644 {resources.REMOTE_DEX}"], timeout=10)
        except AdbError:
            pass
        script = (
            f"rm -f {resources.REMOTE_JSON}; "
            f"CLASSPATH={resources.REMOTE_DEX} /system/bin/app_process /system/bin anddelroot.AppMetaDump {resources.REMOTE_JSON}; "
            "echo __ANDDEL_EXIT:$?"
        )
        exit_code = -1
        output = ""
        if use_root and self.root_tokens and self.root_available:
            res = self.run_as_root(script, timeout=150)
            exit_code = res.exit_code
            output = res.output
        else:
            try:
                cleaned, exit_code = self._plain_script(script, timeout=150)
                output = cleaned
            except AdbError as exc:
                raise AdbError(f"元数据辅助程序执行失败：{exc}") from exc
        raw, err, rc = self._run(["exec-out", "cat", resources.REMOTE_JSON], timeout=60, binary=True)
        payload: dict[str, Any] | None = None
        if rc == 0 and raw:
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise AdbError(f"解析设备端应用信息失败：{exc}") from exc
        try:
            if self.root_tokens and self.root_available:
                self.run_as_root(f"rm -f {resources.REMOTE_JSON}", timeout=15)
            else:
                self._run(["shell", f"rm -f {resources.REMOTE_JSON}"], timeout=15)
        except AdbError:
            pass
        if payload is None:
            raise AdbError(f"未读取到设备端应用信息（exit={exit_code}）：{output[-400:] if output else err[-400:]}")
        if not payload.get("ok"):
            raise AdbError(f"设备端辅助程序返回错误：{payload.get('error') or output[-400:] or '未知错误'}")
        if exit_code not in (0, -1) and payload.get("ok"):
            # payload 成功即视为成功，但保留 exit_code 给调用方日志
            payload["_exit_code"] = exit_code
        return payload

    # ------------------------------------------------------------------ 卸载
    def uninstall(self, package: str, is_system: bool) -> UninstallResult:
        package = (package or "").strip()
        if not PACKAGE_RE.match(package):
            raise AdbError(f"包名不合法：{package!r}")
        if not self.root_available or not self.root_tokens:
            raise RootError("Root 权限不可用，无法卸载应用")
        command = f"pm uninstall --user 0 {package}" if is_system else f"pm uninstall {package}"
        res = self.run_as_root(command, timeout=100)
        output = res.output
        command_ok = res.exit_code == 0 and bool(re.search(r"\bSuccess\b", res.stdout))
        if not command_ok:
            message = output or f"pm 未返回 Success（exit={res.exit_code}）"
            return UninstallResult(success=False, command=command, output=message, verified=False, message=message)
        # 卸载后校验：当前用户(0) 的包列表中不应再出现该包
        verified = False
        verify_output = ""
        try:
            check = self.run_as_root(f"pm list packages --user 0 {package}", timeout=40)
            verify_output = check.output
            still_present = any(line.strip() == f"package:{package}" for line in check.stdout.splitlines())
            verified = not still_present
        except RootError as exc:
            verify_output = str(exc)
            verified = False
        if verified:
            return UninstallResult(success=True, command=command, output=output, verified=True, message="卸载成功，已校验应用已从当前用户移除")
        return UninstallResult(
            success=True,
            command=command,
            output=output,
            verified=False,
            message=f"命令返回 Success，但校验发现应用仍存在于当前用户。{verify_output[-300:]}".strip(),
        )

    # ------------------------------------------------------------------ 冻结 / 解冻
    def freeze(self, package: str, frozen: bool) -> FreezeResult:
        """通过当前 Root 命令冻结（pm disable-user --user 0）或解冻（pm enable --user 0）应用。

        命令成功后再次读取 PackageManager 的禁用/启用包列表进行校验；
        只有命令成功且校验通过才返回 ok=True。
        """
        package = (package or "").strip()
        if not PACKAGE_RE.match(package):
            raise AdbError(f"包名不合法：{package!r}")
        if not self.root_available or not self.root_tokens:
            raise RootError("Root 权限不可用，无法冻结或解冻应用")
        if frozen and package in FREEZE_PROTECTED_PACKAGES:
            raise AdbError("该应用属于系统核心组件，已禁止冻结，以免设备无法正常使用")

        action = "冻结" if frozen else "解冻"
        command = AppInfo(package=package).freeze_command(frozen)
        try:
            res = self.run_as_root(command, timeout=60)
        except RootError as exc:
            return FreezeResult(
                package=package,
                frozen=frozen,
                success=False,
                command=command,
                output=str(exc),
                verified=False,
                message=str(exc),
            )
        output = res.output
        state_re = re.compile(r"new state:\s*(disabled[\w-]*|enabled)\b", re.IGNORECASE)
        state_match = state_re.search(res.stdout)
        expected_state = "disabled" if frozen else "enabled"
        new_state = state_match.group(1).lower() if state_match is not None else ""
        state_ok = new_state.startswith("disabled") if frozen else new_state == "enabled"
        command_ok = res.exit_code == 0 and state_match is not None and state_ok
        if not command_ok:
            message = output or f"pm 未返回预期的 {expected_state} 状态（exit={res.exit_code}）"
            return FreezeResult(
                package=package,
                frozen=frozen,
                success=False,
                command=command,
                output=message,
                verified=False,
                message=message,
            )

        # 双保险校验：冻结后包应出现在“已禁用”列表，解冻后应出现在“已启用”列表。
        flag = "-d" if frozen else "-e"
        verify_cmd = f"pm list packages {flag} --user 0 {package}"
        verified = False
        verify_output = ""
        try:
            check = self.run_as_root(verify_cmd, timeout=40)
            verify_output = check.output
            verified = any(line.strip() == f"package:{package}" for line in check.stdout.splitlines())
        except RootError as exc:
            verify_output = str(exc)
            verified = False

        if verified:
            detail = (
                "冻结成功，已校验应用处于 disabled-user 状态"
                if frozen
                else "解冻成功，已校验应用恢复 enabled 状态"
            )
            return FreezeResult(package=package, frozen=frozen, success=True, command=command, output=output, verified=True, message=detail)
        listing = "已禁用" if frozen else "已启用"
        return FreezeResult(
            package=package,
            frozen=frozen,
            success=True,
            command=command,
            output=output,
            verified=False,
            message=f"{action}命令已执行，但校验未在“{listing}”包列表中找到该应用。{verify_output[-300:]}".strip(),
        )
