"""运行日志页：实时彩色日志、筛选搜索、复制全部与下载日志文件。"""
from __future__ import annotations

import html
import time
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import resources
from ..history import LogEntry, LogStore
from . import icons

_LEVEL_TAG_COLORS = {
    "INFO": "#4F46E5",
    "WARN": "#B45309",
    "ERROR": "#DC2626",
    "SUCCESS": "#15803D",
    "DEBUG": "#94A3B8",
}
_LEVEL_MSG_COLORS = {
    "INFO": "#334155",
    "WARN": "#92400E",
    "ERROR": "#B91C1C",
    "SUCCESS": "#166534",
    "DEBUG": "#94A3B8",
}
_LEVEL_CATEGORY = {"INFO": "info", "DEBUG": "info", "WARN": "warn", "ERROR": "error", "SUCCESS": "success"}


class LogsPage(QWidget):
    notify = Signal(str, str)

    def __init__(self, log_store: LogStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageWidget")
        self.store = log_store
        self.filter_mode = "all"
        self.search_text = ""
        self._last_total = -1
        self._build_ui()
        self.store.entry_added.connect(self._on_entry_added)
        self._render()

    # ================================================================== 界面
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 22)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("运行日志")
        title.setObjectName("pageTitle")
        subtitle = QLabel("记录连接、Root 授权、扫描与卸载的完整过程，日志按天保存在 data/logs/")
        subtitle.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        self.copy_btn = QPushButton(" 复制全部")
        self.copy_btn.setObjectName("secondaryButton")
        self.copy_btn.setIcon(icons.get_icon("copy", "#4B586F", 15))
        self.copy_btn.setIconSize(QSize(15, 15))
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.setToolTip("复制全部运行日志到剪贴板")
        self.copy_btn.clicked.connect(self.copy_all)
        header.addWidget(self.copy_btn)

        self.download_btn = QPushButton(" 下载日志")
        self.download_btn.setObjectName("primaryButton")
        self.download_btn.setIcon(icons.get_icon("download", "#FFFFFF", 15))
        self.download_btn.setIconSize(QSize(15, 15))
        self.download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_btn.setToolTip("将全部运行日志保存为 .log 文本文件")
        self.download_btn.clicked.connect(self.download_logs)
        header.addWidget(self.download_btn)
        root.addLayout(header)

        card = QFrame()
        card.setObjectName("Card")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(24, 14, 22, 8)
        top_bar.setSpacing(8)
        section_title = QLabel("日志输出")
        section_title.setObjectName("cardTitle")
        top_bar.addWidget(section_title)
        self.count_label = QLabel("共 0 条")
        self.count_label.setObjectName("mutedLabel")
        top_bar.addWidget(self.count_label)
        top_bar.addStretch(1)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("searchBox")
        self.search_edit.setPlaceholderText("搜索日志关键字…")
        self.search_edit.setFixedWidth(208)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(icons.get_icon("search", "#94A3B8", 15), QLineEdit.ActionPosition.LeadingPosition)
        self.search_edit.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_edit)
        card_layout.addLayout(top_bar)

        filter_bar = QHBoxLayout()
        filter_bar.setContentsMargins(20, 2, 20, 8)
        filter_bar.setSpacing(4)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        for mode, text in (("all", "全部"), ("info", "信息"), ("warn", "警告"), ("error", "错误"), ("success", "成功")):
            btn = QPushButton(text)
            btn.setObjectName("filterChip")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, m=mode: self.set_filter(m))
            self.filter_group.addButton(btn)
            self.filter_buttons[mode] = btn
            filter_bar.addWidget(btn)
        self.filter_buttons["all"].setChecked(True)
        filter_bar.addStretch(1)
        self.follow_btn = QPushButton("跟随最新")
        self.follow_btn.setObjectName("filterChip")
        self.follow_btn.setCheckable(True)
        self.follow_btn.setChecked(True)
        self.follow_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.follow_btn.setToolTip("开启后，新日志出现时自动滚动到底部")
        self.follow_btn.toggled.connect(self._on_follow_toggled)
        filter_bar.addWidget(self.follow_btn)
        card_layout.addLayout(filter_bar)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #F1F3F9; border: none;")
        card_layout.addWidget(divider)

        self.log_view = QTextBrowser()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setOpenLinks(False)
        self.log_view.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.log_view.setWordWrapMode(self._wrap_mode())
        self.log_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.log_view.setStyleSheet("QTextBrowser#logView { background: #FFFFFF; border: none; padding: 8px 12px; font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; }")
        card_layout.addWidget(self.log_view, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(24, 8, 22, 12)
        self.footer_hint = QLabel("日志实时写入 data/logs/，最多保留最近 4000 条")
        self.footer_hint.setObjectName("mutedLabel")
        footer.addWidget(self.footer_hint, 1)
        note = QLabel("按天保存 · 支持复制与下载")
        note.setStyleSheet("font-size: 11px; color: #A5AFC1;")
        footer.addWidget(note)
        card_layout.addLayout(footer)
        root.addWidget(card, 1)

    @staticmethod
    def _wrap_mode():
        from PySide6.QtGui import QTextOption

        return QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere

    # ================================================================== 日志渲染
    def _snapshot(self) -> list[LogEntry]:
        return self.store.snapshot()

    def _matches(self, entry: LogEntry) -> bool:
        if self.filter_mode != "all":
            if _LEVEL_CATEGORY.get(entry.level, "info") != self.filter_mode:
                return False
        q = self.search_text.strip().casefold()
        if q and q not in entry.message.casefold() and q not in entry.level.casefold():
            return False
        return True

    @staticmethod
    def _entry_html(entry: LogEntry) -> str:
        tag_color = _LEVEL_TAG_COLORS.get(entry.level, "#64748B")
        msg_color = _LEVEL_MSG_COLORS.get(entry.level, "#334155")
        tag = html.escape(entry.level.ljust(7)).replace(" ", "&nbsp;")
        message = html.escape(entry.message).replace("\r\n", "\n").replace("\n", "<br>")
        background = " background-color:#FEF2F2;" if entry.level == "ERROR" else (" background-color:#FFFBEB;" if entry.level == "WARN" else "")
        return (
            f"<div style='margin:0; padding:2px 3px; {background} font-family:Consolas,monospace; font-size:12px; line-height:150%;'>"
            f"<span style='color:#94A3B8;'>[{html.escape(entry.time_text)}]</span>&nbsp; "
            f"<span style='color:{tag_color}; font-weight:700;'>{tag}</span>&nbsp; "
            f"<span style='color:{msg_color};'>{message}</span></div>"
        )

    def _render(self) -> None:
        entries = self._snapshot()
        matched = [e for e in entries if self._matches(e)]
        if matched:
            body = "".join(self._entry_html(e) for e in matched)
        elif entries:
            body = "<div style='color:#94A3B8; font-family:Microsoft YaHei UI; font-size:13px; padding:8px 4px;'>当前筛选条件下没有匹配的日志，试试更换筛选或搜索关键字。</div>"
        else:
            body = "<div style='color:#94A3B8; font-family:Microsoft YaHei UI; font-size:13px; padding:8px 4px;'>暂无日志，连接设备后会自动记录运行过程。</div>"
        scrollbar = self.log_view.verticalScrollBar()
        previous = scrollbar.value()
        self.log_view.setHtml(body)
        self._last_total = len(entries)
        if self.follow_btn.isChecked():
            scrollbar.setValue(scrollbar.maximum())
        else:
            scrollbar.setValue(min(previous, scrollbar.maximum()))
        self._update_counts(entries, len(matched))

    def _on_entry_added(self, entry: LogEntry) -> None:
        entries = self._snapshot()
        # 常规情况增量追加；筛选/搜索变化后走完整重建
        if self.filter_mode == "all" and not self.search_text and self._last_total == len(entries) - 1:
            cursor = self.log_view.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertHtml(self._entry_html(entry))
            cursor.insertBlock()
            self._last_total = len(entries)
            if self.follow_btn.isChecked():
                scrollbar = self.log_view.verticalScrollBar()
                scrollbar.setValue(scrollbar.maximum())
            self._update_counts(entries, len(entries))
        else:
            self._render()

    def _update_counts(self, entries: list[LogEntry] | None = None, shown: int | None = None) -> None:
        entries = entries if entries is not None else self._snapshot()
        counts = {"all": len(entries), "info": 0, "warn": 0, "error": 0, "success": 0}
        for e in entries:
            counts[_LEVEL_CATEGORY.get(e.level, "info")] += 1
        labels = {"all": "全部", "info": "信息", "warn": "警告", "error": "错误", "success": "成功"}
        for mode, btn in self.filter_buttons.items():
            btn.setText(f"{labels[mode]} {counts[mode]}" if entries else labels[mode])
        self.count_label.setText(f"共 {len(entries)} 条")
        if shown is None:
            shown = len([e for e in entries if self._matches(e)])
        if entries:
            self.footer_hint.setText(f"当前显示 {shown} / {len(entries)} 条 · 实时写入 data/logs/ · 最多保留最近 4000 条")
        else:
            self.footer_hint.setText("暂无日志 · 运行过程会实时记录在这里，并写入 data/logs/")
        self.copy_btn.setEnabled(bool(entries))
        self.download_btn.setEnabled(bool(entries))

    # ================================================================== 交互
    def _on_search_changed(self, text: str) -> None:
        self.search_text = text or ""
        self._render()

    def _on_follow_toggled(self, checked: bool) -> None:
        if checked:
            scrollbar = self.log_view.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def set_filter(self, mode: str) -> None:
        if mode not in self.filter_buttons:
            return
        self.filter_mode = mode
        btn = self.filter_buttons.get(mode)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        self._render()

    def copy_all(self) -> None:
        text = self.store.plain_text()
        if not text:
            self.notify.emit("暂无可复制的日志", "warning")
            return
        QApplication.clipboard().setText(text)
        count = len(self._snapshot())
        self.notify.emit(f"已复制 {count} 条运行日志到剪贴板", "success")

    def download_logs(self) -> None:
        entries = self._snapshot()
        if not entries:
            self.notify.emit("暂无可下载的日志", "warning")
            return
        default_name = f"运行日志_{time.strftime('%Y%m%d_%H%M%S')}.log"
        default_path = str(resources.default_export_dir() / default_name)
        path, _ = QFileDialog.getSaveFileName(self, "下载日志", default_path, "日志文件 (*.log *.txt);;所有文件 (*.*)")
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".log")
        try:
            self.store.export(target)
        except OSError as exc:
            self.notify.emit(f"下载日志失败：{exc}", "error")
            return
        self.notify.emit(f"已下载 {len(entries)} 条日志到 {target.name}", "success")
