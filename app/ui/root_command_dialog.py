"""Root 命令选择弹窗：首次启动引导与主界面修改共用。"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..root_settings import (
    MAX_COMMAND_LENGTH,
    MODE_CUSTOM,
    MODE_LABELS,
    MODE_SU,
    MODE_SUU,
    RootCommandError,
    RootSettings,
    normalize_root_command,
)
from . import icons
from .confirm_dialog import _BaseDialog


class RootOptionCard(QFrame):
    """可整卡点击的单选卡片。"""

    def __init__(self, radio: QRadioButton, description: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.radio = radio
        self.setObjectName("RootOptionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 9, 13, 9)
        layout.setSpacing(4)
        self.radio.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.radio.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.radio.setStyleSheet("QRadioButton { font-size: 13px; font-weight: 700; color: #1F2A44; background: transparent; border: none; spacing: 6px; }")
        layout.addWidget(self.radio, 0, Qt.AlignmentFlag.AlignTop)
        desc = QLabel(description)
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 11px; color: #7C879D; background: transparent; border: none;")
        layout.addWidget(desc, 1)
        self.set_selected(False)

    def set_selected(self, selected: bool) -> None:
        bg = "#EEF2FF" if selected else "#FFFFFF"
        border = "#6366F1" if selected else "#E7EBF3"
        width = "1.5px" if selected else "1px"
        self.setStyleSheet(
            f"QFrame#RootOptionCard {{ background: {bg}; border: {width} solid {border}; border-radius: 12px; }} "
            "QFrame#RootOptionCard QLabel { border: none; background: transparent; }"
        )

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        if getattr(event, "button", lambda: None)() == Qt.MouseButton.LeftButton:
            self.radio.setChecked(True)
            event.accept()
            return
        super().mousePressEvent(event)


class RootCommandDialog(_BaseDialog):
    """选择 su / suu / 其他命令，并校验保存。"""

    def __init__(
        self,
        parent: QWidget | None = None,
        current: RootSettings | None = None,
        first_run: bool = False,
    ) -> None:
        super().__init__(parent, width=530)
        self.first_run = first_run
        self.current = current
        self.result_settings: RootSettings | None = None
        self.setWindowTitle("选择 Root 命令" if first_run else "修改 Root 命令")
        self.setStyleSheet(self.styleSheet() + "QDialog { background: transparent; }")

        # ---------- 标题区
        head = QHBoxLayout()
        head.setSpacing(12)
        icon_badge = QLabel()
        icon_badge.setFixedSize(44, 44)
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_badge.setPixmap(icons.get_pixmap("zap", "#4338CA", 22))
        icon_badge.setStyleSheet("background: #EEF2FF; border-radius: 13px; border: none;")
        head.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("选择 Root 提权命令" if first_run else "修改 Root 提权命令")
        title.setStyleSheet("font-size: 19px; font-weight: 700; color: #141C30; background: transparent;")
        if first_run:
            subtitle_text = "首次启动：请选择这台手机实际可用的 Root 命令"
        elif current is not None:
            subtitle_text = f"当前使用 {current.describe()} · 保存后将重新扫描设备"
        else:
            subtitle_text = "请选择手机实际可用的 Root 命令，保存后将重新扫描设备"
        subtitle = QLabel(subtitle_text)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("font-size: 12px; color: #7C879D; background: transparent;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        head.addLayout(title_col, 1)
        self.body.addLayout(head)

        # ---------- 说明
        tip = QFrame()
        tip.setStyleSheet("QFrame { background: #F8FAFD; border: 1px solid #EDF0F6; border-radius: 11px; } QLabel { border: none; background: transparent; }")
        tip_layout = QHBoxLayout(tip)
        tip_layout.setContentsMargins(11, 8, 11, 8)
        tip_layout.setSpacing(8)
        tip_icon = QLabel()
        tip_icon.setPixmap(icons.get_pixmap("info", "#64748B", 15))
        tip_icon.setFixedSize(16, 16)
        tip_layout.addWidget(tip_icon, 0, Qt.AlignmentFlag.AlignTop)
        tip_label = QLabel("程序会自动在所选命令后追加 -c 执行 Root 脚本。不确定时先选 su；都没有授权成功时再按手机实际工具选择或填写自定义命令。")
        tip_label.setWordWrap(True)
        tip_label.setStyleSheet("font-size: 11.5px; color: #5E6C84;")
        tip_layout.addWidget(tip_label, 1)
        self.body.addWidget(tip)

        # ---------- 选项
        self._mode = MODE_SU
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.radio_su = QRadioButton("su")
        self.radio_suu = QRadioButton("suu")
        self.radio_custom = QRadioButton(MODE_LABELS[MODE_CUSTOM])
        self.radios: dict[str, QRadioButton] = {
            MODE_SU: self.radio_su,
            MODE_SUU: self.radio_suu,
            MODE_CUSTOM: self.radio_custom,
        }
        self.cards: dict[str, RootOptionCard] = {
            MODE_SU: RootOptionCard(self.radio_su, "通用 Root 工具：Magisk、KernelSU、APatch 等通常都提供 su"),
            MODE_SUU: RootOptionCard(self.radio_suu, "Suu Root 管理器提供的专用提权命令"),
            MODE_CUSTOM: RootOptionCard(self.radio_custom, "例如 magisk su、/sbin/su，或设备上其它兼容 -c 的 Root 命令"),
        }
        for radio in self.radios.values():
            self.mode_group.addButton(radio)

        default_mode = current.mode if current is not None else MODE_SU
        self.radios[default_mode].setChecked(True)
        for mode, card in self.cards.items():
            self.body.addWidget(card)

        # ---------- 自定义命令
        self.custom_box = QFrame()
        self.custom_box.setStyleSheet("QFrame { background: transparent; border: none; } QLabel { background: transparent; border: none; }")
        custom_layout = QVBoxLayout(self.custom_box)
        custom_layout.setContentsMargins(2, 0, 2, 0)
        custom_layout.setSpacing(5)
        custom_caption = QLabel("自定义 Root 命令（可执行文件及可选参数，不需要填写 -c）")
        custom_caption.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #42506A;")
        custom_layout.addWidget(custom_caption)
        self.custom_edit = QLineEdit()
        self.custom_edit.setObjectName("rootCommandEdit")
        self.custom_edit.setPlaceholderText("例如：magisk su 或 /sbin/su")
        self.custom_edit.setMaxLength(MAX_COMMAND_LENGTH)
        self.custom_edit.setClearButtonEnabled(True)
        self.custom_edit.setFixedHeight(38)
        self.custom_edit.setStyleSheet(
            "QLineEdit { background: #FFFFFF; border: 1px solid #DCE2EE; border-radius: 10px; padding: 0 11px; "
            "font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; color: #1F2A44; } "
            "QLineEdit:focus { border: 1.5px solid #6366F1; padding: 0 10.5px; } "
            "QLineEdit[invalid='true'] { border: 1.5px solid #E5484D; }"
        )
        if current is not None and current.mode == MODE_CUSTOM:
            self.custom_edit.setText(current.command)
        self.custom_edit.textChanged.connect(self._on_custom_changed)
        self.custom_edit.returnPressed.connect(self._on_confirm)
        custom_layout.addWidget(self.custom_edit)
        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("font-size: 11px; color: #C53030;")
        self.error_label.hide()
        custom_layout.addWidget(self.error_label)
        self.body.addWidget(self.custom_box)

        # ---------- 预览
        preview_box = QFrame()
        preview_box.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #E7EBF3; border-radius: 11px; } QLabel { border: none; background: transparent; }")
        preview_layout = QVBoxLayout(preview_box)
        preview_layout.setContentsMargins(12, 8, 12, 9)
        preview_layout.setSpacing(3)
        preview_caption = QLabel("执行方式预览（本机只通过 adb 把命令交给手机端）")
        preview_caption.setStyleSheet("font-size: 11px; color: #8A95AA;")
        preview_layout.addWidget(preview_caption)
        self.preview_label = QLabel("")
        self.preview_label.setWordWrap(True)
        self.preview_label.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; color: #334155;"
        )
        preview_layout.addWidget(self.preview_label)
        self.body.addWidget(preview_box)

        # ---------- 底部按钮
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.setSpacing(8)
        hint = QLabel("设置仅保存在本机 data/settings.json，可随时在应用管理页修改" if first_run else "修改后将重新连接手机并校验 Root 权限")
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 11px; color: #9AA5B8; background: transparent;")
        footer.addWidget(hint, 1)
        self.cancel_btn = QPushButton("退出" if first_run else "取消")
        self.cancel_btn.setObjectName("secondaryButton")
        self.cancel_btn.setMinimumWidth(76)
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setAutoDefault(False)
        self.cancel_btn.setDefault(False)
        self.cancel_btn.clicked.connect(self.reject)
        footer.addWidget(self.cancel_btn)
        self.confirm_btn = QPushButton(" 保存并开始扫描" if first_run else " 保存并重新扫描")
        self.confirm_btn.setObjectName("primaryButton")
        self.confirm_btn.setIcon(icons.get_icon("check", "#FFFFFF", 15))
        self.confirm_btn.setIconSize(QSize(15, 15))
        self.confirm_btn.setMinimumWidth(154)
        self.confirm_btn.setFixedHeight(40)
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.setAutoDefault(False)
        self.confirm_btn.setDefault(False)
        self.confirm_btn.clicked.connect(self._on_confirm)
        footer.addWidget(self.confirm_btn)
        self.body.addLayout(footer)

        # 所有控件就绪后再监听切换，避免 setChecked(True) 在构建阶段触发 _apply_mode。
        for radio in self.radios.values():
            radio.toggled.connect(self._on_radio_toggled)
        self._apply_mode(default_mode)

    # ================================================================== 状态更新
    def _on_radio_toggled(self, checked: bool) -> None:
        if not checked:
            return
        mode = next((m for m, r in self.radios.items() if r is self.sender()), "")
        if mode:
            self._apply_mode(mode)

    def _apply_mode(self, mode: str) -> None:
        self._mode = mode
        for m, radio in self.radios.items():
            self.cards[m].set_selected(m == mode)
        show_custom = mode == MODE_CUSTOM
        self.custom_box.setVisible(show_custom)
        self._clear_error()
        self._update_preview()
        QTimer.singleShot(0, self.adjustSize)
        if show_custom:
            QTimer.singleShot(0, self.custom_edit.setFocus)

    def _on_custom_changed(self, _text: str) -> None:
        self._clear_error()
        self._update_preview()

    def _set_invalid(self, invalid: bool) -> None:
        self.custom_edit.setProperty("invalid", "true" if invalid else "false")
        self.custom_edit.style().unpolish(self.custom_edit)
        self.custom_edit.style().polish(self.custom_edit)

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self._set_invalid(True)
        QTimer.singleShot(0, self.adjustSize)

    def _clear_error(self) -> None:
        if self.error_label.isVisible() or self.error_label.text():
            self.error_label.setText("")
            self.error_label.hide()
        self._set_invalid(False)

    def _update_preview(self) -> None:
        if self._mode == MODE_CUSTOM:
            try:
                command = normalize_root_command(self.custom_edit.text())
            except RootCommandError:
                self.preview_label.setText("— 请先输入有效的 Root 命令")
                return
        else:
            command = MODE_LABELS[self._mode]
        self.preview_label.setText(f"{command} -c '<Root 脚本>'")

    def _on_confirm(self) -> None:
        if self._mode == MODE_CUSTOM:
            try:
                command = normalize_root_command(self.custom_edit.text())
            except RootCommandError as exc:
                self._show_error(str(exc))
                self.custom_edit.setFocus()
                return
            self.custom_edit.setText(command)
        try:
            self.result_settings = RootSettings(mode=self._mode, command=self.custom_edit.text())
        except RootCommandError as exc:
            self._show_error(str(exc))
            return
        self.accept()
