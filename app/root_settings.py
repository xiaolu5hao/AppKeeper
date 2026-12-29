"""Root 提权命令的校验与本地持久化。

用户可以在 su、suu 或自定义命令（例如 ``magisk su``）之间选择。
程序只接受“可执行文件 + 可选参数”，实际执行时统一追加 ``-c`` 并交给设备端 shell；
所有参数都会经过 shlex 拆分与安全引用，不把用户输入直接拼进本机命令行。
"""
from __future__ import annotations

import json
import os
import shlex
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import resources

MODE_SU = "su"
MODE_SUU = "suu"
MODE_CUSTOM = "custom"

MODE_LABELS: dict[str, str] = {
    MODE_SU: "su",
    MODE_SUU: "suu",
    MODE_CUSTOM: "其他 / 自定义",
}

PRESET_COMMANDS: dict[str, str] = {
    MODE_SU: "su",
    MODE_SUU: "suu",
}

MAX_COMMAND_LENGTH = 128
_FORBIDDEN_SHELL_CHARS = set(";&|<>`$\\")


class RootCommandError(ValueError):
    """用户输入的 Root 命令格式不正确。"""


class SettingsError(RuntimeError):
    """设置文件写入失败。"""


def normalize_root_command(text: str) -> str:
    """校验并规范化自定义 Root 命令，返回 shlex 规范化后的字符串。

    支持带参数的命令（如 ``magisk su``）以及带引号的路径；拒绝空命令、控制字符、
    未闭合引号、``-c``（程序会自动追加）和 Shell 控制符号。
    """
    if not isinstance(text, str):
        raise RootCommandError("Root 命令必须是文本")
    raw = text.strip()
    if not raw:
        raise RootCommandError("请输入 Root 命令，例如 su、magisk su 或完整路径")
    if len(raw) > MAX_COMMAND_LENGTH:
        raise RootCommandError(f"Root 命令过长（最多 {MAX_COMMAND_LENGTH} 个字符）")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise RootCommandError("Root 命令不能包含换行或控制字符")
    try:
        tokens = shlex.split(raw, posix=True)
    except ValueError as exc:
        raise RootCommandError(f"Root 命令格式不正确（请检查引号）：{exc}") from exc
    if not tokens:
        raise RootCommandError("请输入 Root 命令，例如 su、magisk su 或完整路径")
    if tokens[0].startswith("-"):
        raise RootCommandError("Root 命令必须以可执行文件名或路径开头")
    for token in tokens:
        if not token:
            raise RootCommandError("Root 命令包含空参数，请检查引号")
        if token in ("-c", "--command"):
            raise RootCommandError("无需填写 -c，程序会自动追加 -c 来执行 Root 脚本")
        if any(ch in _FORBIDDEN_SHELL_CHARS for ch in token):
            raise RootCommandError("Root 命令只支持可执行文件和普通参数，不支持 ; | & < > ` $ \\ 等 Shell 符号")
    normalized = shlex.join(tokens)
    if len(normalized) > MAX_COMMAND_LENGTH:
        raise RootCommandError(f"Root 命令过长（最多 {MAX_COMMAND_LENGTH} 个字符）")
    return normalized


@dataclass(frozen=True)
class RootSettings:
    """当前选择的 Root 命令。"""

    mode: str = MODE_SU
    command: str = "su"

    def __post_init__(self) -> None:
        if self.mode not in MODE_LABELS:
            raise RootCommandError(f"不支持的 Root 命令模式：{self.mode!r}")
        if self.mode in PRESET_COMMANDS:
            command = PRESET_COMMANDS[self.mode]
        else:
            command = normalize_root_command(self.command)
        object.__setattr__(self, "command", command)

    @property
    def label(self) -> str:
        return MODE_LABELS[self.mode]

    @property
    def is_preset(self) -> bool:
        return self.mode in PRESET_COMMANDS

    def to_dict(self) -> dict[str, str]:
        return {"mode": self.mode, "command": self.command}

    @classmethod
    def from_dict(cls, data: Any) -> "RootSettings":
        if not isinstance(data, dict):
            raise RootCommandError("Root 配置必须是对象")
        mode = data.get("mode")
        command = data.get("command", "")
        if not isinstance(mode, str) or not isinstance(command, str):
            raise RootCommandError("Root 配置字段类型不正确")
        return cls(mode=mode, command=command)

    def describe(self) -> str:
        return f"{self.command}（{self.label}）" if self.mode == MODE_CUSTOM else self.label


class RootSettingsStore:
    """将用户选择原子写入本地 ``data/settings.json``，不包含任何设备隐私数据。"""

    SCHEMA = 1

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else resources.SETTINGS_FILE
        self.last_error = ""

    def load(self) -> RootSettings | None:
        """读取设置；文件不存在时返回 None（首次启动），损坏时记录 last_error 并返回 None。"""
        self.last_error = ""
        if not self.path.exists():
            return None
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.last_error = f"读取设置失败：{exc}"
            return None
        try:
            if not isinstance(raw, dict):
                raise RootCommandError("设置文件根节点必须是对象")
            if raw.get("schema", self.SCHEMA) != self.SCHEMA:
                raise RootCommandError(f"不支持的设置版本：{raw.get('schema')!r}")
            return RootSettings.from_dict(raw.get("root"))
        except RootCommandError as exc:
            self.last_error = f"设置文件内容无效：{exc}"
            return None

    def save(self, settings: RootSettings) -> None:
        payload = {"schema": self.SCHEMA, "root": settings.to_dict()}
        tmp_name = ""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=str(self.path.parent))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, self.path)
            tmp_name = ""
        except OSError as exc:
            raise SettingsError(f"保存设置失败：{exc}") from exc
        finally:
            if tmp_name:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
