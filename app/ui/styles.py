"""全局配色与 Qt 样式表。"""
from __future__ import annotations

PRIMARY = "#4F46E5"
PRIMARY_DARK = "#4338CA"
PRIMARY_SOFT = "#EEF2FF"
TEXT = "#1B2438"
TEXT_STRONG = "#141C30"
MUTED = "#7C879D"
SUBTLE = "#9AA5B8"
BORDER = "#E7EBF3"
BG = "#F4F6FB"
DANGER = "#E5484D"
DANGER_DARK = "#C93A40"
DANGER_SOFT = "#FFF2F2"
SUCCESS = "#16A34A"
SUCCESS_SOFT = "#ECFDF3"
WARNING = "#D97706"
WARNING_SOFT = "#FFF7E8"

FONT_FAMILY = "Microsoft YaHei UI"
MONO_FAMILY = "Cascadia Mono"

APP_QSS = """
* {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    color: #1B2438;
    outline: none;
}
QMainWindow, QWidget#RootWidget, QWidget#PageWidget {
    background: #F4F6FB;
}
QFrame#Sidebar {
    background: #FFFFFF;
    border-right: 1px solid #E9EDF5;
}
QFrame#Card {
    background: #FFFFFF;
    border: 1px solid #E7EBF3;
    border-radius: 16px;
}
QFrame#InfoBox {
    background: #F8FAFD;
    border: 1px solid #EDF0F6;
    border-radius: 12px;
}
QLabel#brandTitle {
    font-size: 16px;
    font-weight: 700;
    color: #18213A;
}
QLabel#brandCaption {
    font-size: 10px;
    font-weight: 600;
    color: #9AA5B8;
    letter-spacing: 1px;
}
QLabel#navSection {
    font-size: 10.5px;
    font-weight: 600;
    color: #A4AEC0;
    padding-left: 12px;
}
QPushButton#navButton {
    min-height: 44px;
    max-height: 44px;
    text-align: left;
    padding: 0 12px;
    border: none;
    border-radius: 11px;
    color: #66738B;
    font-size: 13.5px;
    font-weight: 500;
    background: transparent;
}
QPushButton#navButton:hover {
    background: #F5F7FC;
    color: #2C3752;
}
QPushButton#navButton:checked {
    background: #EEF2FF;
    color: #4338CA;
    font-weight: 700;
}
QLabel#pageTitle {
    font-size: 25px;
    font-weight: 700;
    color: #141C30;
}
QLabel#pageSubtitle {
    font-size: 12.5px;
    color: #7C879D;
}
QLabel#cardTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1B2438;
}
QLabel#mutedLabel {
    font-size: 12px;
    color: #7C879D;
}
QPushButton#primaryButton {
    background: #4F46E5;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 0 18px;
    min-height: 38px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#primaryButton:hover { background: #4338CA; }
QPushButton#primaryButton:pressed { background: #3730A3; }
QPushButton#primaryButton:disabled { background: #C9CDF5; color: #FFFFFF; }
QPushButton#secondaryButton {
    background: #FFFFFF;
    color: #3B465D;
    border: 1px solid #DDE3EF;
    border-radius: 10px;
    padding: 0 14px;
    min-height: 36px;
    font-size: 12.5px;
    font-weight: 500;
}
QPushButton#secondaryButton:hover { background: #F6F8FC; border-color: #C9D2E3; }
QPushButton#secondaryButton:pressed { background: #EEF1F8; }
QPushButton#secondaryButton:disabled { color: #B3BDCE; border-color: #EDF0F6; background: #FAFBFD; }
QPushButton#ghostButton {
    background: transparent;
    color: #5B6B85;
    border: none;
    border-radius: 9px;
    padding: 0 10px;
    min-height: 34px;
    font-size: 12.5px;
}
QPushButton#ghostButton:hover { background: #F1F4FA; color: #334155; }
QPushButton#ghostButton:pressed { background: #E8ECF6; }
QPushButton#ghostButton:disabled { color: #B9C1D0; }
QPushButton#dangerGhostButton {
    background: #FFF7F7;
    color: #E5484D;
    border: 1px solid #FADADD;
    border-radius: 10px;
    padding: 0 14px;
    min-height: 34px;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton#dangerGhostButton:hover { background: #FFECEC; border-color: #F5C2C6; }
QPushButton#dangerGhostButton:pressed { background: #FFE0E2; }
QPushButton#dangerGhostButton:disabled { background: #FBFBFD; border-color: #EDF0F6; color: #B9C1D0; }
QPushButton#freezeGhostButton {
    background: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    border-radius: 10px;
    padding: 0 14px;
    min-height: 34px;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton#freezeGhostButton:hover { background: #DBEAFE; border-color: #93C5FD; }
QPushButton#freezeGhostButton:pressed { background: #BFDBFE; }
QPushButton#freezeGhostButton:disabled { background: #FAFBFD; border-color: #EDF0F6; color: #B9C1D0; }
QPushButton#dangerButton {
    background: #E5484D;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 0 20px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#dangerButton:hover { background: #D63C42; }
QPushButton#dangerButton:pressed { background: #BF3238; }
QPushButton#dangerButton:disabled { background: #F2B8BA; color: #FFFFFF; }
QPushButton#dangerButtonSystem {
    background: #D97706;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 0 20px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#dangerButtonSystem:hover { background: #C26A05; }
QPushButton#dangerButtonSystem:pressed { background: #A85B04; }
QPushButton#dangerButtonSystem:disabled { background: #F0C88E; color: #FFFFFF; }
QPushButton#freezeConfirmButton {
    background: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 0 20px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#freezeConfirmButton:hover { background: #1D4ED8; }
QPushButton#freezeConfirmButton:pressed { background: #1E40AF; }
QPushButton#freezeConfirmButton:disabled { background: #BFDBFE; color: #FFFFFF; }
QPushButton#unfreezeConfirmButton {
    background: #059669;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 0 20px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#unfreezeConfirmButton:hover { background: #047857; }
QPushButton#unfreezeConfirmButton:pressed { background: #065F46; }
QPushButton#unfreezeConfirmButton:disabled { background: #A7F3D0; color: #FFFFFF; }
QPushButton#heroUninstall {
    background: #FFFFFF;
    color: #D93E44;
    border: none;
    border-radius: 11px;
    padding: 0 18px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#heroUninstall:hover { background: #FFF3F3; }
QPushButton#heroUninstall:pressed { background: #FFE4E5; }
QPushButton#heroUninstall:disabled { background: #E9ECF8; color: #A3ABC8; }
QPushButton#heroFreeze {
    background: rgba(255, 255, 255, 0.16);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.34);
    border-radius: 11px;
    padding: 0 14px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#heroFreeze:hover { background: rgba(255, 255, 255, 0.28); }
QPushButton#heroFreeze:pressed { background: rgba(255, 255, 255, 0.12); }
QPushButton#heroFreeze:disabled { background: rgba(255, 255, 255, 0.08); color: rgba(255, 255, 255, 0.5); border-color: rgba(255, 255, 255, 0.16); }
QPushButton#heroRefresh {
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 11px;
    min-width: 40px;
    max-width: 40px;
    min-height: 40px;
    max-height: 40px;
    padding: 0;
}
QPushButton#heroRefresh:hover { background: rgba(255, 255, 255, 0.28); }
QPushButton#heroRefresh:pressed { background: rgba(255, 255, 255, 0.12); }
QPushButton#heroRefresh:disabled { background: rgba(255, 255, 255, 0.08); }
QPushButton#filterChip {
    background: transparent;
    color: #66738B;
    border: none;
    border-radius: 16px;
    padding: 0 14px;
    min-height: 32px;
    max-height: 32px;
    font-size: 12.5px;
    font-weight: 500;
}
QPushButton#filterChip:hover { background: #F3F5FA; color: #35415B; }
QPushButton#filterChip:checked { background: #EEF2FF; color: #4338CA; font-weight: 700; }
QPushButton#filterChip:checked:hover { background: #E4E9FF; }
QLineEdit#searchBox {
    background: #F5F7FB;
    border: 1px solid #E8ECF4;
    border-radius: 10px;
    padding: 0 10px 0 6px;
    min-height: 36px;
    max-height: 36px;
    font-size: 12.5px;
    color: #2B3650;
    selection-background-color: #C7D2FE;
    selection-color: #1E1B4B;
}
QLineEdit#searchBox:focus { border: 1px solid #A5B4FC; background: #FFFFFF; }
QLineEdit#searchBox:disabled { color: #A8B2C4; }
QComboBox#sortCombo {
    background: #F5F7FB;
    border: 1px solid #E8ECF4;
    border-radius: 10px;
    padding: 0 10px;
    min-height: 34px;
    max-height: 34px;
    font-size: 12px;
    color: #4B586F;
}
QComboBox#sortCombo:hover { border-color: #C9D2E3; }
QComboBox#sortCombo::drop-down { border: none; width: 20px; }
QComboBox#sortCombo QAbstractItemView {
    background: #FFFFFF;
    border: 1px solid #E2E8F2;
    border-radius: 8px;
    padding: 6px;
    outline: 0;
    selection-background-color: #EEF2FF;
    selection-color: #4338CA;
}
QProgressBar#busyBar {
    background: #EEF1F8;
    border: none;
    border-radius: 2px;
    min-height: 4px;
    max-height: 4px;
}
QProgressBar#busyBar::chunk { background: #5B61F0; border-radius: 2px; }
QTableView#appTable, QTableView#historyTable {
    background: transparent;
    border: none;
    outline: 0;
    selection-background-color: transparent;
    font-size: 12.5px;
}
QTextBrowser#logView {
    background: #FFFFFF;
    border: none;
    color: #334155;
    font-family: "Cascadia Mono", "Consolas", "Microsoft YaHei UI", monospace;
    font-size: 12px;
    padding: 12px 14px;
    selection-background-color: #DCE4FF;
    selection-color: #1E1B4B;
}
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 2px 4px 0; }
QScrollBar::handle:vertical { background: #CDD5E3; border-radius: 3px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: #A9B5CA; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0 4px 2px 4px; }
QScrollBar::handle:horizontal { background: #CDD5E3; border-radius: 3px; min-width: 36px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: none; background: none; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QToolTip {
    background: #1E293B;
    color: #FFFFFF;
    border: none;
    padding: 6px 8px;
    font-size: 12px;
}
QMenu { background: #FFFFFF; border: 1px solid #E2E8F2; padding: 6px; }
"""
