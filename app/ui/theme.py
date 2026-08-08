"""
Dark theme stylesheet (QSS) for Lexicon AI.

Centralized here so every widget gets a consistent, modern, rounded,
non-default-Qt look without duplicating style rules across files.
"""

from __future__ import annotations

COLOR_BG = "#12141c"
COLOR_SURFACE = "#1b1e29"
COLOR_SURFACE_ALT = "#232735"
COLOR_BORDER = "#2e3346"
COLOR_TEXT = "#e6e8f0"
COLOR_TEXT_MUTED = "#8b90a8"
COLOR_ACCENT = "#6c8bff"
COLOR_ACCENT_HOVER = "#8aa2ff"
COLOR_SUCCESS = "#4cd97b"
COLOR_WARNING = "#f5a623"
COLOR_DANGER = "#f2545b"

DARK_STYLESHEET = f"""
QWidget {{
    background-color: {COLOR_BG};
    color: {COLOR_TEXT};
    font-family: 'Segoe UI', 'Vazirmatn', 'Inter', sans-serif;
    font-size: 13px;
}}

QMainWindow, QDialog {{
    background-color: {COLOR_BG};
}}

#LeftPanel, #RightPanel {{
    background-color: {COLOR_SURFACE};
    border-radius: 12px;
}}

#NavBar {{
    background-color: {COLOR_SURFACE};
    border-bottom: 1px solid {COLOR_BORDER};
}}

#MiddlePanel {{
    background-color: {COLOR_SURFACE};
    border-radius: 14px;
}}

QLabel#HeaderLabel {{
    font-size: 15px;
    font-weight: 600;
    color: {COLOR_TEXT};
    padding: 4px 0;
}}

QLabel#SectionLabel {{
    font-size: 11px;
    font-weight: 600;
    color: {COLOR_TEXT_MUTED};
    text-transform: uppercase;
    letter-spacing: 1px;
    padding-top: 8px;
}}

QLabel#WordTitle {{
    font-size: 26px;
    font-weight: 700;
    color: {COLOR_TEXT};
}}

QLabel#IpaLabel {{
    font-size: 15px;
    color: {COLOR_ACCENT};
    font-style: italic;
}}

QLabel#MutedLabel {{
    color: {COLOR_TEXT_MUTED};
}}

QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {COLOR_SURFACE_ALT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: {COLOR_ACCENT};
}}

QLineEdit:focus, QTextEdit:focus {{
    border: 1px solid {COLOR_ACCENT};
}}

QPushButton {{
    background-color: {COLOR_SURFACE_ALT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    padding: 8px 16px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: {COLOR_BORDER};
    border-color: {COLOR_ACCENT};
}}

QPushButton:pressed {{
    background-color: {COLOR_ACCENT};
}}

QPushButton#PrimaryButton {{
    background-color: {COLOR_ACCENT};
    color: #ffffff;
    border: none;
    font-weight: 600;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {COLOR_ACCENT_HOVER};
}}

QPushButton#AccentIconButton {{
    border-radius: 18px;
    min-width: 36px;
    max-width: 36px;
    min-height: 36px;
    max-height: 36px;
    padding: 0;
}}

QPushButton#DangerButton {{
    background-color: transparent;
    border: 1px solid {COLOR_DANGER};
    color: {COLOR_DANGER};
}}
QPushButton#DangerButton:hover {{
    background-color: {COLOR_DANGER};
    color: white;
}}

QListWidget, QTreeWidget {{
    background-color: transparent;
    border: none;
    outline: none;
}}

QListWidget::item, QTreeWidget::item {{
    border-radius: 8px;
    padding: 8px;
    margin: 2px 0;
}}

QListWidget::item:selected, QTreeWidget::item:selected {{
    background-color: {COLOR_ACCENT};
    color: white;
}}

QListWidget::item:hover:!selected {{
    background-color: {COLOR_SURFACE_ALT};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_BORDER};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {COLOR_ACCENT};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QTabWidget::pane {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    background: {COLOR_SURFACE_ALT};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0;
    padding: 8px 14px;
    margin-right: 2px;
    color: {COLOR_TEXT_MUTED};
    font-weight: 500;
}}
QTabBar::tab:selected {{
    color: {COLOR_TEXT};
    border-bottom: 2px solid {COLOR_ACCENT};
    background: transparent;
}}
QTabBar::tab:hover:!selected {{
    color: {COLOR_TEXT};
}}

QProgressBar {{
    background-color: {COLOR_SURFACE_ALT};
    border: none;
    border-radius: 8px;
    text-align: center;
    height: 16px;
}}
QProgressBar::chunk {{
    background-color: {COLOR_ACCENT};
    border-radius: 8px;
}}

QFrame#Card {{
    background-color: {COLOR_SURFACE_ALT};
    border-radius: 12px;
    border: 1px solid {COLOR_BORDER};
}}

QFrame#Divider {{
    background-color: {COLOR_BORDER};
    max-height: 1px;
}}

QToolTip {{
    background-color: {COLOR_SURFACE_ALT};
    color: {COLOR_TEXT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 4px 8px;
}}

QMenu {{
    background-color: {COLOR_SURFACE_ALT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background-color: {COLOR_ACCENT};
}}
"""
