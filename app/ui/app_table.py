"""应用列表：高性能自定义 Model / Delegate / View。"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QFrame, QHeaderView, QStyle, QStyledItemDelegate, QTableView, QWidget

from ..models import AppInfo
from .common import get_app_pixmap

ROLE_APP = int(Qt.ItemDataRole.UserRole) + 1


class AppTableModel(QAbstractTableModel):
    HEADERS = ("应用", "类型", "版本", "UID")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._apps: list[AppInfo] = []

    def set_apps(self, apps: list[AppInfo]) -> None:
        self.beginResetModel()
        self._apps = list(apps)
        self.endResetModel()

    def apps(self) -> list[AppInfo]:
        return list(self._apps)

    def app_at(self, row: int) -> AppInfo | None:
        if 0 <= row < len(self._apps):
            return self._apps[row]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._apps)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else 4

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:  # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self.HEADERS):
                return self.HEADERS[section]
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._apps)):
            return None
        app = self._apps[index.row()]
        if role == ROLE_APP or role == Qt.ItemDataRole.UserRole:
            return app
        if role == Qt.ItemDataRole.DisplayRole:
            col = index.column()
            if col == 0:
                return app.display_name
            if col == 1:
                return app.type_label
            if col == 2:
                return app.version_name or "—"
            if col == 3:
                return str(app.uid) if app.uid >= 0 else "—"
        if role == Qt.ItemDataRole.ToolTipRole:
            if index.column() == 0:
                state = "已冻结" if app.is_frozen else "正常"
                return f"{app.display_name}\n{app.package}\n{app.type_label} · {state}"
            if index.column() == 2:
                return app.version_name or "未知版本"
        if role == Qt.ItemDataRole.AccessibleTextRole:
            state = "，已冻结" if app.is_frozen else ""
            return f"{app.display_name}，{app.package}，{app.type_label}{state}，版本 {app.version_name or '未知'}"
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


class AppTableDelegate(QStyledItemDelegate):
    ROW_HEIGHT = 62

    def sizeHint(self, option: Any, index: QModelIndex) -> QSize:  # noqa: N802
        return QSize(option.rect.width() if option.rect.isValid() else 0, self.ROW_HEIGHT)

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:  # noqa: N802
        app: AppInfo | None = index.data(ROLE_APP)
        if app is None:
            return
        p = painter
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        rect = option.rect
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected:
            p.fillRect(rect, QColor("#F1F4FF"))
        elif hovered:
            p.fillRect(rect, QColor("#F8FAFE"))

        # 行分隔线
        p.setPen(QPen(QColor("#F0F2F8"), 1))
        p.drawLine(rect.left() + 18, rect.bottom(), rect.right() - 18, rect.bottom())

        col = index.column()
        cy = rect.center().y() + 0.5
        if col == 0:
            if selected:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#4F46E5"))
                p.drawRoundedRect(QRectF(rect.left() + 10, rect.top() + 16, 3.5, self.ROW_HEIGHT - 32), 1.8, 1.8)
            icon_size = 40.0
            icon_x = rect.left() + 25.0
            icon_y = cy - icon_size / 2
            pm = get_app_pixmap(app, int(icon_size), 10, "#F2F4FB")
            p.drawPixmap(QRectF(icon_x, icon_y, icon_size, icon_size), pm, QRectF(0, 0, pm.width(), pm.height()))
            tx = icon_x + icon_size + 12.0
            pill_rect: QRectF | None = None
            if app.is_frozen:
                pill_w, pill_h = 58.0, 22.0
                pill_x = rect.right() - 12.0 - pill_w
                pill_rect = QRectF(pill_x, cy - pill_h / 2, pill_w, pill_h)
                avail = max(40.0, pill_x - 8.0 - tx)
            else:
                avail = max(40.0, rect.right() - 12.0 - tx)
            fm_name = QFontMetrics(self._font(p, 13, QFont.Weight.DemiBold))
            name = fm_name.elidedText(app.display_name, Qt.TextElideMode.ElideRight, int(avail))
            p.setFont(self._font(p, 13, QFont.Weight.DemiBold))
            p.setPen(QColor("#516078") if app.is_frozen else QColor("#1F2A44"))
            p.drawText(QRectF(tx, cy - 20, avail, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)
            if app.metadata_loaded:
                sub = fm_name.elidedText(app.package, Qt.TextElideMode.ElideRight, int(avail))
                p.setFont(self._font(p, 11, QFont.Weight.Normal))
                p.setPen(QColor("#7C879D"))
            else:
                sub = "正在读取应用信息…"
                p.setFont(self._font(p, 11, QFont.Weight.Normal))
                p.setPen(QColor("#A3AEC2"))
            p.drawText(QRectF(tx, cy + 2, avail, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), sub)
            if pill_rect is not None:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#E0F2FE"))
                p.drawRoundedRect(pill_rect, pill_rect.height() / 2, pill_rect.height() / 2)
                p.setFont(self._font(p, 10, QFont.Weight.DemiBold))
                p.setPen(QColor("#0369A1"))
                p.drawText(pill_rect, int(Qt.AlignmentFlag.AlignCenter), "已冻结")
        elif col == 1:
            self._paint_type_pill(p, QRectF(rect.left() + 24, cy - 12, 72, 24), app)
        elif col == 2:
            text = (app.version_name if app.metadata_loaded else "读取中…") or "—"
            p.setFont(self._font(p, 12, QFont.Weight.Normal))
            p.setPen(QColor("#4B586F") if app.metadata_loaded else QColor("#A3AEC2"))
            fm = QFontMetrics(p.font())
            text = fm.elidedText(text, Qt.TextElideMode.ElideRight, max(10, rect.width() - 28))
            p.drawText(QRectF(rect.left() + 12, rect.top(), rect.width() - 20, rect.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        elif col == 3:
            text = str(app.uid) if (app.metadata_loaded and app.uid >= 0) else "—"
            p.setFont(self._font(p, 12, QFont.Weight.Normal))
            p.setPen(QColor("#64748B"))
            p.drawText(QRectF(rect.left() + 12, rect.top(), rect.width() - 20, rect.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        p.restore()

    @staticmethod
    def _font(painter: QPainter, pixel_size: int, weight: QFont.Weight) -> QFont:
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(pixel_size)
        font.setWeight(weight)
        return font

    @staticmethod
    def _paint_type_pill(p: QPainter, pill: QRectF, app: AppInfo) -> None:
        if not app.metadata_loaded:
            bg, fg, dot, text = QColor("#F1F4F9"), QColor("#7C879D"), QColor("#B5BFD0"), "读取中"
        elif app.is_system:
            bg, fg, dot, text = QColor("#FFF4E6"), QColor("#B45309"), QColor("#F59E0B"), "系统应用"
        else:
            bg, fg, dot, text = QColor("#EEF2FF"), QColor("#4338CA"), QColor("#4F46E5"), "用户应用"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        p.setBrush(dot)
        p.drawEllipse(QPointF(pill.left() + 13, pill.center().y()), 3.0, 3.0)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(fg)
        p.drawText(QRectF(pill.left() + 21, pill.top(), pill.width() - 24, pill.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class AppTableView(QTableView):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("appTable")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setCornerButtonEnabled(False)
        self.setWordWrap(False)
        vh = self.verticalHeader()
        vh.hide()
        vh.setDefaultSectionSize(AppTableDelegate.ROW_HEIGHT)
        vh.setMinimumSectionSize(AppTableDelegate.ROW_HEIGHT)
        vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        hh = self.horizontalHeader()
        hh.hide()
        self._apply_column_layout()
        self.setItemDelegate(AppTableDelegate(self))
        self.setStyleSheet("QTableView::item { border: none; padding: 0; }")

    def _apply_column_layout(self) -> None:
        """setModel() 会把列宽重置为默认值，因此每次设置模型后都要重新布局。"""
        hh = self.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 112), (2, 130), (3, 86)):
            hh.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(column, width)
        hh.setStretchLastSection(False)

    def setModel(self, model: Any) -> None:  # noqa: N802
        super().setModel(model)
        self._apply_column_layout()
