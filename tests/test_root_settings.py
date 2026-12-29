"""Root 提权命令配置、安全校验与持久化单元测试（无需 Qt / 手机）。"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.adb_manager import AdbClient  # noqa: E402
from app.root_settings import (  # noqa: E402
    MAX_COMMAND_LENGTH,
    MODE_CUSTOM,
    MODE_SU,
    MODE_SUU,
    PRESET_COMMANDS,
    RootCommandError,
    RootSettings,
    RootSettingsStore,
    SettingsError,
    normalize_root_command,
)


class NormalizeRootCommandTests(unittest.TestCase):
    def test_accepts_preset_names_and_normalizes_whitespace(self) -> None:
        self.assertEqual(normalize_root_command("su"), "su")
        self.assertEqual(normalize_root_command("  suu  "), "suu")
        self.assertEqual(normalize_root_command("  magisk   su  "), "magisk su")
        self.assertEqual(normalize_root_command("/sbin/suu"), "/sbin/suu")
        self.assertEqual(normalize_root_command("/data/adb/magisk/su --auto-daemon"), "/data/adb/magisk/su --auto-daemon")

    def test_accepts_quoted_path_with_space(self) -> None:
        result = normalize_root_command('"/opt/My Root/suu" --flag value')
        self.assertTrue(result.startswith("'/opt/My Root/suu' "))
        self.assertIn("--flag", result)

    def test_non_string_rejected(self) -> None:
        for value in (None, 123, ["su"]):
            with self.assertRaises(RootCommandError):
                normalize_root_command(value)  # type: ignore[arg-type]

    def test_empty_and_whitespace_rejected(self) -> None:
        for value in ("", "   ", "\t\n"):
            with self.assertRaises(RootCommandError):
                normalize_root_command(value)

    def test_too_long_rejected(self) -> None:
        with self.assertRaises(RootCommandError):
            normalize_root_command("a" * (MAX_COMMAND_LENGTH + 1))
        self.assertEqual(normalize_root_command("a" * MAX_COMMAND_LENGTH), "a" * MAX_COMMAND_LENGTH)

    def test_control_characters_rejected(self) -> None:
        for value in ("su\nid", "su\rid", "su\tid", "su\x00id", "su\x7fid"):
            with self.assertRaises(RootCommandError):
                normalize_root_command(value)

    def test_unclosed_quote_rejected(self) -> None:
        with self.assertRaises(RootCommandError) as ctx:
            normalize_root_command('su "unterminated')
        self.assertIn("引号", str(ctx.exception))

    def test_leading_option_rejected(self) -> None:
        with self.assertRaises(RootCommandError):
            normalize_root_command("-c id")
        with self.assertRaises(RootCommandError):
            normalize_root_command("--help")

    def test_empty_argument_rejected(self) -> None:
        with self.assertRaises(RootCommandError):
            normalize_root_command('su ""')

    def test_embedded_dash_c_rejected(self) -> None:
        for value in ("su -c id", 'su "-c"', "magisk su --command id"):
            with self.assertRaises(RootCommandError) as ctx:
                normalize_root_command(value)
            self.assertIn("自动追加 -c", str(ctx.exception))

    def test_shell_metacharacters_rejected(self) -> None:
        for value in (
            "su; id", "su && id", "su || id", "su | id", "su & id", "su > /tmp/x", "su < /tmp/x",
            "su `id`", "su $(id)", "su $HOME", "su \\; id", "su ';id'", "su\nid",
        ):
            with self.assertRaises(RootCommandError, msg=value):
                normalize_root_command(value)


class RootSettingsTests(unittest.TestCase):
    def test_defaults_are_generic_su(self) -> None:
        settings = RootSettings()
        self.assertEqual(settings.mode, MODE_SU)
        self.assertEqual(settings.command, "su")
        self.assertEqual(PRESET_COMMANDS, {MODE_SU: "su", MODE_SUU: "suu"})

    def test_preset_mode_forces_canonical_command(self) -> None:
        self.assertEqual(RootSettings(mode=MODE_SUU, command="anything").command, "suu")
        self.assertEqual(RootSettings(mode=MODE_SU, command="suu").command, "su")

    def test_custom_mode_normalized(self) -> None:
        settings = RootSettings(mode=MODE_CUSTOM, command="  magisk   su ")
        self.assertEqual(settings.command, "magisk su")
        self.assertEqual(settings.to_dict(), {"mode": "custom", "command": "magisk su"})

    def test_invalid_mode_rejected(self) -> None:
        with self.assertRaises(RootCommandError):
            RootSettings(mode="sudo", command="sudo")

    def test_unknown_extra_fields_ignored_on_load(self) -> None:
        settings = RootSettings.from_dict({"mode": "custom", "command": "/sbin/suu", "extra": True})
        self.assertEqual(settings.command, "/sbin/suu")

    def test_from_dict_invalid_types_rejected(self) -> None:
        for data in (None, [], "su", {"mode": 1, "command": "su"}, {"mode": "su", "command": 1}):
            with self.assertRaises(RootCommandError, msg=repr(data)):
                RootSettings.from_dict(data)

    def test_describe_and_label(self) -> None:
        self.assertEqual(RootSettings(mode=MODE_SUU).describe(), "suu")
        self.assertEqual(RootSettings(mode=MODE_CUSTOM, command="magisk su").describe(), "magisk su（其他 / 自定义）")
        self.assertTrue(RootSettings(mode=MODE_SU).is_preset)
        self.assertFalse(RootSettings(mode=MODE_CUSTOM, command="magisk su").is_preset)


class RootSettingsStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="appkeeper-settings-")
        self.tmp = Path(self._tmp.name)
        self.path = self.tmp / "data" / "settings.json"
        self.store = RootSettingsStore(self.path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_missing_file_returns_none_without_error(self) -> None:
        self.assertIsNone(self.store.load())
        self.assertEqual(self.store.last_error, "")
        self.assertFalse(self.path.exists())

    def test_save_load_roundtrip_suu(self) -> None:
        settings = RootSettings(mode=MODE_SUU, command="suu")
        self.store.save(settings)
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload, {"schema": 1, "root": {"mode": "suu", "command": "suu"}})
        self.assertTrue(self.path.read_text(encoding="utf-8").endswith("\n"))
        self.assertEqual(self.store.load(), settings)
        self.assertEqual(self.store.last_error, "")
        self.assertEqual(list(self.path.parent.glob(".settings-*.tmp")), [])

    def test_save_load_roundtrip_custom(self) -> None:
        settings = RootSettings(mode=MODE_CUSTOM, command="  /sbin/suu  ")
        self.store.save(settings)
        loaded = self.store.load()
        self.assertEqual(loaded, settings)
        self.assertEqual(loaded.to_dict(), {"mode": "custom", "command": "/sbin/suu"})

    def test_overwrite_uses_atomic_replace(self) -> None:
        self.store.save(RootSettings(mode=MODE_SU, command="su"))
        self.store.save(RootSettings(mode=MODE_SUU, command="suu"))
        self.assertEqual(self.store.load(), RootSettings(mode=MODE_SUU, command="suu"))
        self.assertEqual(list(self.path.parent.glob(".settings-*.tmp")), [])

    def test_utf8_bom_accepted(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"schema": 1, "root": {"mode": "suu", "command": "suu"}}), encoding="utf-8-sig")
        self.assertEqual(self.store.load(), RootSettings(mode=MODE_SUU, command="suu"))

    def test_malformed_json_reports_error(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json", encoding="utf-8")
        self.assertIsNone(self.store.load())
        self.assertIn("读取设置失败", self.store.last_error)

    def test_non_object_root_reports_error(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text('["su"]', encoding="utf-8")
        self.assertIsNone(self.store.load())
        self.assertIn("根节点必须是对象", self.store.last_error)

    def test_unsupported_schema_reports_error(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"schema": 99, "root": {"mode": "su", "command": "su"}}), encoding="utf-8")
        self.assertIsNone(self.store.load())
        self.assertIn("不支持的设置版本", self.store.last_error)

    def test_invalid_root_content_reports_error(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            json.dumps({"schema": 1, "root": {"mode": "custom", "command": "su -c id"}}),
            encoding="utf-8",
        )
        self.assertIsNone(self.store.load())
        self.assertIn("设置文件内容无效", self.store.last_error)

    def test_save_failure_raises_settings_error(self) -> None:
        blocker = self.tmp / "blocked"
        blocker.write_text("file, not a directory", encoding="utf-8")
        store = RootSettingsStore(blocker / "settings.json")
        with self.assertRaises(SettingsError):
            store.save(RootSettings(mode=MODE_SU, command="su"))

    def test_load_error_reset_on_success(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{bad", encoding="utf-8")
        self.assertIsNone(self.store.load())
        self.assertTrue(self.store.last_error)
        self.store.save(RootSettings(mode=MODE_SUU, command="suu"))
        self.assertEqual(self.store.load(), RootSettings(mode=MODE_SUU, command="suu"))
        self.assertEqual(self.store.last_error, "")


class AdbRootCommandTests(unittest.TestCase):
    def test_client_rejects_injected_command(self) -> None:
        with self.assertRaises(RootCommandError):
            AdbClient(root_command="su; id")

    def test_client_default_is_su(self) -> None:
        self.assertEqual(AdbClient().root_command, "su")

    def test_absolute_custom_path_used_directly(self) -> None:
        client = AdbClient(root_command="  /sbin/suu  ")
        calls = []

        def fake_run(args, timeout=30, binary=False):  # noqa: ANN001
            calls.append(args)
            return "", "", 0

        client._run = fake_run  # type: ignore[method-assign]
        self.assertEqual(client._root_candidates(), [["/sbin/suu"]])
        self.assertEqual(calls, [])
        self.assertEqual(client.root_display, "/sbin/suu")

    def test_command_with_arguments_resolves_executable_and_keeps_args(self) -> None:
        client = AdbClient(root_command="magisk su")
        calls = []

        def fake_run(args, timeout=30, binary=False):  # noqa: ANN001
            calls.append(args)
            return "/sbin/magisk\n", "", 0

        client._run = fake_run  # type: ignore[method-assign]
        self.assertEqual(client._root_candidates(), [["/sbin/magisk", "su"], ["magisk", "su"]])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "shell")
        self.assertIn("command -v magisk", calls[0][1])

    def test_preset_discovers_paths_from_device(self) -> None:
        client = AdbClient(root_command="suu")

        def fake_run(args, timeout=30, binary=False):  # noqa: ANN001
            return "/sbin/suu\n/system/xbin/suu\n/sbin/suu\n", "", 0

        client._run = fake_run  # type: ignore[method-assign]
        self.assertEqual(client._root_candidates(), [["/sbin/suu"], ["/system/xbin/suu"]])

    def test_preset_falls_back_to_known_paths_when_probe_fails(self) -> None:
        client = AdbClient(root_command="su")

        def fake_run(args, timeout=30, binary=False):  # noqa: ANN001
            return "", "error", 1

        client._run = fake_run  # type: ignore[method-assign]
        candidates = client._root_candidates()
        self.assertEqual(candidates[0], ["/system/bin/su"])
        self.assertIn(["/data/adb/magisk/su"], candidates)


if __name__ == "__main__":
    unittest.main()
