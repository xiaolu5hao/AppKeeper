"""卸载记录页：成功卸载应用的持久化历史，支持搜索、筛选、复制与导出 CSV。"""
from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from .. import resources
from ..history import HistoryStore
from ..models import AppInfo, HistoryRecord
from . import icons
from .common import ElidedLabel, EmptyState, get_app_pixmap

ROLE_RECORD = int(Qt.ItemDataRole.UserRole) + 1


def record_pixmap(record: HistoryRecord, size: int = 38, radius: float = 9):
    icon_bytes = None
    if record.icon_b64:
        try:
            icon_bytes = base64.b64decode(record.icon_b64)
        except Exception:
            icon_bytes = None
    app = AppInfo(
        package=record.package,
        label=record.label or record.package,
        version_name=record.version_name,
        is_system=record.is_system,
        icon_png=icon_bytes,
        metadata_loaded=True,
    )
    return get_app_pixmap(app, size, radius, "#F2F4FB")


class HistoryTableModel(QAbstractTableModel):
    HEADERS = ("应用", "类型", "卸载方式", "卸载时间", "状态")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._records: list[HistoryRecord] = []

    def set_records(self, records: list[HistoryRecord]) -> None:
        self.beginResetModel()
        self._records = list(records)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._records)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else 5

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._records)):
            return None
        record = self._records[index.row()]
        if role == ROLE_RECORD or role == Qt.ItemDataRole.UserRole:
            return record
        if role == Qt.ItemDataRole.DisplayRole:
            return (record.display_name, record.type_label, record.record_method, record.time_text, record.status_label)[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole:
            if index.column() == 0:
                return f"{record.display_name}\n{record.package}\n版本：{record.version_name or '未知'}"
            if index.column() == 2:
                return record.command
            if index.column() == 3:
                return f"{record.time_text}\n设备：{record.device_model or record.serial or '未知'}"
            if index.column() == 4:
                return record.message
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{record.display_name}，{record.package}，{record.type_label}，{record.status_label}，{record.time_text}"
        return None


class HistoryTableDelegate(QStyledItemDelegate):
    ROW_HEIGHT = 66

    def sizeHint(self, option: Any, index: QModelIndex) -> QSize:  # noqa: N802
        return QSize(option.rect.width() if option.rect.isValid() else 0, self.ROW_HEIGHT)

    @staticmethod
    def _font(pixel_size: int, weight: QFont.Weight) -> QFont:
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(pixel_size)
        font.setWeight(weight)
        return font

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:  # noqa: N802
        record: HistoryRecord | None = index.data(ROLE_RECORD)
        if record is None:
            return
        p = painter
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        rect = option.rect
        if option.state & QStyle.StateFlag.State_MouseOver:
            p.fillRect(rect, QColor("#FAFBFE"))
        p.setPen(QPen(QColor("#F0F2F8"), 1))
        p.drawLine(rect.left() + 18, rect.bottom(), rect.right() - 18, rect.bottom())
        col = index.column()
        cy = rect.center().y() + 0.5
        if col == 0:
            icon_size = 38.0
            icon_x = rect.left() + 25.0
            icon_y = cy - icon_size / 2
            pm = record_pixmap(record, int(icon_size), 9)
            p.drawPixmap(QRectF(icon_x, icon_y, icon_size, icon_size), pm, QRectF(0, 0, pm.width(), pm.height()))
            tx = icon_x + icon_size + 12.0
            avail = max(40.0, rect.right() - 14.0 - tx)
            fm = QFontMetrics(self._font(13, QFont.Weight.DemiBold))
            name = fm.elidedText(record.display_name, Qt.TextElideMode.ElideRight, int(avail))
            p.setFont(self._font(13, QFont.Weight.DemiBold))
            p.setPen(QColor("#1F2A44"))
            p.drawText(QRectF(tx, cy - 20, avail, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)
            sub = fm.elidedText(record.package, Qt.TextElideMode.ElideRight, int(avail))
            p.setFont(self._font(11, QFont.Weight.Normal))
            p.setPen(QColor("#7C879D"))
            p.drawText(QRectF(tx, cy + 2, avail, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), sub)
        elif col == 1:
            self._paint_type_pill(p, QRectF(rect.left() + 24, cy - 12, 72, 24), record)
        elif col == 2:
            p.setFont(self._font(12, QFont.Weight.DemiBold))
            p.setPen(QColor("#42506A"))
            p.drawText(QRectF(rect.left() + 12, cy - 17, rect.width() - 16, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), record.record_method or "—")
            p.setFont(self._font(11, QFont.Weight.Normal))
            p.setPen(QColor("#94A3B8"))
            root_text = f"{record.root_tool} Root 提权" if record.root_tool else "Root 提权"
            fm = QFontMetrics(self._font(11, QFont.Weight.Normal))
            root_text = fm.elidedText(root_text, Qt.TextElideMode.ElideMiddle, max(24, rect.width() - 26))
            p.drawText(QRectF(rect.left() + 12, cy + 2, rect.width() - 16, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), root_text)
        elif col == 3:
            text = record.time_text or "—"
            fm = QFontMetrics(self._font(12, QFont.Weight.Normal))
            text = fm.elidedText(text, Qt.TextElideMode.ElideRight, max(20, rect.width() - 20))
            p.setFont(self._font(12, QFont.Weight.Normal))
            p.setPen(QColor("#55627A"))
            p.drawText(QRectF(rect.left() + 12, rect.top(), rect.width() - 18, rect.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        elif col == 4:
            self._paint_status_pill(p, QRectF(rect.left() + 14, cy - 12, 78, 24), record)
        p.restore()

    @staticmethod
    def _paint_type_pill(p: QPainter, pill: QRectF, record: HistoryRecord) -> None:
        if record.is_system:
            bg, fg, dot, text = QColor("#FFF4E6"), QColor("#B45309"), QColor("#F59E0B"), "系统应用"
        else:
            bg, fg, dot, text = QColor("#EEF2FF"), QColor("#4338CA"), QColor("#4F46E5"), "用户应用"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        p.setBrush(dot)
        p.drawEllipse(QPointF(pill.left() + 13, pill.center().y()), 3.0, 3.0)
        p.setFont(HistoryTableDelegate._font(11, QFont.Weight.DemiBold))
        p.setPen(fg)
        p.drawText(QRectF(pill.left() + 21, pill.top(), pill.width() - 24, pill.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)

    @staticmethod
    def _paint_status_pill(p: QPainter, pill: QRectF, record: HistoryRecord) -> None:
        if record.success and record.verified:
            bg, fg, dot, text = QColor("#ECFDF3"), QColor("#15803D"), QColor("#22C55E"), "已卸载"
        else:
            bg, fg, dot, text = QColor("#FFF1F2"), QColor("#D93E44"), QColor("#F87171"), "失败"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        p.setBrush(dot)
        p.drawEllipse(QPointF(pill.left() + 13, pill.center().y()), 3.0, 3.0)
        p.setFont(HistoryTableDelegate._font(11, QFont.Weight.DemiBold))
        p.setPen(fg)
        p.drawText(QRectF(pill.left() + 21, pill.top(), pill.width() - 22, pill.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class HistoryPage(QWidget):
    notify = Signal(str, str)

    def __init__(self, history_store: HistoryStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageWidget")
        self.store = history_store
        self._all_uninstalled: list[HistoryRecord] = []
        self._visible: list[HistoryRecord] = []
        self.filter_mode = "all"
        self.search_text = ""
        self.sort_mode = "newest"
        self._build_ui()
        self.store.record_added.connect(self._on_record_added)
        self.refresh()

    # ================================================================== 界面
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 22)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("卸载记录")
        title.setObjectName("pageTitle")
        subtitle = QLabel("每一次成功卸载都会被持久化记录，包含应用类型、方式、时间与校验状态")
        subtitle.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        self.copy_all_btn = QPushButton(" 复制全部")
        self.copy_all_btn.setObjectName("secondaryButton")
        self.copy_all_btn.setIcon(icons.get_icon("copy", "#4B586F", 15))
        self.copy_all_btn.setIconSize(QSize(15, 15))
        self.copy_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_all_btn.setToolTip("复制全部卸载记录为文本")
        self.copy_all_btn.clicked.connect(self.copy_all)
        header.addWidget(self.copy_all_btn)

        self.export_btn = QPushButton(" 导出 CSV")
        self.export_btn.setObjectName("primaryButton")
        self.export_btn.setIcon(icons.get_icon("download", "#FFFFFF", 15))
        self.export_btn.setIconSize(QSize(15, 15))
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setToolTip("将全部卸载记录导出为 CSV 文件")
        self.export_btn.clicked.connect(self.export_csv)
        header.addWidget(self.export_btn)
        root.addLayout(header)

        card = QFrame()
        card.setObjectName("Card")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(24, 16, 22, 8)
        top_bar.setSpacing(8)
        section_title = QLabel("已卸载应用")
        section_title.setObjectName("cardTitle")
        top_bar.addWidget(section_title)
        self.count_label = QLabel("共 0 条")
        self.count_label.setObjectName("mutedLabel")
        top_bar.addWidget(self.count_label)
        top_bar.addStretch(1)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("searchBox")
        self.search_edit.setPlaceholderText("搜索应用名称或包名…")
        self.search_edit.setFixedWidth(208)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(icons.get_icon("search", "#94A3B8", 15), QLineEdit.ActionPosition.LeadingPosition)
        self.search_edit.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_edit)

        self.sort_combo = QComboBox()
        self.sort_combo.setObjectName("sortCombo")
        self.sort_combo.setFixedWidth(112)
        self.sort_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sort_combo.addItem("最新优先", "newest")
        self.sort_combo.addItem("最早优先", "oldest")
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        top_bar.addWidget(self.sort_combo)
        card_layout.addLayout(top_bar)

        filter_bar = QHBoxLayout()
        filter_bar.setContentsMargins(20, 2, 20, 8)
        filter_bar.setSpacing(4)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        for mode, text in (("all", "全部"), ("user", "用户应用"), ("system", "系统应用")):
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
        verified_hint = QLabel("仅显示卸载命令成功且通过校验的记录")
        verified_hint.setStyleSheet("font-size: 11px; color: #A5AFC1;")
        filter_bar.addWidget(verified_hint)
        card_layout.addLayout(filter_bar)

        table_header = QFrame()
        table_header.setFixedHeight(32)
        table_header.setStyleSheet("QFrame { background: #FAFBFD; border-top: 1px solid #F1F3F9; border-bottom: 1px solid #F1F3F9; border-left: none; border-right: none; } QLabel { border: none; background: transparent; color: #8D99AE; font-size: 11px; font-weight: 600; }")
        th = QHBoxLayout(table_header)
        th.setContentsMargins(0, 0, 34, 0)
        th.setSpacing(0)
        h0 = QLabel("应用")
        h0.setStyleSheet("padding-left: 76px;")
        th.addWidget(h0, 1)
        h1 = QLabel("类型")
        h1.setFixedWidth(112)
        h1.setStyleSheet("padding-left: 24px;")
        th.addWidget(h1)
        h2 = QLabel("卸载方式")
        h2.setFixedWidth(136)
        h2.setStyleSheet("padding-left: 12px;")
        th.addWidget(h2)
        h3 = QLabel("卸载时间")
        h3.setFixedWidth(164)
        h3.setStyleSheet("padding-left: 12px;")
        th.addWidget(h3)
        h4 = QLabel("状态")
        h4.setFixedWidth(102)
        h4.setStyleSheet("padding-left: 14px;")
        th.addWidget(h4)
        card_layout.addWidget(table_header)

        self.stack = QStackedWidget()
        self.model = HistoryTableModel(self)
        self.table = QTableView()
        self.table.setObjectName("historyTable")
        self.table.setFrameShape(QFrame.Shape.NoFrame)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setMouseTracking(True)
        self.table.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.table.setModel(self.model)
        self.table.setItemDelegate(HistoryTableDelegate(self.table))
        vh = self.table.verticalHeader()
        vh.hide()
        vh.setDefaultSectionSize(HistoryTableDelegate.ROW_HEIGHT)
        vh.setMinimumSectionSize(HistoryTableDelegate.ROW_HEIGHT)
        vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        hh = self.table.horizontalHeader()
        hh.hide()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col, width in ((1, 112), (2, 136), (3, 164), (4, 102)):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(col, width)
        self.stack.addWidget(self.table)
        self.empty_state = EmptyState("history", "还没有卸载记录", "成功卸载的应用会出现在这里\n记录应用类型、卸载方式、时间与校验状态")
        self.stack.addWidget(self.empty_state)
        card_layout.addWidget(self.stack, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(24, 8, 22, 12)
        self.footer_hint = QLabel("暂无卸载记录")
        self.footer_hint.setObjectName("mutedLabel")
        footer.addWidget(self.footer_hint, 1)
        note = QLabel("记录持久化保存于 data/history.json")
        note.setStyleSheet("font-size: 11px; color: #A5AFC1;")
        footer.addWidget(note)
        card_layout.addLayout(footer)
        root.addWidget(card, 1)

    # ================================================================== 数据
    def _on_record_added(self, record: HistoryRecord) -> None:
        if not (record.success and record.verified):
            return
        self.refresh()

    def refresh(self) -> None:
        records = [r for r in self.store.all() if r.success and r.verified]
        self._all_uninstalled = records
        self._rebuild()

    def _rebuild(self) -> None:
        records = list(self._all_uninstalled)
        if self.sort_mode == "oldest":
            records.sort(key=lambda r: r.timestamp)
        else:
            records.sort(key=lambda r: r.timestamp, reverse=True)
        if self.filter_mode == "system":
            records = [r for r in records if r.is_system]
        elif self.filter_mode == "user":
            records = [r for r in records if not r.is_system]
        q = self.search_text.strip().casefold()
        if q:
            records = [r for r in records if q in r.display_name.casefold() or q in r.package.casefold() or q in r.version_name.casefold()]
        self._visible = records
        scroll = self.table.verticalScrollBar().value()
        self.model.set_records(records)
        self.table.verticalScrollBar().setValue(scroll)
        if records:
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)
            if self._all_uninstalled:
                self.empty_state.set_text("没有找到匹配的记录", "尝试调整搜索关键字或筛选条件")
            else:
                self.empty_state.set_text("还没有卸载记录", "成功卸载的应用会出现在这里\n记录应用类型、卸载方式、时间与校验状态")
        self._update_counts()

    def _update_counts(self) -> None:
        n_all = len(self._all_uninstalled)
        n_user = sum(1 for r in self._all_uninstalled if not r.is_system)
        n_sys = n_all - n_user
        self.filter_buttons["all"].setText(f"全部 {n_all}" if n_all else "全部")
        self.filter_buttons["user"].setText(f"用户应用 {n_user}" if n_all else "用户应用")
        self.filter_buttons["system"].setText(f"系统应用 {n_sys}" if n_all else "系统应用")
        self.count_label.setText(f"共 {n_all} 条")
        self.copy_all_btn.setEnabled(n_all > 0)
        self.export_btn.setEnabled(n_all > 0)
        if self._visible and len(self._visible) != n_all:
            self.footer_hint.setText(f"当前显示 {len(self._visible)} 条 · 共 {n_all} 条已卸载记录")
        elif n_all:
            self.footer_hint.setText(f"共 {n_all} 条已卸载记录 · 用户应用 {n_user} 个，系统应用 {n_sys} 个")
        else:
            self.footer_hint.setText("暂无卸载记录 · 成功卸载应用后会自动记录在这里")

    # ================================================================== 交互
    def _on_search_changed(self, text: str) -> None:
        self.search_text = text or ""
        self._rebuild()

    def _on_sort_changed(self, index: int) -> None:
        self.sort_mode = "oldest" if index == 1 else "newest"
        self._rebuild()

    def set_filter(self, mode: str) -> None:
        if mode not in ("all", "user", "system"):
            return
        self.filter_mode = mode
        btn = self.filter_buttons.get(mode)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        self._rebuild()

    def _clipboard_text(self) -> str:
        records = sorted(self._all_uninstalled, key=lambda r: r.timestamp, reverse=True)
        if not records:
            return ""
        lines = [f"【卸载记录】共 {len(records)} 条 · 导出时间 {time.strftime('%Y-%m-%d %H:%M:%S')}"]
        for idx, r in enumerate(records, 1):
            lines.append(f"{idx}. {r.display_name}（{r.package}）")
            lines.append(f"   版本：{r.version_name or '未知'} | 类型：{r.type_label} | 方式：{r.record_method}")
            lines.append(f"   时间：{r.time_text} | 状态：{r.status_label}")
            lines.append(f"   命令：{r.command or '—'}")
            if r.message:
                lines.append(f"   详情：{r.message.replace(chr(10), ' | ')}")
            if r.device_model or r.serial:
                lines.append(f"   设备：{r.device_model or r.serial}")
        return "\n".join(lines)

    def copy_all(self) -> None:
        text = self._clipboard_text()
        if not text:
            self.notify.emit("暂无可复制的卸载记录", "warning")
            return
        QApplication.clipboard().setText(text)
        self.notify.emit(f"已复制 {len(self._all_uninstalled)} 条卸载记录到剪贴板", "success")

    def export_csv(self) -> None:
        if not self._all_uninstalled:
            self.notify.emit("暂无可导出的卸载记录", "warning")
            return
        default_name = f"卸载记录_{time.strftime('%Y%m%d_%H%M%S')}.csv"
        default_path = str(resources.default_export_dir() / default_name)
        path, _ = QFileDialog.getSaveFileName(self, "导出卸载记录", default_path, "CSV 文件 (*.csv);;所有文件 (*.*)")
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".csv")
        try:
            self.store.export_csv(target)
        except OSError as exc:
            self.notify.emit(f"导出失败：{exc}", "error")
            return
        self.notify.emit(f"已导出 {len(self._all_uninstalled)} 条记录到 {target.name}", "success")
