# 第三方组件与许可声明

本项目源码以 [MIT License](LICENSE) 发布。运行时依赖、随附二进制与各自许可如下；它们不受本项目 MIT 许可覆盖。

| 组件 | 用途 | 许可 | 获取方式 |
| --- | --- | --- | --- |
| PySide6 / Qt 6（QtCore、QtGui、QtWidgets、QtSvg） | 桌面图形界面 | LGPL-3.0（PySide6 与 Qt 开源版） | https://pypi.org/project/PySide6/ 、https://www.qt.io/ |
| Shiboken6 | PySide6 绑定运行时 | LGPL-3.0 / GPL-3.0 / 商业许可（以 PySide6 轮子声明为准） | https://pypi.org/project/shiboken6/ |
| Android SDK Platform-Tools（adb 35.0.2） | 与 Android 设备通信 | Apache-2.0（Android Open Source Project） | https://developer.android.com/tools/releases/platform-tools |
| PyInstaller（仅构建独立可执行文件时使用） | 打包引导程序 | GPL-2.0-or-later，含引导程序例外条款 | https://pyinstaller.org/ |

说明：

- `licenses/LGPL-3.0.txt`、`licenses/GPL-3.0.txt`、`licenses/Apache-2.0.txt` 为对应许可全文。
- 独立可执行文件中的 Qt / PySide6 动态库保持独立文件形态，可按 LGPL-3.0 要求替换；本项目未修改 PySide6 或 Qt 源码。
- `tools/platform-tools/` 仅包含 Android Debug Bridge 运行所需的 `adb.exe`、`AdbWinApi.dll`、`AdbWinUsbApi.dll`，来源为 Android SDK Platform-Tools 35.0.2。 Android 是其各自所有者的商标。
- `android_helper/helper.dex` 由本仓库 `android_helper/AppMetaDump.java` 编译，仅读取应用元数据与图标，不包含第三方代码。
