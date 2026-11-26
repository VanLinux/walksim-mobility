"""Temas neutros de WalkSim Mobility."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication


def theme_colors(mode: str) -> dict[str, str]:
    if mode == "dark":
        return dict(
            ink="#EEEEEE",
            muted="#B9BCC1",
            canvas="#202124",
            surface="#292B2F",
            line="#555960",
            dark="#EEEEEE",
            alternate="#34373C",
        )
    return dict(
        ink="#202124",
        muted="#5F6368",
        canvas="#F5F5F5",
        surface="#FFFFFF",
        line="#DADCE0",
        dark="#30343B",
        alternate="#F1F3F4",
    )


_LIGHT_STYLESHEET = """
QMainWindow, QDialog {
    background: #F5F5F5;
    color: #202124;
}
QWidget {
    color: #202124;
    font-family: "Latin Modern Roman", "DejaVu Serif", serif;
    font-size: 10pt;
}
QMenuBar {
    background: #FFFFFF;
    color: #202124;
    border-bottom: 1px solid #DADCE0;
}
QMenuBar::item {
    background: transparent;
    padding: 6px 10px;
}
QMenuBar::item:selected, QMenu::item:selected {
    background: #3F444B;
    color: #FFFFFF;
}
QMenu {
    background: #FFFFFF;
    border: 1px solid #C7C9CC;
    padding: 5px;
}
QMenu::item {
    padding: 7px 28px 7px 24px;
}
QTabWidget::pane {
    border: 0;
    background: #F5F5F5;
}
QTabBar::tab {
    background: transparent;
    color: #5F6368;
    border: 0;
    border-bottom: 3px solid transparent;
    padding: 8px 12px;
    font-weight: 600;
}
QTabBar::tab:selected {
    color: #202124;
    border-bottom-color: #3F444B;
}
QTabBar::tab:hover:!selected {
    color: #202124;
    background: #E8EAED;
}
QGroupBox {
    background: #FFFFFF;
    color: #30343B;
    border: 1px solid #DADCE0;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 13px;
    padding: 0 6px;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {
    background: #FFFFFF;
    color: #202124;
    border: 1px solid #BFC2C5;
    border-radius: 5px;
    padding: 6px;
    selection-background-color: #4B5057;
    selection-color: #FFFFFF;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid #5F6368;
    padding: 5px;
}
QPushButton {
    background: #FFFFFF;
    color: #202124;
    border: 1px solid #BFC2C5;
    border-radius: 6px;
    padding: 7px 13px;
    font-weight: 600;
}
QPushButton:hover {
    background: #ECEDEF;
    border-color: #7A7F85;
}
QPushButton:pressed {
    background: #DADCE0;
}
QPushButton#primaryButton {
    background: #30343B;
    color: #FFFFFF;
    border-color: #30343B;
}
QPushButton#primaryButton:hover {
    background: #17191C;
}
QTableWidget {
    background: #FFFFFF;
    alternate-background-color: #F7F7F7;
    border: 1px solid #DADCE0;
    border-radius: 7px;
    gridline-color: #E8EAED;
    selection-background-color: #5F6368;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background: #ECEDEF;
    color: #30343B;
    border: 0;
    border-right: 1px solid #DADCE0;
    border-bottom: 1px solid #C7C9CC;
    padding: 8px 6px;
    font-weight: 600;
}
QTextBrowser {
    background: #FFFFFF;
    color: #202124;
    border: 1px solid #DADCE0;
    border-radius: 7px;
}
QStatusBar {
    background: #FFFFFF;
    color: #5F6368;
    border-top: 1px solid #DADCE0;
}
QLabel#pageTitle {
    color: #202124;
    font-size: 19pt;
    font-weight: 700;
}
QLabel#pageSubtitle {
    color: #5F6368;
    font-size: 10pt;
}
QLabel#sectionTitle {
    color: #30343B;
    font-size: 13pt;
    font-weight: 700;
}
QLabel#infoBanner {
    background: #ECEDEF;
    color: #30343B;
    border-left: 4px solid #5F6368;
    border-radius: 4px;
    padding: 10px;
}
QFrame#metricCard {
    background: #FFFFFF;
    border: 1px solid #DADCE0;
    border-radius: 8px;
}
QLabel#metricLabel {
    color: #5F6368;
    font-size: 9pt;
    font-weight: 600;
}
QLabel#metricValue {
    color: #202124;
    font-size: 20pt;
    font-weight: 700;
}
"""


def install_font(app: QApplication) -> None:
    """La misma familia distribuida con MacroNet, también disponible sin TeX instalado."""
    if app.property("walksim_font_installed"):
        return
    folder = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    for path in sorted(folder.glob("*.otf")):
        QFontDatabase.addApplicationFont(str(path))
    family = (
        "Latin Modern Roman" if "Latin Modern Roman" in QFontDatabase.families() else "DejaVu Serif"
    )
    app.setFont(QFont(family, 10))
    app.setProperty("walksim_font_installed", True)


def apply_theme(app: QApplication, mode: str) -> None:
    install_font(app)
    colors = theme_colors(mode)
    palette = QPalette()
    for role, value in (
        (QPalette.ColorRole.Window, "canvas"),
        (QPalette.ColorRole.WindowText, "ink"),
        (QPalette.ColorRole.Base, "surface"),
        (QPalette.ColorRole.AlternateBase, "alternate"),
        (QPalette.ColorRole.Text, "ink"),
        (QPalette.ColorRole.Button, "alternate"),
        (QPalette.ColorRole.ButtonText, "ink"),
        (QPalette.ColorRole.ToolTipBase, "surface"),
        (QPalette.ColorRole.ToolTipText, "ink"),
        (QPalette.ColorRole.PlaceholderText, "muted"),
        (QPalette.ColorRole.Mid, "line"),
        (QPalette.ColorRole.Link, "ink"),
    ):
        palette.setColor(role, QColor(colors[value]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#5F6368"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    for role in (
        QPalette.ColorRole.Text,
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["muted"]))
    app.setPalette(palette)
    stylesheet = _LIGHT_STYLESHEET
    if mode == "dark":
        replacements = {
            "#F5F5F5": colors["canvas"],
            "#202124": colors["ink"],
            "#FFFFFF": colors["surface"],
            "#DADCE0": colors["line"],
            "#C7C9CC": colors["line"],
            "#5F6368": colors["muted"],
            "#30343B": colors["dark"],
            "#E8EAED": colors["alternate"],
            "#BFC2C5": colors["line"],
            "#ECEDEF": colors["alternate"],
            "#F7F7F7": colors["alternate"],
        }
        stylesheet = re.sub(
            r"#[0-9A-Fa-f]{6}", lambda match: replacements.get(match[0], match[0]), stylesheet
        )
    stylesheet += f"""
        QScrollArea, QScrollArea > QWidget > QWidget {{ background: {colors["canvas"]}; }}
        QPushButton#primaryButton {{ background: #30343B; color: white; }}
        QPushButton#primaryButton:hover {{ background: #4B5057; }}
        QMenu::item:selected {{ background: #4B5057; color: white; }}
        QTableWidget {{ selection-background-color: #5F6368; selection-color: white; }}
        QToolTip {{ background: {colors["surface"]}; color: {colors["ink"]};
            border: 1px solid {colors["line"]}; }}
    """
    stylesheet += f"""
        QLabel#workTitle {{ color: {colors["ink"]}; font-size: 22pt;
            font-family: "Latin Modern Roman", "DejaVu Serif", serif; font-weight: 700; }}
        QLabel#eyebrow {{ color: {colors["muted"]}; font-size: 9pt;
            font-weight: 600; letter-spacing: 1px; }}
        QComboBox {{ background: {colors["surface"]}; color: {colors["ink"]};
            border: 1px solid {colors["line"]}; border-radius: 5px;
            padding: 6px 24px 6px 8px; min-height: 21px; }}
        QComboBox QAbstractItemView {{ background: {colors["surface"]};
            color: {colors["ink"]}; selection-background-color: #555960;
            selection-color: white; }}
        QToolButton {{ color: {colors["ink"]}; padding: 7px 4px; }}
        QPushButton:disabled {{ color: {colors["muted"]}; border-color: {colors["line"]}; }}
        QSplitter::handle {{ background: {colors["canvas"]}; width: 6px; height: 6px; }}
    """
    accent = "#9CC8EC" if mode == "dark" else "#194B75"
    simulation = "#23394D" if mode == "dark" else "#E7F1FA"
    hover = "#304B63" if mode == "dark" else "#D5E8F8"
    stylesheet += f"""
        QTabWidget#workspaceTabs QTabBar::tab {{ padding: 6px 10px; }}
        QPushButton#simulationButton, QToolButton#simulationButton {{
            background: {simulation}; color: {accent}; border: 1px solid {accent};
            border-radius: 6px; padding: 7px 10px; font-weight: bold;
        }}
        QPushButton#simulationButton:hover, QToolButton#simulationButton:hover {{
            background: {hover};
        }}
        QPushButton#simulationButton:disabled, QToolButton#simulationButton:disabled {{
            background: {colors["alternate"]}; color: {colors["muted"]};
            border-color: {colors["line"]};
        }}
        QGroupBox#simulationOptions {{ border-color: {accent}; }}
        QGroupBox#simulationOptions::title {{ color: {accent}; }}
    """
    app.setStyleSheet(stylesheet)
