# 应用管家 AppKeeper

一个基于 **PySide6** 的 Windows 桌面图形程序（无命令行界面）：通过 `adb` 与手机上的 Root 提权命令管理已连接的 Android 应用。启动后自动展示应用列表与当前前台应用，支持**卸载、冻结 / 解冻、运行日志、卸载记录**。

当前版本：**v1.2.0**（开源脱敏版，新增 Root 提权命令首次选择与随时修改）

> 本项目面向已获授权的个人设备和 Root 环境。卸载、冻结系统应用可能导致设备功能异常，请先阅读弹窗说明并确认正在操作的应用。

## 功能

- **应用列表与详情**：自动连接设备并读取应用图标、名称、包名、版本、UID、类型、APK 大小与路径、安装时间、目标 SDK 等信息；区分「用户应用」与「系统应用」。
- **当前前台应用**：顶部卡片实时展示前台应用的图标、名称、包名、类型与版本；支持刷新、冻结 / 解冻与卸载。读取不到时给出解锁手机并切到目标应用的提示。
- **Root 提权命令可选、可修改**：
  - 首次启动弹出「选择 Root 提权命令」对话框，可选 `su`、`suu` 或「其他 / 自定义」。
  - 主界面右上角始终显示当前 Root 命令（例如 `suu Root · 修改`），点击可随时修改；保存后立即用新命令重新连接手机、校验 Root 并重新扫描。
  - 自定义命令支持可执行文件加普通参数，例如 `magisk su`、`/sbin/suu`、`/data/adb/magisk/su --auto-daemon`。程序统一追加 `-c` 执行脚本，禁止输入 `-c`、Shell 控制符号、控制字符，最长 128 字符。
  - 选择保存在本机 `data/settings.json`（原子写入）；保存失败、取消修改、选择未变都不会改动旧配置或触发重扫。
- **卸载应用**：
  - 用户应用：`pm uninstall <包名>`（完整卸载）；系统应用：`pm uninstall --user 0 <包名>`（仅从当前用户移除，不删除系统分区 APK）。
  - 列表、详情面板和前台应用卡片均可发起；每次都会弹出二次确认，展示应用信息、影响说明、执行命令与数据警告。
  - 执行后重新读取 PackageManager 校验是否已移除；成功或失败都写入卸载记录与运行日志。
- **冻结 / 解冻应用**：
  - 冻结：通过所选 Root 命令执行 `pm disable-user --user 0 <包名>`。桌面图标隐藏、无法启动或后台运行，**数据保留**，可随时解冻；解冻：`pm enable --user 0 <包名>`，恢复可启动状态且数据不丢失。
  - 列表筛选栏「冻结所选 / 解冻所选」、详情面板底部按钮、前台应用卡片按钮均可操作；冻结 / 解冻同样有二次确认弹窗与按钮，命令预览使用当前 Root 命令。
  - 支持「已冻结」筛选；状态来自设备 PackageManager（`disabled` / `disabled-user` / `disabled-until-used` / `ApplicationInfo.enabled=false`）。
  - 系统核心组件保护：`android`、`com.android.systemui`、`com.android.settings`、`com.android.phone`、系统安装器 / 权限控制器、默认桌面、Magisk 等禁止冻结，弹窗会说明原因并禁用确认按钮；Google 服务框架等给出额外风险提示。
  - 冻结 / 解冻只写入运行日志，**不写入卸载记录**；结果会再次读取启用状态校验。
- **运行日志**：记录启动、Root 命令选择 / 切换、扫描、Root 探测、卸载、冻结、解冻全过程；支持查看、复制全部日志、下载导出日志文件，并按天保存到 `data/logs/`。
- **卸载记录**：记录每次卸载尝试的时间、应用、包名、版本、类型、执行命令、结果、设备信息、前台来源等；支持查看、复制、导出。冻结 / 解冻不会出现在这里。
- **界面适配**：默认 1400×900，最小 1220×800；窄窗口下筛选与操作按钮自动换行；中文与命令路径过长时省略显示并提供完整提示。

## 快速开始

### 方式一：直接运行独立可执行文件（推荐，无需 Python）

从 [GitHub Releases](https://github.com/xiaolu5hao/AppKeeper/releases/latest) 下载 `AppKeeper.exe`（或在本地按「构建独立可执行文件」生成后）双击运行。首次启动会弹出 Root 提权命令选择框：

1. 先用 USB 连接手机，开启开发者选项中的 **USB 调试**，并在手机上允许本机调试授权。
2. 确认手机已 Root，且 `su`、`suu` 或自定义命令已授权本机请求（首次使用时请在手机上同意 Root 弹窗）。
3. 选择手机实际可用的 Root 命令：通用 Magisk / KernelSU / APatch 通常选 `su`；如果手机使用 Suu 管理器或只有 `suu` 可用，选 `suu`；也可以在「其他 / 自定义」中填写完整路径或带参数命令。
4. 点击「保存并开始扫描」，程序自动连接、校验 Root 并展示应用列表与前台应用。之后要切换命令，点击主界面右上角的 Root 命令按钮即可。

独立版自带 `adb` 与设备端元数据辅助程序，不需要安装 adb 或配置 PATH。运行数据（设置、日志、记录、临时文件）保存在 exe 同目录。

### 方式二：从源码运行

要求 Windows 10/11 64 位、Python 3.10+（开发与测试使用 Python 3.12）。

```powershell
cd 成品
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.pyw
```

也可以直接双击 `main.pyw`（由 `pythonw` 启动则没有控制台窗口），或运行 `scripts\run_source.bat`。

## 使用说明

### Root 提权命令

- 程序只接受「可执行文件 + 普通参数」，并在执行时自动追加 `-c`；不会把用户输入直接拼进本机命令行。Root 脚本经 base64 传给所选工具在设备端解码执行，并解析脚本退出码。
- 预设 `su` / `suu` 会先在设备上查找实际可执行路径；自定义命令会通过 `command -v` 解析，解析不到也会原样尝试。
- 切换后若新命令不可用（例如设备只有 `suu` 却选了 `su`），界面会明确显示「Root 不可用 / 未授权或未找到」，顶部 Root 命令按钮仍可点击，直接改回可用命令即可恢复，无需重启程序。
- 设置文件损坏或版本不兼容时，程序记录原因并重新进入选择流程；保存失败会弹窗提示并保留旧设置。
- 若手机使用需要审批弹窗的 Root 管理器，请在首次扫描或切换命令时解锁手机并留意授权提示。

### 卸载、冻结与恢复建议

- **卸载用户应用不可在应用内撤销**，需要重新安装 APK；二次确认弹窗会显示具体命令。
- 系统应用卸载仅影响当前用户（用户 0），不是删除 `/system` 分区文件；不同厂商 ROM 行为可能不同。
- 冻结只是停用，不会删除数据；随时可在「已冻结」筛选或详情面板解冻。冻结当前前台应用后程序会自动刷新前台识别（系统通常回到桌面）。
- 不要批量冻结 / 卸载系统组件；请仅操作自己明确知道用途的应用。

## 数据与隐私

程序运行时在自身目录下创建：

```text
data/
├─ settings.json       Root 命令选择（仅 mode 与 command 两个字段，不含设备信息）
├─ history.json        卸载记录
└─ logs/               按天日志（app-YYYYMMDD.log），同时是界面日志的数据源
temp_work/             运行期临时文件（设备端元数据 JSON、图标临时文件等）
```

- 开源仓库仅包含源码、通用 helper 源码 / dex、adb 与文档；**不包含**任何个人设备序列号、账号、截图、运行日志、卸载记录或本地设置。
- 程序不主动联网上传数据；adb 只与本机连接的设备通信。日志与记录中会包含设备型号、序列号、应用列表等运行信息，对外分享日志或记录前请自行检查并脱敏。
- 可在界面中复制日志 / 记录或导出到文件；日志页与卸载记录页都提供复制与下载按钮。

## 项目结构

```text
成品/
├─ AppKeeper.exe                 独立可执行文件（由 scripts/build_exe.ps1 或 GitHub Actions 生成，不纳入源码 Git 跟踪）
├─ main.pyw                      图形入口（pythonw 无控制台）
├─ requirements.txt              PySide6 依赖
├─ LICENSE                       MIT
├─ THIRD_PARTY_NOTICES.md        第三方组件与许可
├─ licenses/                     LGPL-3.0 / GPL-3.0 / Apache-2.0 全文
├─ assets/                       AppKeeper 图标（PNG 与多尺寸 ICO）
├─ app/
│  ├─ main.py                    应用启动与样式初始化
│  ├─ resources.py               版本、路径与持久化位置（兼容 PyInstaller frozen）
│  ├─ root_settings.py           Root 命令校验 / 默认值 / 原子持久化
│  ├─ adb_manager.py             adb 封装、Root 命令发现与提权、卸载 / 冻结后端
│  ├─ workers.py                 后台扫描 / 元数据 / 卸载 / 冻结线程
│  ├─ models.py                  数据模型、保护名单、状态属性
│  ├─ history.py                 卸载记录
│  └─ ui/                        主窗口、应用页、确认弹窗、Root 命令对话框、日志页、记录页、图标与样式
├─ android_helper/
│  ├─ AppMetaDump.java           设备端 PackageManager 元数据 / 图标导出源码
│  └─ helper.dex                 编译产物
├─ tools/platform-tools/         随附 adb 35.0.2 与 DLL
├─ scripts/                      源码启动、Windows 打包与图标生成脚本
└─ tests/                        自动化测试（无需真机）
```

## 测试

无需手机的自动化测试：

```powershell
cd 成品
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

测试覆盖：

- `tests/test_root_settings.py`：命令规范化与安全校验、预设 / 自定义配置、设置文件原子保存与读回、损坏 / 版本不符 / 写入失败处理、AdbClient 自定义命令解析。
- `tests/test_open_root_ui.py`：离屏 Qt 界面测试——首次选择弹窗（`su` / `suu` / 自定义、整卡点击、错误提示、按钮文案）、修改弹窗回填、主窗口首次选择 / 取消退出 / 修改 / 不变更不重扫 / 保存失败 / 切换后自动重扫（真实 `start_scan` 配合模拟 adb 与 worker）。

真机验证（需要按实际设备修改测试目标，不随源码仓库分发）：

- 在 Android 9 / SDK 28 / arm64 的已 Root 测试设备上，`suu` 与自定义绝对路径 `/sbin/suu` 均能获得 `uid=0` 并完成扫描；`su` 不可用时界面正确显示未授权 / 未找到，且保持可切换状态，改回 `suu` 后恢复。
- 真实应用解冻 / 冻结流程：对普通用户应用执行冻结 → 校验 `disabled-user` → 解冻 → 校验 `enabled`，数据保留；设备恢复到操作前状态。
- 受保护的核心组件（如 `com.android.systemui`）冻结请求在执行前被拒绝。

## 构建独立可执行文件（Windows）

```powershell
cd 成品
.\.venv\Scripts\python.exe -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

构建脚本优先使用当前目录的 `.venv`（或工作区上一级的 `.venv`），使用 PyInstaller 单文件、无控制台模式（`--windowed`），把 `android_helper/helper.dex` 与 `tools/platform-tools/` 一并打包；中间产物位于 `build\`，最终输出到 `build\dist\AppKeeper.exe`，并同时复制为程序根目录的 `AppKeeper.exe` 便于直接分发。首次启动单文件程序需要解压运行时，可能比源码启动慢几秒；运行数据始终写在 exe 所在目录。

仓库也提供 `.github/workflows/release-windows.yml`：在 GitHub Actions 页面手动触发（或在发布新版时调用 GitHub API）即可在 Windows 云端重新运行测试、构建 `AppKeeper.exe`，并作为 Release 附件发布，无需在本地上传几十 MB 的二进制文件。

如需重新生成图标：先 `pip install pillow`，再运行 `.\.venv\Scripts\python.exe scripts\make_icon.py`（应用运行本身不依赖 Pillow）。

## 许可

本项目以 [MIT License](LICENSE) 开源。使用的第三方组件及许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 `licenses/`。
