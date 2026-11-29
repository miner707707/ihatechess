"""Application stylesheet, generated from the theme tokens."""

from __future__ import annotations

from chessvision.ui.theme import BODY_BOLD_FAMILY, BODY_FAMILY, DISPLAY_FAMILY, PALETTE as P, SPACE, TYPE, assets_dir


def stylesheet() -> str:
    r = SPACE.radius
    check = (assets_dir() / 'icons' / 'check.svg').as_posix()
    return f"""
QWidget {{ background: {P.cream}; color: {P.espresso}; font-family: '{BODY_FAMILY}'; font-size: {TYPE.body}px; }}
QMainWindow, QDialog {{ background: {P.cream}; }}
QLabel#h1 {{ font-family: '{DISPLAY_FAMILY}'; font-size: {TYPE.display}px; }}
QLabel#h2 {{ font-family: '{DISPLAY_FAMILY}'; font-size: {TYPE.title}px; letter-spacing: 0.5px; }}
QLabel#muted, QLabel#caption {{ color: {P.muted}; font-size: {TYPE.caption}px; }}
QLabel#problem {{ color: {P.danger}; font-family: '{BODY_BOLD_FAMILY}'; }}
QFrame#divider {{ background: {P.espresso}; max-width: 1px; min-width: 1px; }}
QFrame#hrule {{ background: {P.espresso}; max-height: 1px; min-height: 1px; }}
QWidget#header {{ border-bottom: 1px solid {P.espresso}; }}
QPushButton {{
  background: {P.cream}; color: {P.espresso}; border: 1px solid {P.espresso}; border-radius: {r}px;
  padding: {SPACE(0.75)}px {SPACE(1.5)}px; font-family: '{BODY_BOLD_FAMILY}'; }}
QPushButton:hover {{ background: {P.cream_deep}; }}
QPushButton:pressed {{ background: {P.highlight}; }}
QPushButton:checked {{ background: {P.accent}; color: {P.cream}; border-color: {P.accent}; }}
QPushButton:disabled {{ color: {P.muted}; border-color: {P.muted}; }}
QPushButton#primary {{ background: {P.accent}; color: {P.cream}; border-color: {P.accent}; }}
QPushButton#primary:hover {{ background: {P.espresso}; border-color: {P.espresso}; }}
QPushButton#nav {{ border: none; background: transparent; padding: {SPACE(0.5)}px {SPACE(1.5)}px; }}
QPushButton#nav:hover {{ color: {P.accent}; }}
QPushButton#nav:checked {{ color: {P.accent}; background: transparent; border-bottom: 2px solid {P.accent};
  border-radius: 0px; }}
QPushButton#icon {{ padding: {SPACE(0.5)}px {SPACE(1)}px; min-width: {SPACE(4)}px; }}
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
  background: #FFFDF7; border: 1px solid {P.espresso}; border-radius: {r}px; padding: {SPACE(0.5)}px {SPACE(1)}px;
  selection-background-color: {P.accent}; selection-color: {P.cream}; }}
QLineEdit:hover, QPlainTextEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
  border-color: {P.accent}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 2px solid {P.accent}; }}
QCheckBox, QRadioButton {{ spacing: {SPACE(1)}px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {P.espresso};
  background: #FFFDF7; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {P.accent}; }}
QCheckBox:hover, QRadioButton:hover {{ color: {P.accent}; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked {{ background: {P.accent}; border-color: {P.accent}; image: url("{check}"); }}
QRadioButton::indicator:checked {{ border: 1px solid {P.accent}; border-radius: 8px; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {P.accent}, stop:0.5 {P.accent}, stop:0.56 #FFFDF7, stop:1 #FFFDF7); }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {P.cream_deep}; border-radius: 5px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0px; }}
QTableWidget {{ background: #FFFDF7; alternate-background-color: {P.cream}; gridline-color: {P.cream_deep};
  border: 1px solid {P.espresso}; border-radius: {r}px; }}
QHeaderView::section {{ background: {P.espresso}; color: {P.cream}; padding: {SPACE(0.5)}px; border: none;
  font-family: '{BODY_BOLD_FAMILY}'; }}
QProgressBar {{ border: none; background: {P.cream_deep}; height: 6px; border-radius: 3px; text-align: center; }}
QProgressBar::chunk {{ background: {P.accent}; border-radius: 3px; }}
QGroupBox {{ border: 1px solid {P.cream_deep}; border-radius: {r}px; margin-top: {SPACE(2)}px;
  padding-top: {SPACE(1)}px; font-family: '{BODY_BOLD_FAMILY}'; }}
QGroupBox::title {{ subcontrol-origin: margin; left: {SPACE(1)}px; }}
QStatusBar {{ background: {P.espresso}; color: {P.cream}; }}
QStatusBar QLabel {{ background: transparent; color: {P.cream}; }}
QMenu {{ background: {P.cream}; border: 1px solid {P.espresso}; }}
QMenu::item:selected {{ background: {P.accent}; color: {P.cream}; }}
QFrame#card {{ background: #FFFDF7; border: 1px solid {P.espresso}; border-radius: {r + 2}px; }}
QFrame#card QLabel, QFrame#card QWidget {{ background: transparent; }}
QFrame#card QLabel#cardTitle {{ background: {P.accent}; color: {P.cream}; font-family: '{DISPLAY_FAMILY}'; font-size: 30px;
  padding: {SPACE(1)}px; border-top-left-radius: {r + 1}px; border-top-right-radius: {r + 1}px; }}
QFrame#card QLabel#cardCell {{ background: {P.cream_deep}; color: {P.espresso}; padding: {SPACE(1)}px;
  font-family: '{BODY_BOLD_FAMILY}'; border-top: 1px solid {P.espresso}; }}
QComboBox#cardCombo {{ border: none; border-top: 1px solid {P.espresso}; border-left: 1px solid {P.espresso};
  border-radius: 0px; padding: {SPACE(1)}px; font-family: '{BODY_BOLD_FAMILY}'; background: {P.cream}; }}
QPlainTextEdit#cardText {{ border: none; border-top: 1px solid {P.espresso}; border-radius: 0px;
  background: #FFFDF7; padding: {SPACE(1)}px; }}
QPushButton#cardButton {{ border: none; border-top: 1px solid {P.espresso}; border-radius: 0px;
  border-bottom-left-radius: {r + 1}px; border-bottom-right-radius: {r + 1}px; background: {P.cream_deep};
  padding: {SPACE(1.25)}px; }}
QPushButton#cardButton:hover {{ background: {P.highlight}; }}
QPushButton#analyse {{ background: {P.espresso}; color: {P.cream}; border: none; border-radius: {r + 2}px;
  padding: {SPACE(1.5)}px; font-size: {TYPE.body + 3}px; }}
QPushButton#analyse:hover {{ background: {P.accent}; }}
QPushButton#toolbar {{ border: none; background: transparent; padding: {SPACE(0.75)}px; border-radius: {r}px;
  min-width: {SPACE(4)}px; min-height: {SPACE(4)}px; }}
QPushButton#toolbar:hover {{ background: {P.cream_deep}; }}
QPushButton#navbtn {{ min-width: {SPACE(5)}px; padding: {SPACE(0.75)}px; }}
QPushButton#fold {{ text-align: left; border: none; border-top: 1px solid {P.cream_deep}; border-radius: 0px;
  padding: {SPACE(1)}px 0px; background: transparent; }}
QPushButton#fold:hover, QPushButton#fold:checked {{ color: {P.accent}; background: transparent; }}
QLabel#turn {{ font-family: '{BODY_BOLD_FAMILY}'; }}
QTabWidget::pane {{ border: 1px solid {P.cream_deep}; border-radius: {r}px; top: -1px; }}
QTabBar::tab {{ background: transparent; padding: {SPACE(1)}px {SPACE(2)}px; font-family: '{BODY_BOLD_FAMILY}'; }}
QTabBar::tab:selected {{ color: {P.accent}; border-bottom: 2px solid {P.accent}; }}
QTextBrowser {{ background: #FFFDF7; border: 1px solid {P.cream_deep}; border-radius: {r}px; }}
QToolTip {{ background: {P.espresso}; color: {P.cream}; border: none; padding: 4px; }}
"""
